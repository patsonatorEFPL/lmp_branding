import frappe

from lmp_branding.install import sync_translations


@frappe.whitelist()
def resync_branding_translations():
	"""Régénère les traductions LMP (System Manager). Utile après mise à jour de Frappe/CRM."""
	frappe.only_for("System Manager")
	return sync_translations()
