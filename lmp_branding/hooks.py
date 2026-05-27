from lmp_branding import __version__

app_name = "lmp_branding"
app_title = "LMP Branding"
app_publisher = "LMP"
app_description = "LMP branding overrides : translations, theming, SSO email mapping, OAuth2 PKCE."
app_version = __version__
app_license = "MIT"

after_install = "lmp_branding.install.after_install"
after_migrate = "lmp_branding.install.after_migrate"

boot_session = "lmp_branding.boot.patch_boot_session"

override_whitelisted_methods = {
    "frappe.integrations.oauth2_logins.login_via_keycloak": "lmp_branding.sso.login_via_keycloak",
}
