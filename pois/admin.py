from django.contrib import admin
from .models import PointOfInterest


@admin.register(PointOfInterest)
class PointOfInterestAdmin(admin.ModelAdmin):
	list_display = ("id", "name", "external_id", "category", "average_rating")
	search_fields = ("id", "external_id")
	list_filter = ("category",)
	ordering = ("name",)


