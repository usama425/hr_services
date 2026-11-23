# Copyright (c) 2026, Elite Resources and contributors
# For license information, please see license.txt

"""Job Offer recruitment flow.

Stages are driven by the "Job Offer Recruitment" workflow. This module:
- checks the fields each stage needs before an offer can enter it,
- keeps the old Applicant Type / Nationality fields in sync with Candidate Category,
- stamps the offer sign date and logs every "Latest Update" with user and date,
- moves the offer to "Contract Sent" when its contract is submitted, and
- creates the Employee (status Under Recruitment) when that contract is signed.
"""

import frappe
from frappe import _
from frappe.utils import cint, date_diff, flt, getdate, now_datetime, today

from hr_services.custompy.under_recruitment import UNDER_RECRUITMENT

WORKFLOW_FIELD = "workflow_state"
LEGACY = "Legacy"  # old offers: Legacy Draft / Legacy / Legacy Cancelled


def is_legacy(state):
	return (state or "").startswith(LEGACY)
CONTRACT_SENT = "Contract Sent"
EMPLOYEE_CREATED = "Employee Created"
OFFER_SIGNED = "Offer Signed"

# States after which a contract may be created.
READY_FOR_CONTRACT = ("Visa Issued", "Transfer Completed")

OVERSEAS, LOCAL, SAUDI = "Overseas", "Local", "Saudi"
QIWA_ACCEPTED = ("Accepted by Candidate", "Accepted by His/Her Sponsor")

# Order of the forward path; a stage needs everything the stages before it need.
STAGE_RANK = {
	"New Request": 0,
	"Pending Candidate Signature": 1,
	OFFER_SIGNED: 2,
	"Pending with Agency": 3,
	"Transfer in Process": 3,
	"Visa Issued": 4,
	"Transfer Completed": 4,
	CONTRACT_SENT: 5,
	EMPLOYEE_CREATED: 6,
}


def _required_fields(doc):
	"""(rank, fieldname, label, check) for this offer's category. check(value) -> ok."""
	category = doc.get("custom_candidate_category")
	filled = bool
	rules = [
		(1, "custom_candidate_category", _("Candidate Category"), filled),
		(1, "designation", _("Designation"), filled),
		(1, "custom_project", _("Project"), filled),
		(1, "offer_date", _("Offer Date"), filled),
		(1, "custom_total_salary", _("Total Salary"), lambda v: flt(v) > 0),
		(1, "custom_recruiter", _("Recruiter"), filled),
		(1, "custom_id_type", _("ID Type"), filled),
		(1, "custom_id_number", _("ID Number"), filled),
		(2, "custom_signed_job_offer", _("Signed Job Offer"), filled),
		# These sit in the Qiwa section, which shows once the offer is signed (Accepted).
		(3, "custom_country", _("Country (Nationality)"), filled),
		(3, "custom_current_city", _("Current City"), filled),
	]
	if category == OVERSEAS:
		rules += [
			(3, "custom_recruitment_agency", _("Agency Name"), filled),
			(3, "custom_agency_country", _("Agency Country"), filled),
			(4, "custom_job_title_on_visa", _("Visa Name"), filled),
			(4, "custom_job_title_on_visa_ar", _("Visa Name (Arabic)"), filled),
			(4, "custom_visa_number", _("Visa Number"), filled),
			(4, "custom_visa_authorization", _("Visa Authorization"), filled),
		]
	elif category in (LOCAL, SAUDI):
		if category == LOCAL:
			rules += [
				(3, "custom_iqama_status", _("Iqama Status"), filled),
				(3, "custom_nol", _("NOL"), filled),
				(4, "custom_iqama_profession", _("Iqama Profession"), filled),
				(4, "custom_iqama_profession_ar", _("Iqama Profession (Arabic)"), filled),
			]
		rules.append((4, "custom_qiwa_status", _("Qiwa Status (Accepted)"), lambda v: v in QIWA_ACCEPTED))
		if category == SAUDI:
			rules.append((4, "custom_gosi_status", _("Gosi Status (Accepted)"), lambda v: v == "Accepted"))
	return rules


# --------------------------------------------------------------------------- Job Offer hooks


def validate(doc, method=None):
	"""Runs on draft saves (validate) and on submitted saves (before_update_after_submit)."""
	if is_legacy(doc.get(WORKFLOW_FIELD)):
		check_new_request(doc)
		if cint(doc.get(NEW_REQUEST_FIELD)):
			sync_legacy_fields(doc)
			set_defaults(doc)
		log_latest_update(doc)
		return

	# The form enforces this too, but its rule is JavaScript and the server can't evaluate it.
	if not doc.get("custom_candidate_category"):
		frappe.throw(_("Candidate Category is required."), frappe.MandatoryError, title=_("Missing Fields"))
	sync_legacy_fields(doc)
	set_defaults(doc)
	check_stage_requirements(doc)
	stamp_dates(doc)
	log_latest_update(doc)


def sync_legacy_fields(doc):
	"""Old code, prints and the Create Contract mapping still read these two fields."""
	category = doc.get("custom_candidate_category")
	if not category:
		return
	doc.custom_applicant_type = "Overseas" if category == OVERSEAS else "Local"
	doc.custom_nationality = "Saudi" if category == SAUDI else "Non Saudi"

	if category == SAUDI:
		doc.custom_country = "Saudi Arabia"
	elif not doc.custom_country or doc.custom_country == "Saudi Arabia":
		# Country used to default to Saudi Arabia for everyone; take the applicant's.
		country = doc.job_applicant and frappe.db.get_value("Job Applicant", doc.job_applicant, "custom_nationality")
		doc.custom_country = country if country and country != "Saudi Arabia" else None


def set_defaults(doc):
	if not doc.get("custom_recruiter"):
		# Free text; start with the creator's name, HR can type any name.
		doc.custom_recruiter = frappe.utils.get_fullname(doc.owner or frappe.session.user)
	elif "@" in doc.custom_recruiter and frappe.db.exists("User", doc.custom_recruiter):
		# Old offers stored the user's email; amended copies carry it over.
		doc.custom_recruiter = frappe.utils.get_fullname(doc.custom_recruiter)
	if not doc.get("custom_hiring_route"):
		doc.custom_hiring_route = {OVERSEAS: "MOFA", LOCAL: "Sponsorship Transfer", SAUDI: "Saudi Hire"}.get(
			doc.get("custom_candidate_category")
		)
	if doc.get("custom_recruitment_agency") and not (doc.get("custom_agency_email") or doc.get("custom_agency_contact_no")):
		email, phone = frappe.db.get_value("Supplier", doc.custom_recruitment_agency, ["email_id", "mobile_no"]) or (None, None)
		doc.custom_agency_email = doc.custom_agency_email or email
		doc.custom_agency_contact_no = doc.custom_agency_contact_no or phone


def check_stage_requirements(doc):
	rank = STAGE_RANK.get(doc.get(WORKFLOW_FIELD))
	if not rank:
		return
	missing = [
		label
		for need_rank, fieldname, label, ok in _required_fields(doc)
		if need_rank <= rank and not ok(doc.get(fieldname))
	]
	if missing:
		frappe.throw(
			_("Before moving this offer to <b>{0}</b>, fill in:<br>{1}").format(
				_(doc.get(WORKFLOW_FIELD)), "<br>".join(f"• {m}" for m in missing)
			),
			title=_("Missing information"),
		)


# Date stamped the first time an offer reaches each stage (shown under "Stage Dates").
STAGE_DATE_FIELD = {
	"Pending Candidate Signature": "custom_sent_to_candidate_on",
	OFFER_SIGNED: "custom_offer_signed_on",
	"Pending with Agency": "custom_process_started_on",
	"Transfer in Process": "custom_process_started_on",
	"Visa Issued": "custom_visa_transfer_done_on",
	"Transfer Completed": "custom_visa_transfer_done_on",
	CONTRACT_SENT: "custom_contract_sent_on",
	EMPLOYEE_CREATED: "custom_completed_on",
}


def stage_date_values(doc, state, when=None):
	"""Field values to set when `doc` enters `state` (only what isn't set yet)."""
	when = getdate(when or today())
	values = {"custom_stage_since": when}
	field = STAGE_DATE_FIELD.get(state)
	if field and not doc.get(field):
		values[field] = when
	if state == EMPLOYEE_CREATED and not doc.get("custom_days_to_complete"):
		values["custom_days_to_complete"] = max(date_diff(when, getdate(doc.get("creation") or when)), 0)
	return values


def stamp_dates(doc):
	state = doc.get(WORKFLOW_FIELD)
	before = doc.get_doc_before_save()
	if doc.is_new() or not before or before.get(WORKFLOW_FIELD) != state or not doc.get("custom_stage_since"):
		doc.update(stage_date_values(doc, state))


def log_latest_update(doc):
	text = (doc.get("custom_latest_update") or "").strip()
	if not text:
		return
	before = doc.get_doc_before_save()
	if before and (before.get("custom_latest_update") or "").strip() == text:
		return
	doc.append(
		"custom_update_log",
		{
			"updated_on": now_datetime(),
			"updated_by": frappe.session.user,
			"stage": doc.get(WORKFLOW_FIELD),
			"details": text,
		},
	)


def on_change(doc, method=None):
	if doc.docstatus < 2 and is_legacy(doc.get(WORKFLOW_FIELD)) and cint(doc.get(NEW_REQUEST_FIELD)):
		# HR ticked "New Request" on an old offer: it joins the new flow at the stage it has reached.
		_set_offer_state(doc.name, _entry_state(doc), _("Moved into the new recruitment flow"))
		return

	from hr_services.recruitment.excel_sync import enqueue_offer_sync

	enqueue_offer_sync(doc.name)


NEW_REQUEST_FIELD = "custom_new_request"


def on_cancel(doc, method=None):
	"""Frappe's own Cancel doesn't move the workflow stage; keep it in step."""
	state = doc.get(WORKFLOW_FIELD)
	if state in ("Legacy Cancelled", "Withdrawn"):
		return
	if is_legacy(state):
		doc.db_set(WORKFLOW_FIELD, "Legacy Cancelled", update_modified=False)
	else:
		doc.set(WORKFLOW_FIELD, "Withdrawn")
		_set_offer_state(doc.name, "Withdrawn", _("Job Offer cancelled"))


def check_new_request(doc):
	"""Old offer with "New Request" ticked: make sure it can join the new flow."""
	if not cint(doc.get(NEW_REQUEST_FIELD)):
		return
	if doc.get(WORKFLOW_FIELD) == "Legacy Cancelled":
		frappe.throw(_("A cancelled offer can't be moved into the new flow."), title=_("New Request"))
	if not doc.get("custom_candidate_category"):
		frappe.throw(
			_("Select the Candidate Category before ticking New Request."), frappe.MandatoryError, title=_("New Request")
		)


def _entry_state(doc):
	"""Where an old offer starts in the new flow."""
	if doc.docstatus == 0:
		return "New Request"
	if doc.get("custom_employee") or frappe.db.exists("Employee", {"job_offer": doc.name}):
		return EMPLOYEE_CREATED
	if doc.status == "Rejected":
		return "Rejected by Candidate"
	if doc.status == "Accepted" or doc.get("custom_signed_job_offer"):
		return OFFER_SIGNED
	return "Pending Candidate Signature"


# --------------------------------------------------------------------------- Contract hooks


def _offer_in_flow(offer_name):
	"""The offer's workflow state, or None for offers outside the new flow (Legacy* / none)."""
	if not offer_name:
		return None
	state = frappe.db.get_value("Job Offer", offer_name, WORKFLOW_FIELD)
	return None if not state or is_legacy(state) else state


def contract_before_insert(doc, method=None):
	state = _offer_in_flow(doc.get("custom_job_offer"))
	if state and state not in READY_FOR_CONTRACT:
		frappe.throw(
			_("A contract can be created only after the offer reaches {0}. Job Offer {1} is at <b>{2}</b>.").format(
				_(" or ").join(_(s) for s in READY_FOR_CONTRACT), doc.custom_job_offer, _(state)
			),
			title=_("Offer not ready"),
		)


def contract_on_submit(doc, method=None):
	if _offer_in_flow(doc.get("custom_job_offer")) in READY_FOR_CONTRACT:
		_set_offer_state(doc.custom_job_offer, CONTRACT_SENT, _("Contract {0} submitted").format(doc.name))
	if cint(doc.is_signed):
		contract_on_update_after_submit(doc)


def contract_on_update_after_submit(doc, method=None):
	"""Contract marked signed -> create the Under Recruitment employee."""
	offer = doc.get("custom_job_offer")
	if not cint(doc.is_signed) or _offer_in_flow(offer) not in (CONTRACT_SENT, *READY_FOR_CONTRACT):
		return
	if not doc.get("custom_signed_contract"):
		frappe.throw(_("Attach the Signed Contract before marking the contract as signed."), title=_("Signed copy missing"))

	employee = create_employee_from_offer(offer, contract=doc)
	_set_offer_state(offer, EMPLOYEE_CREATED, _("Employee {0} created (Under Recruitment)").format(employee))
	frappe.msgprint(
		_("Employee {0} created with status {1}.").format(
			frappe.utils.get_link_to_form("Employee", employee), UNDER_RECRUITMENT
		),
		alert=True,
		indicator="green",
	)


def _set_offer_state(offer_name, state, note):
	"""System-driven stage change. "Contract Sent" and "Employee Created" have no user
	transitions (users can't click them), so the state is written directly instead of
	going through workflow validation."""
	offer = frappe.db.get_value("Job Offer", offer_name, ["creation", *set(STAGE_DATE_FIELD.values()), "custom_days_to_complete"], as_dict=True)
	frappe.db.set_value("Job Offer", offer_name, {WORKFLOW_FIELD: state, **stage_date_values(offer, state)})
	idx = (frappe.db.count("Job Offer Update", {"parent": offer_name, "parenttype": "Job Offer"}) or 0) + 1
	frappe.get_doc(
		{
			"doctype": "Job Offer Update",
			"parent": offer_name,
			"parenttype": "Job Offer",
			"parentfield": "custom_update_log",
			"idx": idx,
			"updated_on": now_datetime(),
			"updated_by": frappe.session.user,
			"stage": state,
			"details": note,
		}
	).db_insert()
	frappe.get_doc("Job Offer", offer_name).add_comment("Workflow", _(state))

	from hr_services.recruitment.excel_sync import enqueue_offer_sync

	enqueue_offer_sync(offer_name)


# --------------------------------------------------------------------------- Employee creation


SALARY_MAP = {
	"Basic Salary": "basic_salary",
	"Housing Allowance": "housing_allowance",
	"Transportations Allowance": "transport_allowance",
}


def create_employee_from_offer(offer_name, contract=None):
	"""Create (once) the Under Recruitment employee for this offer. Returns the Employee name."""
	offer = frappe.get_doc("Job Offer", offer_name)

	existing = offer.get("custom_employee") or frappe.db.get_value(
		"Employee", {"job_offer": offer.name}, "name"
	) or (offer.job_applicant and frappe.db.get_value("Employee", {"job_applicant": offer.job_applicant}, "name"))
	if existing:
		if offer.get("custom_employee") != existing:
			frappe.db.set_value("Job Offer", offer.name, "custom_employee", existing, update_modified=False)
		return existing

	applicant = frappe.db.get_value(
		"Job Applicant",
		offer.job_applicant,
		["applicant_name", "email_id", "phone_number", "resume_attachment"],
		as_dict=True,
	) or frappe._dict()

	emp = frappe.new_doc("Employee")
	emp.update(
		{
			"first_name": offer.applicant_name or applicant.applicant_name,
			"name_in_arabic": offer.get("custom_applicant_name_in_arabic"),
			"salutation": offer.get("custom_salutation"),
			"personal_email": offer.applicant_email or applicant.email_id,
			"cell_number": applicant.phone_number,
			"company": offer.company,
			"designation": offer.designation,
			"project": offer.get("custom_project"),
			"nationality": offer.get("custom_country"),
			"date_of_joining": offer.get("custom_expected_joining_date"),
			"scheduled_confirmation_date": offer.get("custom_expected_joining_date"),
			"job_applicant": offer.job_applicant,
			"job_offer": offer.name,
			"status": UNDER_RECRUITMENT,
			"custom_jo": offer.get("custom_signed_job_offer"),
			"custom_cv": applicant.resume_attachment,
		}
	)

	id_type, id_number = offer.get("custom_id_type"), offer.get("custom_id_number")
	if id_type == "Passport":
		emp.passport_number = id_number
	elif id_type in ("Iqama", "National ID"):
		emp.iqama_national_id = id_number
	if contract and contract.get("custom_passport_no"):
		emp.passport_number = contract.custom_passport_no

	# Salary: the signed contract wins over the offer.
	rows = (contract.get("salary_detail") if contract else None) or offer.get("custom_salary_details") or []
	other = 0
	for row in rows:
		field = SALARY_MAP.get(row.salary_components)
		if field:
			emp.set(field, flt(row.amount))
		else:
			other += flt(row.amount)
	emp.food_allowance = other
	emp.ctc = flt(contract.get("custom_total_salary") if contract else 0) or flt(offer.get("custom_total_salary"))

	# Personal details (date of birth, gender, ...) are collected later; they become
	# required when HR changes the status from Under Recruitment to Active.
	emp.flags.ignore_mandatory = True
	emp.flags.ignore_permissions = True
	emp.insert()

	frappe.db.set_value("Job Offer", offer.name, "custom_employee", emp.name, update_modified=False)
	return emp.name


def relax_mandatory_while_under_recruitment(doc, method=None):
	"""Employee validate: personal details are optional until the employee is activated."""
	if doc.status == UNDER_RECRUITMENT:
		doc.flags.ignore_mandatory = True


# Documents an employee needs before HR can activate them (Under Recruitment -> Active),
# plus Passport (non-Saudi) or National ID (Saudi).
# IBAN is not required (an employee can be saved / activated without it).
ACTIVATION_DOCUMENTS = (
	("custom_iban_certificate", "IBAN Certificate"),
	("custom_certificate_diploma", "Certificate / Diploma"),
	("custom_cv", "CV/Resume"),
	("custom_jo", "Job Offer"),
)


# Saudis give their National ID instead of a passport.
SAUDI_RESIDENT = "Resident(Have ID/Iqama No)"
SAUDI_ID_DOCUMENTS = [
	("iqama_national_id", "National ID Number"),
	("custom_muqeem_pdf", "National ID Copy (Muqeem / ID)"),
]


def require_documents_to_activate(doc, method=None):
	"""Employee validate: activating an employee (from Under Recruitment, or creating one
	as Active) needs the documents above. Existing active employees are not re-checked."""
	if doc.status != "Active":
		return
	before = None if doc.is_new() else doc.get_doc_before_save()
	if before and before.status != UNDER_RECRUITMENT:
		return
	required = list(ACTIVATION_DOCUMENTS) + (SAUDI_ID_DOCUMENTS if doc.nationality == "Saudi Arabia" else [("custom_passport", "Passport")])
	missing = [_(label) for field, label in required if not doc.get(field)]
	if doc.nationality == "Saudi Arabia" and not doc.get("custom_muqeem_pdf") and doc.get("custom_residence_type") != SAUDI_RESIDENT:
		missing.append(_("(set Residence Type to {0} to show the ID copy field)").format(SAUDI_RESIDENT))
	if missing:
		frappe.throw(
			_("Before activating this employee, add:") + "<br>• " + "<br>• ".join(missing),
			frappe.MandatoryError,
			title=_("Documents missing"),
		)
