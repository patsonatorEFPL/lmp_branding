# lmp_branding

Frappe app providing LMP-specific overrides :

- **Translations** : replace `ERPNext` / `Frappe CRM` strings with `ERPLmp` / `LMP CRM` wherever Frappe's `_()` / gettext is used.
- **Boot theming** : rewrite the `erpnext` app title to `ERPLmp` in the Desk boot payload.
- **SSO email mapping** : override the Frappe `keycloak` OAuth2 callback so a successful SSO logs the user in by `User.email` field instead of the `User.name` primary key. Without this, Frappe creates a redundant Website User keyed on the email address rather than mapping to an existing System User (e.g. `Administrator`).
- **OAuth2 PKCE S256** : monkey-patch `frappe.utils.oauth.get_oauth2_authorize_url` for the `keycloak` provider to emit `code_challenge` + `code_challenge_method=S256` on the authorize URL and inject the matching `code_verifier` on the token exchange. Lets the authorization server enforce `require-proof-key=true` on the registered client.

## Installation

```bash
cd /home/frappe/frappe-bench
./env/bin/pip install -e apps/lmp_branding --no-build-isolation
echo lmp_branding >> sites/apps.txt
bench --site <your.site.tld> install-app lmp_branding
bench --site <your.site.tld> migrate
bench --site <your.site.tld> clear-cache
bench restart
```

## Files

| File | Role |
|------|------|
| `lmp_branding/hooks.py` | Frappe app registration + `override_whitelisted_methods` |
| `lmp_branding/__init__.py` | Loads `pkce_patch` at app import time |
| `lmp_branding/pkce_patch.py` | Monkey-patches `get_oauth2_authorize_url` to add PKCE S256 |
| `lmp_branding/sso.py` | Replacement for `login_via_keycloak` : email lookup + PKCE token exchange |
| `lmp_branding/boot.py` | `patch_boot_session` Desk app-title rewrite |
| `lmp_branding/install.py` | Translation table + `sync_translations()` (called from `after_install` / `after_migrate`) |
| `lmp_branding/api.py` | `resync_branding_translations` whitelisted method (System Manager) |

## Regenerate translations

After upgrading Frappe / ERPNext / CRM :

```python
# bench --site <your.site.tld> console
from lmp_branding.install import sync_translations
sync_translations()
```

Or as a System Manager via the REST/JSON API :

```
POST /api/method/lmp_branding.api.resync_branding_translations
```

## PKCE flow

1. Frappe `/login` page renders the SSO link. The patched `get_oauth2_authorize_url` generates a 64-byte `code_verifier`, derives the S256 `code_challenge`, caches the verifier in Frappe Redis under `lmp_sso:pkce:<state_token>` (TTL 10 min), and appends both PKCE params to the authorize URL.
2. User authenticates on the authorization server, which returns the `authorization_code` + the original `state` to the callback URL.
3. `login_via_keycloak` decodes `state`, looks up the verifier in Redis via the state token, consumes the cache entry, and posts the token exchange with `code_verifier` included.
4. Authorization server verifies `SHA256(code_verifier)` matches the stored challenge and issues the `access_token`.
5. `login_via_keycloak` fetches `/userinfo`, resolves the email to a local user, and calls `frappe.local.login_manager.login_as(name)`.

Other OAuth2 providers (Google, GitHub, Office365, ...) are not affected by the PKCE patch — only `keycloak` is intercepted.

## SSO mapping behaviour

If the OAuth-provided email matches an existing enabled Frappe user :

| Match type | Action |
|------------|--------|
| System User | `login_as(name)` + redirect `/app` |
| Website User | `login_as(name)` + redirect `/me` |
| No match | Fallback to stock `login_oauth_user` (creates Website User) |

The match query is :

```sql
SELECT name, user_type FROM `tabUser`
WHERE email = %s AND enabled = 1
ORDER BY FIELD(user_type, 'System User', 'Website User'), name ASC
LIMIT 5
```

System User wins over Website User when both exist for the same email.

## License

MIT
