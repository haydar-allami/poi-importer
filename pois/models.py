from django.db import models


class PointOfInterest(models.Model):
	name = models.CharField(max_length=255)
	external_id = models.CharField(max_length=128, db_index=True)
	source = models.CharField(max_length=16, db_index=True)
	category = models.CharField(max_length=128, db_index=True)
	latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
	longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
	description = models.TextField(blank=True, default="")
	average_rating = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		unique_together = ("external_id", "source")
		ordering = ["name", "external_id"]

	def __str__(self) -> str:
		return f"{self.name} ({self.category})"


