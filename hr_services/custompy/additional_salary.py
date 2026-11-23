import frappe


def remove_from_draft_salary_slips(doc, method=None):
	"""on_cancel: drop this Additional Salary's rows from DRAFT Salary Slips.

	HRMS leaves the row on a draft slip when its Additional Salary is cancelled.
	Frappe validates links before validate, so the slip can then never be saved
	or submitted ("Cannot link cancelled document: Row #n: Additional Salary"),
	and Payroll Entry submission leaves those slips in Draft.
	"""
	slips = frappe.get_all(
		"Salary Detail",
		filters={"additional_salary": doc.name, "parenttype": "Salary Slip"},
		pluck="parent",
		distinct=True,
	)
	for slip_name in slips:
		if frappe.db.get_value("Salary Slip", slip_name, "docstatus") != 0:
			continue
		slip = frappe.get_doc("Salary Slip", slip_name)
		for table in ("earnings", "deductions"):
			slip.set(table, [r for r in slip.get(table) if r.get("additional_salary") != doc.name])
		try:
			# recompute the slip without the cancelled line
			slip.save(ignore_permissions=True)
		except Exception:
			# never block the cancel: at least remove the dead link rows; the slip
			# recalculates on its next save / submit
			frappe.db.delete("Salary Detail", {"parent": slip_name, "additional_salary": doc.name})
			frappe.log_error(
				title=f"Additional Salary {doc.name}: draft slip {slip_name} not recalculated",
				message=frappe.get_traceback(),
			)
