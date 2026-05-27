"""Override for the Frappe `keycloak` OAuth2 callback.

Differences from `frappe.integrations.oauth2_logins.login_via_keycloak` :

  1. Reads the PKCE `code_verifier` from cache (set by `pkce_patch` at
     authorize-URL build time) and injects it on the token exchange so
     the authorization server can verify the S256 challenge.

  2. Resolves the OAuth-provided email to an existing Frappe user via
     the `email` field instead of the `name` primary key. This lets SSO
     log in as the System User whose email matches the OAuth claim
     (e.g. `Administrator` with `email=staff@example.com`) rather than
     creating a redundant Website User keyed on the email string.

Match priority :
  1. enabled System User → /app redirect
  2. enabled Website User → /me redirect
  3. fallback to stock signup flow
"""
from __future__ import annotations

import base64
import json

import frappe
from frappe.utils import oauth as _frappe_oauth

from .pkce_patch import PKCE_CACHE_PREFIX


def _decoder_compat(b):
    return json.loads(bytes(b).decode("utf-8"))


def _resolve_local_user(email: str | None) -> tuple[str | None, str | None]:
    if not email:
        return None, None
    rows = frappe.db.sql(
        """SELECT name, user_type FROM `tabUser`
           WHERE email = %s AND enabled = 1
           ORDER BY FIELD(user_type, 'System User', 'Website User'), name ASC
           LIMIT 5""",
        (email.lower(),),
        as_dict=True,
    )
    if not rows:
        return None, None
    return rows[0]["name"], rows[0].get("user_type")


def _decode_state(state):
    if isinstance(state, dict):
        return state
    if isinstance(state, str):
        try:
            return json.loads(base64.b64decode(state).decode("utf-8"))
        except Exception:
            return {}
    return {}


def _consume_pkce_verifier(state_token: str | None) -> str | None:
    if not state_token:
        return None
    key = PKCE_CACHE_PREFIX + state_token
    verifier = frappe.cache.get_value(key)
    if verifier is not None:
        try:
            frappe.cache.delete_value(key)
        except Exception:
            pass
    return verifier


def _get_info_via_oauth_with_pkce(provider: str, code: str, decoder, code_verifier: str | None):
    flow = _frappe_oauth.get_oauth2_flow(provider)
    oauth2_providers = _frappe_oauth.get_oauth2_providers()

    token_data = {
        "code": code,
        "redirect_uri": _frappe_oauth.get_redirect_uri(provider),
        "grant_type": "authorization_code",
    }
    if code_verifier:
        token_data["code_verifier"] = code_verifier

    args = {"data": token_data}
    if decoder:
        args["decoder"] = decoder

    session = flow.get_auth_session(**args)

    api_endpoint = oauth2_providers[provider].get("api_endpoint")
    api_endpoint_args = oauth2_providers[provider].get("api_endpoint_args", {}) or {}
    return session.get(api_endpoint, params=api_endpoint_args).json()


@frappe.whitelist(allow_guest=True)
def login_via_keycloak(code: str, state):
    state_dict = _decode_state(state)
    state_token = state_dict.get("token") if isinstance(state_dict, dict) else None

    code_verifier = _consume_pkce_verifier(state_token)
    info = _get_info_via_oauth_with_pkce("keycloak", code, _decoder_compat, code_verifier)

    email = (info.get("email") if isinstance(info, dict) else None) or ""
    mapped_name, mapped_type = _resolve_local_user(email)

    if mapped_name:
        frappe.local.login_manager.login_as(mapped_name)
        frappe.db.commit()

        default_redirect = "/app" if mapped_type == "System User" else "/me"
        frappe.local.response["type"] = "redirect"
        frappe.local.response["location"] = state_dict.get("redirect_to") or default_redirect
        return

    _frappe_oauth.login_oauth_user(info, provider="keycloak", state=state)
