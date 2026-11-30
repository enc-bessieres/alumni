from django.contrib import admin

from .models import Evenement


@admin.register(Evenement)
class EvenementAdmin(admin.ModelAdmin):
    list_display = ["titre", "slug", "date_debut", "date_fin", "lieu", "places", "publie"]
    list_filter = ["publie", "date_debut"]
    search_fields = ["titre", "lieu"]
    prepopulated_fields = {"slug": ["titre"]}
    autocomplete_fields = ["organisateur"]
    readonly_fields = ["legacy_id", "cree_le"]
    date_hierarchy = "date_debut"
