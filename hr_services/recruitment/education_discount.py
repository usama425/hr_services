"""Education fees discount printed on Riyadh Schools (RSG) job offers.

The percentage is stored on the offer while it is a draft and on submission, so an offer keeps
what it was submitted with. Offers submitted before this rule have no stored value and their
prints keep the old text. The print formats repeat this rule for drafts not saved since.
"""

import frappe
from frappe import _

RSG_PROJECT = "PROJ-0022"
RSG_TERMS = "RSG"
# "ELA" is the ELI location
HALF_DISCOUNT_LOCATIONS = ("Head Office (HO)", "Nursery", "Nursery Hittin", "ELA", "Football Academy", "Misk Sport")


def set_education_discount(doc, method=None):
	"""Job Offer validate: draft saves and submission only (not saves after submission)."""
	if doc.custom_project != RSG_PROJECT:
		doc.custom_education_discount = 0
		return
	if not doc.custom_location:
		if doc.status in ("Rejected", "Cancelled"):
			return
		frappe.throw(
			_("Select the Location. The education fees discount of Riyadh Schools offers depends on it."),
			frappe.MandatoryError,
			title=_("Missing Fields"),
		)
	half = doc.select_terms == RSG_TERMS or doc.custom_location in HALF_DISCOUNT_LOCATIONS
	doc.custom_education_discount = 50 if half else 60
