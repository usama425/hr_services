"""ZATCA: invoices are only ever sent by hand, and only while ZATCA is switched on.

* Submitting a Sales Invoice creates its QR code and never sends it, whatever the Company's
  "ZATCA invoice enabled" / "Phase 1 or 2 ?" settings are.
* The zatca_erpgulf background job never sends.
* Sending is manual: the form button "Send invoice to ZATCA" (the app itself refuses when ZATCA
  is off) or the list action "Send Invoices to ZATCA" (refused below when ZATCA is off).

zatca_erpgulf's on_submit hook cannot be removed from another app, so its function is wrapped.
`before_submit` patches again right before on_submit runs: if the app changed so much that the
patch fails, the submit stops with an error instead of silently sending.
"""

from functools import wraps

import frappe
from frappe import _

SENDER = "zatca_background_on_submit"


def patch_zatca(*args, **kwargs):
	"""Patch once per process. Raises if zatca_erpgulf no longer looks as expected."""
	if "zatca_erpgulf" not in frappe.get_installed_apps():
		return
	from zatca_erpgulf.zatca_erpgulf import scheduler_event, sign_invoice

	original = getattr(sign_invoice, SENDER)
	if not getattr(original, "erc_manual_only", False):
		setattr(sign_invoice, SENDER, _manual_only(original))
	# The job imported the function by name, so it needs its own replacement.
	if not getattr(getattr(scheduler_event, SENDER), "erc_never_send", False):
		setattr(scheduler_event, SENDER, _never_send)


def patch_quietly(*args, **kwargs):
	"""before_request / before_job: a failure must not take the site down (before_submit still guards)."""
	try:
		patch_zatca()
	except Exception:
		frappe.log_error(title="ZATCA manual-only patch failed")


def before_submit(doc, method=None):
	patch_zatca()


def _never_send(*args, **kwargs):
	return


_never_send.erc_never_send = True


def _manual_only(original):
	@wraps(original)
	def wrapper(doc, _method=None, bypass_background_check=False):
		if _method:  # document event (on_submit): QR only
			return _create_qr(doc)

		# manual list action
		if not frappe.db.get_value("Company", doc.company, "custom_zatca_invoice_enabled"):
			frappe.throw(_("ZATCA is turned off in Company settings. Turn it on to send invoices to ZATCA."))
		if doc.custom_zatca_status in ("CLEARED", "REPORTED"):
			frappe.throw(_("{0} has already been sent to ZATCA.").format(doc.name))
		return original(doc, _method, bypass_background_check)

	wrapper.erc_manual_only = True
	return wrapper


def _create_qr(doc):
	from zatca_erpgulf.zatca_erpgulf.create_qr import create_qr_code

	country = frappe.db.get_value("Company", doc.company, "country")
	if country != "Saudi Arabia" or doc.get("custom_zatca_pmm"):
		return
	create_qr_code(frappe.get_doc("Sales Invoice", doc.name), method="on_submit")
