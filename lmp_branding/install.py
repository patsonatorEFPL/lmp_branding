import frappe

# Chaînes sources (anglais) telles qu’utilisées dans Frappe/ERPNext/CRM avec _() ou gettext.
# Les libellés non passés par la traduction (HTML en dur, etc.) restent inchangés — voir README.
BRANDING_TRANSLATIONS: list[tuple[str, str]] = [
	("ERPNext", "ERPLmp"),
	("erpnext", "ERPLmp"),
	("Frappe CRM", "LMP CRM"),
	("Frappe CRM mobile", "LMP CRM mobile"),
	(
		"Connect ERPNext to Frappe CRM",
		"Connect ERPLmp to LMP CRM",
	),
	(
		"You do not have enough permissions to access Frappe CRM. Please contact your administrator if you believe this is an error.",
		"You do not have enough permissions to access LMP CRM. Please contact your administrator if you believe this is an error.",
	),
	(
		"You do not have permission to access Frappe CRM",
		"You do not have permission to access LMP CRM",
	),
	(
		"You have been invited to join Frappe CRM",
		"You have been invited to join LMP CRM",
	),
]

# Même source anglaise, libellé différent selon la langue (ex. français).
# Workspace Desk « ERPNext Settings » → FR standard « Paramètres ERPNext ».
BRANDING_WITH_LANG_OVERRIDES: list[tuple[str, str, dict[str, str]]] = [
	(
		"ERPNext Settings",
		"ERPLmp Settings",
		{"fr": "Paramètres ERPLmp"},
	),
	# Modal onboarding CRM (frappe-ui HelpModal / useOnboarding)
	(
		"Welcome to Frappe CRM",
		"Welcome to LMP CRM",
		{"fr": "Bienvenue sur LMP CRM"},
	),
]


def get_target_languages() -> list[str]:
	"""Langues pour lesquelles on enregistre les remplacements (même texte cible partout)."""
	langs: set[str] = {"en"}
	try:
		for name in frappe.get_all("Language", filters={"enabled": 1}, pluck="name"):
			if name:
				langs.add(name)
	except Exception:
		pass
	try:
		sys_lang = frappe.db.get_single_value("System Settings", "language")
		if sys_lang:
			langs.add(sys_lang)
	except Exception:
		pass
	for extra in ("fr", "en-GB", "en-US"):
		langs.add(extra)
	return sorted(langs)


def ensure_translation(language: str, source_text: str, translated_text: str) -> None:
	if not source_text or source_text == translated_text:
		return
	filters = {"language": language, "source_text": source_text}
	if frappe.db.exists("Translation", filters):
		name = frappe.db.get_value("Translation", filters, "name")
		doc = frappe.get_doc("Translation", name)
		if doc.translated_text != translated_text:
			doc.translated_text = translated_text
			doc.save(ignore_permissions=True)
	else:
		frappe.get_doc(
			{
				"doctype": "Translation",
				"language": language,
				"source_text": source_text,
				"translated_text": translated_text,
			}
		).insert(ignore_permissions=True)


def _resolve_override_target(
	language: str, default_target: str, overrides: dict[str, str]
) -> str:
	if language in overrides:
		return overrides[language]
	base = language.split("-", 1)[0] if language else language
	if base in overrides:
		return overrides[base]
	return default_target


def sync_translations() -> dict[str, int]:
	"""Crée ou met à jour les enregistrements Translation pour toutes les langues cibles."""
	count = 0
	languages = get_target_languages()
	for language in languages:
		for source_text, translated_text in BRANDING_TRANSLATIONS:
			ensure_translation(language, source_text, translated_text)
			count += 1
		for source_text, default_target, overrides in BRANDING_WITH_LANG_OVERRIDES:
			target = _resolve_override_target(language, default_target, overrides)
			ensure_translation(language, source_text, target)
			count += 1
	frappe.clear_cache()
	return {
		"languages": len(languages),
		"pairs": len(BRANDING_TRANSLATIONS) + len(BRANDING_WITH_LANG_OVERRIDES),
		"rows_touched": count,
	}


def after_install():
	sync_translations()


def after_migrate():
	sync_translations()
