"""Shared HTTP utilities with retry logic."""

import logging
import os
import time

import requests

logger = logging.getLogger(__name__)

# TLS verification stays enabled by default even when proxy env vars exist.
_SSL_VERIFY = True


def institutional_ssl_verify(
    config: dict | None = None,
    *,
    label: str = "institutional gateway",
) -> bool:
    """Return TLS verify flag for campus/institutional gateways.

    Verification is enabled by default. Self-signed certificates are only
    permitted when explicitly opted in via ``institutional_allow_self_signed=True``
    in config or the ``LITLOOP_ALLOW_SELF_SIGNED=1`` environment variable.
    """
    env_raw = os.environ.get("LITLOOP_ALLOW_SELF_SIGNED", "").strip()
    env_allow = env_raw.lower() in ("1", "true", "yes")
    cfg_allow = bool((config or {}).get("institutional_allow_self_signed", False))
    if cfg_allow or env_allow:
        reason = (
            "institutional_allow_self_signed=True"
            if cfg_allow
            else f"LITLOOP_ALLOW_SELF_SIGNED={env_raw}"
        )
        logger.warning(
            "TLS certificate verification disabled for %s (%s). "
            "Only use this for trusted campus gateways with self-signed certificates.",
            label,
            reason,
        )
        return False
    return True


def request_with_retry(
    method: str,
    url: str,
    *,
    max_retries: int = 3,
    retry_backoff: float = 2.0,
    **kwargs,
) -> requests.Response:
    """HTTP request with exponential backoff retry on 429/5xx/network errors."""
    kwargs.setdefault("timeout", 30)
    kwargs.setdefault("verify", _SSL_VERIFY)

    for attempt in range(max_retries + 1):
        try:
            resp = requests.request(method, url, **kwargs)
            if resp.status_code == 429 or resp.status_code >= 500:
                if attempt < max_retries:
                    wait = retry_backoff ** attempt
                    logger.warning(
                        "HTTP %d for %s, retrying in %.1fs (attempt %d/%d)",
                        resp.status_code, url, wait, attempt + 1, max_retries,
                    )
                    time.sleep(wait)
                    continue
            return resp
        except requests.RequestException as e:
            if attempt < max_retries:
                wait = retry_backoff ** attempt
                logger.warning(
                    "Request error for %s: %s, retrying in %.1fs (attempt %d/%d)",
                    url, e, wait, attempt + 1, max_retries,
                )
                time.sleep(wait)
            else:
                raise

    return requests.request(method, url, **kwargs)
