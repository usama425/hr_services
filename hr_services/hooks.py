from . import __version__ as app_version

app_name = "hr_services"
app_title = "HR Services"
app_publisher = "Elite Resources"
app_description = "HR Additional Services"
app_email = "usamanaveed9263@gmail.com"
app_license = "MIT"

# Installed before this app. The Lending app (Loan Management since v15) is optional:
# install it to use employee advances and the loan reports (see lending_compat.py).
required_apps = ["erpnext", "hrms"]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/hr_services/css/hr_services.css"
# app_include_js = "/assets/hr_services/js/hr_services.js"

# include js, css files in header of web template
# web_include_css = "/assets/hr_services/css/hr_services.css"
# web_include_js = "/assets/hr_services/js/hr_services.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "hr_services/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {"Employee" : "customjs/employee.js",
              "Sales Invoice": "customjs/sales_invoice.js",
              "Project": "customjs/project.js",
              "Payroll Entry": "customjs/payroll_entry.js",
              "Journal Entry": "customjs/journal_entry.js",
              "Purchase Invoice": "customjs/purchase_invoice.js",
              "Asset Category": "customjs/asset_category.js",
              "Job Offer": "customjs/job_offer.js",
              "Contract": "customjs/contract.js",
              "Job Opening": "customjs/job_opening.js",
              "Job Applicant": "customjs/job_applicant.js",
              "Job Requisition": "customjs/job_requisition.js"
              }
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
doctype_list_js = {"Employee": "customjs/employee_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
#	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
#	"methods": "hr_services.utils.jinja_methods",
#	"filters": "hr_services.utils.jinja_filters"
# }

# Installation
# ------------

before_install = "hr_services.install.before_install"
# after_install = "hr_services.install.after_install"

# Teams Excel Notify polls every minute; don't write a Scheduled Job Log row each time
# (errors still go to the Error Log).
# While a site is in maintenance mode with `show_expiry_notice` set in its
# site_config, show the "ERPNext version is about to expire" page instead of
# Frappe's default "Updating" page. See hr_services/expiry_notice.py.
page_renderer = ["hr_services.expiry_notice.ExpiryNoticePage"]

# Scheduled maintenance (see hr_services/scheduled_maintenance.py): a countdown banner
# on the desk and login page, then every request is blocked from the start time.
app_include_js = ["/assets/hr_services/js/maintenance_banner.js", "/assets/hr_services/js/gl_redirect.js"]
web_include_js = ["/assets/hr_services/js/maintenance_banner.js"]
before_request = [
	"hr_services.scheduled_maintenance.before_request",
	# General Ledger shows the audited 31-12-2024 closing (see custompy/audited_closing.py)
	"hr_services.custompy.audited_closing.patch_general_ledger",
	"hr_services.custompy.zatca_manual.patch_quietly",
]
before_job = [
	"hr_services.custompy.audited_closing.patch_general_ledger",
	"hr_services.custompy.zatca_manual.patch_quietly",
]

after_sync = ["hr_services.teams_excel_notify.install.quiet_scheduler_log"]
# Runs before any app's patches (see upgrade_compat.fill_contract_party_full_name).
before_migrate = ["hr_services.upgrade_compat.before_migrate"]
after_migrate = [
	"hr_services.teams_excel_notify.install.quiet_scheduler_log",
	"hr_services.lending_compat.convert_v14_loans_if_needed",
	"hr_services.lending_compat.fix_converted_loan_data",
	"hr_services.lending_compat.ensure_loan_accrual_frequency",
	"hr_services.lending_compat.convert_v15_accruals_to_demands",
	"hr_services.lending_compat.sync_advance_type_field",
	"hr_services.upgrade_compat.after_migrate",
	# Recruitment Status Board + HRMS "Job Offer Status" chart showing the recruitment stages
	"hr_services.recruitment.dashboard.after_migrate",
]

# Uninstallation
# ------------

# before_uninstall = "hr_services.uninstall.before_uninstall"
# after_uninstall = "hr_services.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

before_app_install = "hr_services.lending_compat.before_app_install"
after_app_install = "hr_services.lending_compat.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "hr_services.utils.before_app_uninstall"
after_app_uninstall = "hr_services.lending_compat.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "hr_services.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
#	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# The expiry notification doctypes are Administrator-only. The role permission in
# each doctype JSON grants the "Administrator" role alone, and this hook additionally
# checks the session user, so assigning that role to somebody else is not enough.
has_permission = {
    "Contract Expiry Notification Settings": "hr_services.permissions.notification_access.only_administrator",
    "Contract Expiry Notification Log": "hr_services.permissions.notification_access.only_administrator",
    "PO Expiry Notification Settings": "hr_services.permissions.notification_access.only_administrator",
    "PO Expiry Notification Log": "hr_services.permissions.notification_access.only_administrator",
    "ERC Task Settings": "hr_services.permissions.notification_access.only_administrator",
    # A task is visible only to its assignee, its assigner and anyone CC'd.
    "ERC Task": "hr_services.permissions.erc_task.has_permission",
    # Print formats only for document types the user can read.
    "Print Format": "hr_services.permissions.print_format.has_permission",
}

permission_query_conditions = {
    "ERC Task": "hr_services.permissions.erc_task.get_permission_query_conditions",
    "Print Format": "hr_services.permissions.print_format.get_permission_query_conditions",
}

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
#	"ToDo": "custom_app.overrides.CustomToDo"
# }
override_doctype_class = {
    "Employee": "hr_services.overrides.employee_master.CustomEmployeeMaster",
    "Payroll Entry": "hr_services.overrides.payroll_entry.CustomPayrollEntry",
    "Contract": "hr_services.overrides.contract.CustomContract",
    # No duplicate applicant email check on Job Offer
    "Job Offer": "hr_services.overrides.job_offer.CustomJobOffer",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	# "*": {
	# 	"on_update": "method",
	# 	"on_cancel": "method",
	# 	"on_trash": "method"
	# }
    "Employee": {
        "on_update": "hr_services.custompy.employee.update_salary",
        "before_insert": "hr_services.custompy.employee.check_id",
        # Personal details become required only once the employee leaves Under Recruitment.
        "validate": [
            "hr_services.recruitment.job_offer_flow.relax_mandatory_while_under_recruitment",
            # IBAN Certificate, Certificate/Diploma, Passport, CV and Job Offer to activate.
            "hr_services.recruitment.job_offer_flow.require_documents_to_activate",
        ]
    },
    # Recruitment flow (workflow "Job Offer Recruitment"): stage checks, update log,
    # and the recruitment Excel sheet sync.
    "Job Offer": {
        "validate": [
            "hr_services.recruitment.job_offer_flow.validate",
            "hr_services.recruitment.education_discount.set_education_discount",
            "hr_services.custompy.job_offer.set_total_salary",
        ],
        "before_update_after_submit": [
            "hr_services.recruitment.job_offer_flow.validate",
            "hr_services.custompy.job_offer.set_total_salary",
        ],
        "on_change": "hr_services.recruitment.job_offer_flow.on_change",
        "on_cancel": "hr_services.recruitment.job_offer_flow.on_cancel"
    },
    "Journal Entry": {
        "on_update_after_submit": "hr_services.custompy.journal_entry.repost_if_references_changed"
    },
    # The audited 2024 closing snapshot can only be removed via audited_closing.undo
    "Period Closing Voucher": {
        "before_cancel": "hr_services.custompy.audited_closing.protect_snapshot",
        "on_trash": "hr_services.custompy.audited_closing.protect_snapshot",
    },
    "Sales Invoice": {
        # ZATCA: submitting creates the QR only, never sends (see zatca_manual.py)
        "before_submit": "hr_services.custompy.zatca_manual.before_submit",
        "on_submit": "hr_services.custompy.sales_invoice.new_rec",
        # Deletes the submitted draft once zatca_erpgulf's on_submit hook is done
        "on_change": "hr_services.custompy.sales_invoice.remove_submitted_draft",
        "before_validate": "hr_services.custompy.sales_invoice.allow_posting_date_edit",
        # a full return takes its invoice's VAT/totals (no 0.001 rounding gap left outstanding)
        "validate": "hr_services.custompy.sales_invoice.copy_invoice_amounts_to_full_return",
        "before_insert": "hr_services.custompy.sales_invoice.check_outstanding",
        "on_update": "hr_services.custompy.sales_invoice.check_outstanding",
        # finance editors may change item descriptions after submit (not ZATCA-cleared)
        "before_update_after_submit": [
            "hr_services.custompy.sales_invoice.validate_description_update_after_submit",
            # Due Date editable after submit (Payment Schedule synced afterwards)
            "hr_services.custompy.sales_invoice.hold_due_date_change",
        ],
        "on_update_after_submit": "hr_services.custompy.sales_invoice.apply_due_date_change"
    },
    "Purchase Invoice": {
        "before_insert": "hr_services.custompy.purchase_invoice.check_inv"
    },
    "Contract": {
        "before_insert": [
            "hr_services.custompy.contract.check_job_offer",
            "hr_services.recruitment.job_offer_flow.contract_before_insert"
        ],
        "on_update": "hr_services.custompy.contract.validate_after_save",
        # Submitted -> offer "Contract Sent"; marked signed -> Under Recruitment employee.
        "on_submit": "hr_services.recruitment.job_offer_flow.contract_on_submit",
        "on_update_after_submit": "hr_services.recruitment.job_offer_flow.contract_on_update_after_submit"
    },
    "Payroll Entry": {
        # NOTE: do NOT hook on_submit to create salary slips — the HRMS core
        # on_submit already calls create_salary_slips(). A second creator here
        # produced duplicate slips (two concurrent jobs → 2x per employee).
        # Correct slip creation now relies on the core, with the erc Posting Run
        # ensuring proper scoping + Salary Structure Assignments beforehand.
        #
        # On 'Approved by FM' (a post-submit workflow transition), auto-create
        # the client Sales Invoice via the existing generator.
        "on_update_after_submit": "hr_services.custompy.payroll_entry.auto_generate_invoice_on_approval",
        # Under Recruitment employees must never be paid.
        "validate": "hr_services.custompy.under_recruitment.validate_payroll_entry"
    },
    "Salary Slip": {
        "validate": "hr_services.custompy.under_recruitment.validate_salary_slip"
    },
    # A cancelled Additional Salary must not stay linked on draft slips
    # ("Cannot link cancelled document" on Payroll Entry submit).
    "Additional Salary": {
        "on_cancel": "hr_services.custompy.additional_salary.remove_from_draft_salary_slips"
    },
    # External (non @eliteresources.co) users are portal-only: no desk roles,
    # always Website User. Must run on every save because ERPNext re-adds the
    # "Employee" role whenever the linked Employee record is saved.
    "User": {
        "validate": "hr_services.portal.access.enforce_portal_only"
    }
}

# Scheduled Tasks
# ---------------

scheduler_events = {
    "cron": {
        "0 6 20 * *": [
            "hr_services.cron_auto_email.iqama_expiry_report.send_email"
        ],
        "0 6 22 * *": [
            "hr_services.cron_auto_email.probation_period_ended.send_email"
        ],
        # 09:00 Asia/Riyadh: expiry warnings. Everything configurable for each one
        # lives in its own Settings doctype, so no code change is needed to adjust
        # recipients, templates or the notice window.
        "0 9 * * *": [
            "hr_services.cron_auto_email.contract_expiry_notification.send_contract_expiry_notifications",
            "hr_services.cron_auto_email.po_expiry_notification.send_po_expiry_notifications",
            "hr_services.cron_auto_email.task_notifications.send_due_and_reminder_emails"
        ],
        # Teams Excel Notify: check every watched Excel file once a minute.
        "* * * * *": [
            "hr_services.teams_excel_notify.tasks.poll_all"
        ],
    },
	"daily": [
		"hr_services.hr_services.doctype.contract_for_part_timers.contract_for_part_timers.update_status_for_contracts"
	],
    # "all": [
	# 	"hr_services.tasks.all"
	# ],
	# "hourly": [
	# 	"hr_services.tasks.hourly"
	# ],
	# "weekly": [
	# 	"hr_services.tasks.weekly"
	# ],
	# "monthly": [
	# 	"hr_services.tasks.monthly"
	# ],
}

# Testing
# -------

# before_tests = "hr_services.install.before_tests"

# Overriding Methods
# ------------------------------
#
override_whitelisted_methods = {
    "frappe.desk.doctype.dashboard_chart.dashboard_chart.get": "hr_services.override_methods.dashboard_chart.get",
    # Replaces the "Submit Draft Invoice" Server Script (Submit without ZATCA)
    "submit_draft_invoice": "hr_services.custompy.sales_invoice.submit_draft_invoice",
	#"frappe.desk.doctype.event.event.get_events": "hr_services.event.get_events"
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
override_doctype_dashboards = {
    "Employee": "hr_services.overrides.dashboard_overrides.get_dashboard_for_employee",
    "Payroll Entry": "hr_services.overrides.dashboard_overrides.get_dashboard_for_payroll_entry",
    "Job Applicant": "hr_services.overrides.dashboard_overrides.get_data_for_job_applicant",
}

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["hr_services.utils.before_request"]
# after_request = ["hr_services.utils.after_request"]

# Job Events
# ----------
# before_job = ["hr_services.utils.before_job"]
# after_job = ["hr_services.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
#	{
#		"doctype": "{doctype_1}",
#		"filter_by": "{filter_by}",
#		"redact_fields": ["{field_1}", "{field_2}"],
#		"partial": 1,
#	},
#	{
#		"doctype": "{doctype_2}",
#		"filter_by": "{filter_by}",
#		"partial": 1,
#	},
#	{
#		"doctype": "{doctype_3}",
#		"strict": False,
#	},
#	{
#		"doctype": "{doctype_4}"
#	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
#	"hr_services.auth.validate"
# ]

fixtures = [
    {
        "dt": "Workflow",
        "filters":[["is_active", "=", 1]]
    },
    {
        "dt": "Role",
        "filters":[["is_custom", "=", 1]]
    },
    {
        "dt": "File",
        "filters":[["folder", "=", "Home"],
                   ["is_folder", "=", 1]]
    },
    {
        "dt": "Workflow State"
    },
    {
        "dt": "Workflow Action Master"
    },
    {
        "dt": "Invoice Type"
    },
    {
        "dt": "Module Profile"
    },
    {
        "dt": "Salary Items"
    },
    {
        "dt": "Employees Category By Age"
    },
    {
        "dt": "Terms and Conditions"
    },
]