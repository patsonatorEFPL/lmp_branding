"""PKCE S256 support for the Frappe `keycloak` OAuth2 provider.

Frappe's stock `get_oauth2_authorize_url` uses rauth.OAuth2Service which
does not emit `code_challenge` / `code_challenge_method` on the authorize
URL. This module monkey-patches the function for the `keycloak` provider
to :

  1. Generate a 64-byte URL-safe `code_verifier`,
  2. Compute `code_challenge` = base64url(SHA256(verifier)),
  3. Cache the verifier in Frappe Redis keyed by the state token (TTL 10 min),
  4. Append `code_challenge` + `code_challenge_method=S256` to the URL.

The matching token exchange path lives in `sso.login_via_keycloak` which
reads the verifier from cache and passes it to the token endpoint.

Other OAuth2 providers (google, github, office365, ...) are unaffected.
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets


PKCE_CACHE_PREFIX = "lmp_sso:pkce:"
PKCE_CACHE_TTL_SEC = 600
TARGET_PROVIDER = "keycloak"


def _apply() -> None:
    import frappe
    from frappe.utils import oauth as _frappe_oauth

    if getattr(_frappe_oauth.get_oauth2_authorize_url, "_lmp_pkce_patched", False):
        return

    original = _frappe_oauth.get_oauth2_authorize_url

    def patched(provider: str, redirect_to: str) -> str:
        if provider != TARGET_PROVIDER:
            return original(provider, redirect_to)

        flow = _frappe_oauth.get_oauth2_flow(provider)

        state = {
            "site": frappe.utils.get_url(),
            "token": frappe.generate_hash(),
            "redirect_to": redirect_to,
        }

        verifier = secrets.token_urlsafe(64)
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest())
            .rstrip(b"=")
            .decode("ascii")
        )

        frappe.cache.set_value(
            PKCE_CACHE_PREFIX + state["token"],
            verifier,
            expires_in_sec=PKCE_CACHE_TTL_SEC,
        )

        data = {
            "redirect_uri": _frappe_oauth.get_redirect_uri(provider),
            "state": base64.b64encode(bytes(json.dumps(state).encode("utf-8"))),
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }

        oauth2_providers = _frappe_oauth.get_oauth2_providers()
        data.update(oauth2_providers[provider].get("auth_url_data", {}))

        return flow.get_authorize_url(**data)

    patched._lmp_pkce_patched = True
    _frappe_oauth.get_oauth2_authorize_url = patched


_apply()
