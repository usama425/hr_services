from hrms.hr.doctype.job_offer.job_offer import JobOffer


class CustomJobOffer(JobOffer):
	def validate_duplicate_job_offer(self):
		"""Several open offers may use the same applicant email."""
