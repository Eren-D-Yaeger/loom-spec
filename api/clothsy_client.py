"""
Server-side Clothsy AI (FabricVTON) Virtual Try-On API Client.
API spec: https://api.clothsyai.fabricvton.com/api/v1
  - POST /tryons  -> 202 Accepted {"id": "tryon_...", "status": "pending"}
  - GET  /tryons/{id} -> {"id": "...", "status": "success", "resultUrl": "..."}

Security guarantees:
  - Reads CLOTHSY_API_KEY exclusively from server environment (never exposed to browser).
  - Enforces explicit user consent & adult-only (18+) policy before any try-on request.
  - Validates HTTPS public URLs only (blocks localhost / RFC1918 / link-local SSRF targets).
  - Transparently reports mode="OFFLINE_SIMULATION" when CLOTHSY_API_KEY is unset.
"""
from __future__ import annotations

import asyncio
import ipaddress
import os
import socket
import time
from typing import Any, Callable, Dict, Optional
from urllib.parse import urlparse

import httpx

DEFAULT_CLOTHSY_BASE_URL = "https://api.clothsyai.fabricvton.com/api/v1"
POLL_INTERVAL_SEC = 2.0
MAX_POLL_ATTEMPTS = 25
REQUEST_TIMEOUT_SEC = 15.0


class TryOnValidationError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def is_clothsy_configured() -> bool:
    return bool(os.environ.get("CLOTHSY_API_KEY", "").strip())


def validate_public_https_url(raw_url: str, field: str) -> str:
    url = (raw_url or "").strip()
    if not url or len(url) > 2048:
        raise TryOnValidationError("INVALID_URL", f"{field} must be a non-empty HTTPS URL")
    parsed = urlparse(url)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        raise TryOnValidationError("INVALID_URL", f"{field} must use https:// with a valid host")
    if parsed.username or parsed.password:
        raise TryOnValidationError("INVALID_URL", f"{field} must not contain embedded credentials")
    host = parsed.hostname.lower().rstrip(".")
    if host in {"localhost", "127.0.0.1", "::1", "0.0.0.0"} or host.endswith(".local") or host.endswith(".internal") or "." not in host:
        raise TryOnValidationError("SSRF_BLOCKED", f"{field} cannot target local or internal hosts")
    ip_obj = None
    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError:
        ip_obj = None
    if ip_obj is not None:
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_reserved or ip_obj.is_unspecified:
            raise TryOnValidationError("SSRF_BLOCKED", f"{field} cannot target private/reserved IP ranges")
    allowed_hosts_raw = os.environ.get("CLOTHSY_ALLOWED_IMAGE_HOSTS", "").strip()
    if allowed_hosts_raw:
        allowed_hosts = {h.strip().lower().rstrip(".") for h in allowed_hosts_raw.split(",") if h.strip()}
        if host not in allowed_hosts:
            raise TryOnValidationError("HOST_NOT_ALLOWED", f"{field} host '{host}' is not in CLOTHSY_ALLOWED_IMAGE_HOSTS")
    return url


def enforce_tryon_policy(consent_confirmed: bool, is_adult_18_plus: bool) -> None:
    if not consent_confirmed:
        raise TryOnValidationError(
            "CONSENT_REQUIRED",
            "Explicit photo-owner consent is required before running virtual try-on.",
        )
    if not is_adult_18_plus:
        raise TryOnValidationError(
            "MINORS_PROHIBITED",
            "Virtual try-on is strictly restricted to consenting adults (18+).",
        )


async def run_clothsy_tryon(
    *,
    person_image_url: str,
    garment_image_url: str,
    garment_id: str,
    recommended_size: str,
    consent_confirmed: bool,
    is_adult_18_plus: bool,
    http_client: Optional[httpx.AsyncClient] = None,
    sleep_fn: Callable[[float], Any] = asyncio.sleep,
) -> Dict[str, Any]:
    enforce_tryon_policy(consent_confirmed, is_adult_18_plus)
    person_url = validate_public_https_url(person_image_url, "person_image_url")
    garment_url = validate_public_https_url(garment_image_url, "garment_image_url")

    api_key = os.environ.get("CLOTHSY_API_KEY", "").strip()
    base_url = os.environ.get("CLOTHSY_API_BASE", DEFAULT_CLOTHSY_BASE_URL).rstrip("/")
    t0 = time.perf_counter()

    request_body = {
        "personImageUrl": person_url,
        "garmentImageUrl": garment_url,
        "consentConfirmed": True,
        "metadata": {
            "garmentId": garment_id,
            "recommendedSize": recommended_size,
        },
    }

    if not api_key:
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": True,
            "mode": "OFFLINE_SIMULATION",
            "notice": "Offline simulation (NOT live Clothsy AI output). Set server env CLOTHSY_API_KEY to invoke live FabricVTON try-on.",
            "tryon_id": f"sim_{garment_id}_{recommended_size.lower()}",
            "status": "simulated",
            "result_url": None,
            "latency_ms": elapsed_ms,
            "poll_attempts": 0,
            "endpoint": f"{base_url}/tryons",
            "consent_verified": True,
            "adult_verified": True,
            "request_preview": request_body,
        }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    owns_client = http_client is None
    client = http_client or httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SEC)
    try:
        create_resp = await client.post(f"{base_url}/tryons", json=request_body, headers=headers)
        if create_resp.status_code not in (200, 201, 202):
            return {
                "ok": False,
                "mode": "LIVE_CLOTHSY_API",
                "error_code": "UPSTREAM_CREATE_FAILED",
                "upstream_status": create_resp.status_code,
                "error": f"Clothsy API returned HTTP {create_resp.status_code}",
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
        try:
            created = create_resp.json()
        except ValueError:
            created = None
        if not isinstance(created, dict):
            return {
                "ok": False,
                "mode": "LIVE_CLOTHSY_API",
                "error_code": "UPSTREAM_INVALID_JSON",
                "error": "Clothsy API returned malformed or non-object JSON",
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
        tryon_id = created.get("id")
        status = str(created.get("status", "pending")).lower()
        result_url = created.get("resultUrl") or created.get("result_url")

        polls = 0
        while status in {"pending", "processing", "queued"} and polls < MAX_POLL_ATTEMPTS:
            if not tryon_id:
                break
            polls += 1
            await sleep_fn(POLL_INTERVAL_SEC)
            poll_resp = await client.get(f"{base_url}/tryons/{tryon_id}", headers=headers)
            if poll_resp.status_code != 200:
                return {
                    "ok": False,
                    "mode": "LIVE_CLOTHSY_API",
                    "error_code": "UPSTREAM_POLL_FAILED",
                    "upstream_status": poll_resp.status_code,
                    "error": f"Clothsy poll returned HTTP {poll_resp.status_code}",
                    "tryon_id": tryon_id,
                    "poll_attempts": polls,
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }
            try:
                polled = poll_resp.json()
            except ValueError:
                polled = None
            if not isinstance(polled, dict):
                return {
                    "ok": False,
                    "mode": "LIVE_CLOTHSY_API",
                    "error_code": "UPSTREAM_INVALID_JSON",
                    "error": "Clothsy poll returned malformed or non-object JSON",
                    "tryon_id": tryon_id,
                    "poll_attempts": polls,
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }
            status = str(polled.get("status", "failed")).lower()
            result_url = polled.get("resultUrl") or polled.get("result_url") or result_url

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if status in {"success", "completed", "succeeded"} and result_url:
            return {
                "ok": True,
                "mode": "LIVE_CLOTHSY_API",
                "tryon_id": tryon_id,
                "status": "success",
                "result_url": result_url,
                "latency_ms": elapsed_ms,
                "poll_attempts": polls,
                "consent_verified": True,
                "adult_verified": True,
            }
        return {
            "ok": False,
            "mode": "LIVE_CLOTHSY_API",
            "error_code": "TRYON_TIMEOUT" if status in {"pending", "processing", "queued"} else "TRYON_FAILED",
            "tryon_id": tryon_id,
            "status": status,
            "poll_attempts": polls,
            "latency_ms": elapsed_ms,
            "error": f"Clothsy try-on did not succeed (status={status})",
        }
    except httpx.TimeoutException:
        return {
            "ok": False,
            "mode": "LIVE_CLOTHSY_API",
            "error_code": "UPSTREAM_TIMEOUT",
            "error": "Clothsy AI API request timed out",
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
    except httpx.HTTPError as exc:
        return {
            "ok": False,
            "mode": "LIVE_CLOTHSY_API",
            "error_code": "UPSTREAM_NETWORK_ERROR",
            "error": f"Clothsy AI API network error: {exc.__class__.__name__}",
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
    finally:
        if owns_client:
            await client.aclose()
