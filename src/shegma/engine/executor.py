"""Request executor.

The :class:`HttpExecutor` turns an :class:`~shegma.models.operation.Operation`
bound to a :class:`~shegma.models.scenario.Step` into a real HTTP request, sends
it against the configured target, applies the operation's captures to the shared
:class:`~shegma.models.scenario.Context`, and returns a redacted
:class:`~shegma.models.evidence.Evidence` record.

Design notes
------------
* The executor is the only component that performs I/O. Everything else operates
  on the evidence it produces, which keeps detection deterministic.
* Authorization material is **redacted** from stored evidence. SHEGMA records
  that an identity was used, not the secret itself, so that reports and saved
  runs can be shared without leaking credentials.
* A single ``requests.Session`` is reused per executor so that server-set
  cookies behave as a real client would, which matters for stateful flows.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any
from urllib.parse import urljoin

import requests

from shegma.models.evidence import Evidence
from shegma.models.operation import Capture, Operation
from shegma.models.scenario import Context, Identity, Step

logger = logging.getLogger("shegma.executor")

# Header names whose values must never be written into evidence.
_SENSITIVE_HEADERS = frozenset({"authorization", "cookie", "x-api-key", "x-auth-token"})
_REDACTED = "<redacted>"


class HttpExecutor:
    """Execute operations against a target application over HTTP."""

    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 10.0,
        verify_tls: bool = True,
        trust_env: bool = True,
        default_headers: dict[str, str] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/") + "/"
        self.timeout = timeout
        self._session = requests.Session()
        self._session.verify = verify_tls
        self._session.trust_env = trust_env
        if default_headers:
            self._session.headers.update(default_headers)

    # -- public API -----------------------------------------------------------

    def execute(
        self, operation: Operation, step: Step, context: Context
    ) -> Evidence:
        """Run one operation and return captured evidence.

        Captures are applied to *context* only when the request succeeds and the
        response can be parsed. Failures are recorded in the evidence ``error``
        field rather than raised, so that one broken step does not abort an
        exploration run.
        """
        identity = self._resolve_identity(step, context)
        method, url, headers, body = self._build_request(
            operation, step, context, identity
        )
        label = step.label or operation.name

        logger.debug("executing %s %s as %s", method, url, identity and identity.name)
        started = time.perf_counter()
        try:
            response = self._session.request(
                method,
                url,
                headers=headers,
                json=body if body is not None else None,
                params=self._resolve_mapping(operation.query, context),
                timeout=self.timeout,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            elapsed = (time.perf_counter() - started) * 1000
            return Evidence(
                step_label=label,
                identity=identity.name if identity else None,
                actor_role=identity.role if identity else None,
                method=method,
                url=url,
                request_headers=self._redact(headers),
                request_body=body,
                error=f"{type(exc).__name__}: {exc}",
                elapsed_ms=elapsed,
            )

        elapsed = (time.perf_counter() - started) * 1000
        parsed_body = self._parse_body(response)
        evidence = Evidence(
            step_label=label,
            identity=identity.name if identity else None,
            actor_role=identity.role if identity else None,
            method=method,
            url=url,
            request_headers=self._redact(headers),
            request_body=body,
            status=response.status_code,
            response_headers=dict(response.headers),
            response_body=parsed_body,
            elapsed_ms=elapsed,
        )
        self._apply_captures(operation.captures, evidence, context)
        return evidence

    def close(self) -> None:
        self._session.close()

    def __enter__(self) -> HttpExecutor:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- request construction -------------------------------------------------

    def _resolve_identity(self, step: Step, context: Context) -> Identity | None:
        if step.identity is None:
            return None
        identity = context.identities.get(step.identity)
        if identity is None:
            logger.warning("unknown identity %r; acting anonymously", step.identity)
        return identity

    def _build_request(
        self,
        operation: Operation,
        step: Step,
        context: Context,
        identity: Identity | None,
    ) -> tuple[str, str, dict[str, str], Any]:
        overrides = step.overrides or {}
        raw_path = overrides.get("path", operation.path)
        path = context.resolve(raw_path)
        url = urljoin(self.base_url, path.lstrip("/"))

        headers = self._resolve_mapping(operation.headers, context)
        headers.update(self._resolve_mapping(overrides.get("headers", {}), context))
        if identity is not None:
            headers.update(self._auth_headers(identity, context))

        body = overrides.get("json_body", operation.json_body)
        if isinstance(body, dict):
            body = {k: context.resolve(v) if isinstance(v, str) else v
                    for k, v in body.items()}
        return operation.method, url, headers, body

    def _auth_headers(self, identity: Identity, context: Context) -> dict[str, str]:
        """Translate an identity's auth material into request headers.

        Two forms are supported:
        * ``{"token_var": "<ctx var>", "scheme": "Bearer"}`` -- read a captured
          token from the context and present it as a bearer token.
        * ``{"header": "<name>", "value": "<literal or {placeholder}>"}`` -- set
          an explicit header.
        """
        auth = identity.auth or {}
        if "token_var" in auth:
            token = context.get(auth["token_var"])
            if token is None:
                return {}
            scheme = auth.get("scheme", "Bearer")
            return {"Authorization": f"{scheme} {token}".strip()}
        if "header" in auth:
            return {auth["header"]: context.resolve(str(auth.get("value", "")))}
        return {}

    def _resolve_mapping(
        self, mapping: dict[str, str], context: Context
    ) -> dict[str, str]:
        return {k: context.resolve(str(v)) for k, v in mapping.items()}

    # -- response handling ----------------------------------------------------

    @staticmethod
    def _parse_body(response: requests.Response) -> Any:
        content_type = response.headers.get("Content-Type", "")
        if "application/json" in content_type:
            try:
                return response.json()
            except (ValueError, json.JSONDecodeError):
                pass
        text = response.text
        # Guard against enormous bodies bloating evidence files.
        return text if len(text) <= 8192 else text[:8192] + "...<truncated>"

    def _apply_captures(
        self, captures: tuple[Capture, ...], evidence: Evidence, context: Context
    ) -> None:
        for capture in captures:
            value = self._extract(capture, evidence)
            if value is not None:
                context.set(capture.name, value)
                logger.debug("captured %s=%r", capture.name, value)

    @staticmethod
    def _extract(capture: Capture, evidence: Evidence) -> Any:
        if capture.source == "status":
            return evidence.status
        if capture.source == "header":
            return evidence.response_headers.get(capture.expression)
        # json source: walk a dotted path.
        node: Any = evidence.response_body
        if not capture.expression:
            return node
        for part in capture.expression.split("."):
            if isinstance(node, dict) and part in node:
                node = node[part]
            elif isinstance(node, list) and part.isdigit() and int(part) < len(node):
                node = node[int(part)]
            else:
                return None
        return node

    @staticmethod
    def _redact(headers: dict[str, str]) -> dict[str, str]:
        return {
            k: (_REDACTED if k.lower() in _SENSITIVE_HEADERS else v)
            for k, v in headers.items()
        }
