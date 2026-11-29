"""Trial Balance without the entries finance excludes for Zakat. Read only: posts and changes nothing.

Excluded = journal entry ACC-JV-2026-04060 and the 2025 Period Closing Voucher entries, both
dated 31-12-2025. All other transactions of the selected period are shown.
The 2025 result stays in the income and expense accounts up to 31-12-2025 and is shown in 331
from 01-01-2026. Everything else is the standard Trial Balance.
"""

import frappe
from frappe import _
from frappe.desk.reportview import build_match_conditions
from frappe.query_builder.functions import Sum
from frappe.utils import add_days, flt, getdate
from pypika.terms import Bracket, LiteralValue

from erpnext.accounts.report.financial_statements import (
	filter_accounts,
	filter_out_zero_value_rows,
	apply_additional_conditions,
)
from erpnext.accounts.report.trial_balance import trial_balance as tb
from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
from hr_services.custompy.audited_closing import CLOSING_ACCOUNT, COMPANY, patch_general_ledger

EXCLUDED_JV = "ACC-JV-2026-04060"
EXCLUDE_FROM = EXCLUDE_TO = getdate("2025-12-31")  # posting date of both excluded vouchers


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not (filters.company and filters.from_date and filters.to_date):
		frappe.throw(_("Company, From Date and To Date are required"))
	patch_general_ledger()
	tb.validate_company_permission(filters.company)
	if filters.company != COMPANY:
		frappe.throw(_("Zakat Trial Balance is only available for {0}").format(COMPANY))

	# The stored closing entries must be in the base figures so that they can be taken out again.
	filters.with_period_closing_entry_for_opening = 1
	filters.with_period_closing_entry_for_current_period = 1
	filters.show_unclosed_fy_pl_balances = 0
	tb.validate_filters(filters)

	if filters.to_date > EXCLUDE_TO and not frappe.db.exists(
		"Period Closing Voucher",
		{"company": COMPANY, "docstatus": 1, "period_end_date": EXCLUDE_TO},
	):
		frappe.throw(_("2025 is not closed. Use a To Date up to 31-12-2025, or close 2025 again first."))

	return tb.get_columns(), get_data(filters)


def get_data(filters):
	base_filters = frappe._dict(filters)
	base_filters.update(show_net_values=0, show_group_accounts=1, show_zero_values=1)
	base = {r["account"]: r for r in tb.get_data(base_filters) if r.get("account")}

	accounts = frappe.db.sql(
		"""select name, account_number, parent_account, account_name, root_type, report_type,
			is_group, lft, rgt from `tabAccount` where company=%s order by lft""",
		filters.company,
		as_dict=True,
	)
	accounts, accounts_by_name, parent_children_map = filter_accounts(accounts)

	for d in accounts:
		row = {} if d.is_group else base.get(d.name, {})
		for key in tb.value_fields:
			d[key] = flt(row.get(key))

	day_before = add_days(filters.from_date, -1)
	opening = get_excluded(filters, EXCLUDE_FROM, min(EXCLUDE_TO, day_before))
	period = get_excluded(
		filters, max(EXCLUDE_FROM, filters.from_date), min(EXCLUDE_TO, filters.to_date)
	)
	for excluded, dr, cr in ((opening, "opening_debit", "opening_credit"), (period, "debit", "credit")):
		for account, (debit, credit) in excluded.items():
			if d := accounts_by_name.get(account):
				d[dr] -= debit
				d[cr] -= credit

	if filters.to_date > EXCLUDE_TO:
		move_2025_result(filters, accounts_by_name, opening, period)

	for d in accounts:
		if not d.is_group:
			d["closing_debit"] = d["opening_debit"] + d["debit"]
			d["closing_credit"] = d["opening_credit"] + d["credit"]
			if filters.get("show_net_values"):
				tb.prepare_opening_closing(d)

	tb.accumulate_values_into_parents(accounts, accounts_by_name)
	currency = filters.presentation_currency or frappe.get_cached_value(
		"Company", filters.company, "default_currency"
	)
	data = tb.prepare_data(accounts, filters, parent_children_map, currency)
	return filter_out_zero_value_rows(
		data, parent_children_map, show_zero_values=filters.get("show_zero_values")
	)


def get_excluded(filters, start, end):
	"""{account: (debit, credit)} of the excluded entries, under the same filters as the report."""
	if getdate(start) > getdate(end):
		return {}
	gle = frappe.qb.DocType("GL Entry")
	query = (
		frappe.qb.from_(gle)
		.select(
			gle.account,
			gle.account_currency,
			Sum(gle.debit).as_("debit"),
			Sum(gle.credit).as_("credit"),
			Sum(gle.debit_in_account_currency).as_("debit_in_account_currency"),
			Sum(gle.credit_in_account_currency).as_("credit_in_account_currency"),
		)
		.where((gle.company == filters.company) & (gle.is_cancelled == 0))
		.where((gle.posting_date >= start) & (gle.posting_date <= end))
		.where(
			((gle.voucher_type == "Journal Entry") & (gle.voucher_no == EXCLUDED_JV))
			| (gle.voucher_type == "Period Closing Voucher")
		)
		.groupby(gle.account, gle.account_currency)
	)
	query = apply_additional_conditions("GL Entry", query, start, False, filters)
	if match_conditions := build_match_conditions("GL Entry"):
		query = query.where(Bracket(LiteralValue(match_conditions)))
	entries = query.run(as_dict=True)
	if filters.get("presentation_currency"):
		convert_to_presentation_currency(entries, get_currency(filters))

	totals = {}
	for e in entries:
		debit, credit = totals.get(e.account, (0, 0))
		totals[e.account] = (debit + flt(e.debit), credit + flt(e.credit))
	return totals


def move_2025_result(filters, accounts_by_name, opening, period):
	"""From 01-01-2026 the remaining 2025 result is in 331, not in income / expenses.

	The real closing entry was excluded above, so what is left in each P&L account is minus the
	net of its excluded entries (the account closes at 0 with them).
	"""
	in_opening = filters.from_date > EXCLUDE_TO
	dr, cr = ("opening_debit", "opening_credit") if in_opening else ("debit", "credit")
	total = 0
	for account in set(opening) | set(period):
		d = accounts_by_name.get(account)
		if not d or d.report_type != "Profit and Loss":
			continue
		left = -sum(x.get(account, (0, 0))[0] - x.get(account, (0, 0))[1] for x in (opening, period))
		total += left
		if in_opening:
			d[dr], d[cr] = d[dr] - left, d[cr]
		else:
			d[cr if left > 0 else dr] += abs(left)
	if d := accounts_by_name.get(CLOSING_ACCOUNT):
		d[dr if total > 0 else cr] += abs(total)
