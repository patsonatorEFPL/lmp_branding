"""Surcharge du boot Desk : titres d’apps (ex. ERPNext → ERPLmp)."""

ERP_APP_ID = "erpnext"
ERP_DISPLAY_TITLE = "ERPLmp"


def patch_boot_session(bootinfo):
	"""Appelé après le boot standard ; modifie frappe.boot.app_data côté client."""
	if not bootinfo.get("app_data"):
		return
	for app in bootinfo.app_data:
		if app.get("app_name") == ERP_APP_ID:
			app["app_title"] = ERP_DISPLAY_TITLE
			break
