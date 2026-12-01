// "General Ledger" opens our GL report: the same report as ERPNext's General Ledger, with the
// audited opening balances from 2025-01-01 (hr_services/report/gl). Search results, workspace
// links and the "View Ledger" / "Accounting Ledger" buttons on vouchers all route to
// query-report/General Ledger; they land on GL with the same filters. GL shows the title
// "General Ledger".
(function () {
	const FROM = "query-report/General Ledger";
	const TO = ["query-report", "GL"];

	function install() {
		if (!frappe.router || frappe.router.__hr_gl_redirect) return;
		const original = frappe.router.re_route.bind(frappe.router);
		frappe.router.re_route = function (sub_path) {
			if (sub_path === FROM) {
				// filters from the URL (?account=...) plus any set by the caller
				const from_url = frappe.utils.get_query_params ? frappe.utils.get_query_params() : {};
				frappe.route_options = Object.assign({}, from_url, frappe.route_options || {});
				frappe.set_route(TO);
				return true;
			}
			return original(sub_path);
		};
		frappe.router.__hr_gl_redirect = true;
	}

	install();
	$(document).on("startup", install);
})();
