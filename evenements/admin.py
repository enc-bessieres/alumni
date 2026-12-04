from django.contrib import admin

from .models import Evenement, Inscription


class InscriptionInline(admin.TabularInline):
    model = Inscription
    extra = 0
    fields = ["membre", "visible_dans_liste", "inscrit_le"]
    readonly_fields = ["inscrit_le"]


@admin.register(Evenement)
class EvenementAdmin(admin.ModelAdmin):
    list_display = ["titre", "slug", "date_debut", "date_fin", "lieu", "places", "publie"]
    list_filter = ["publie", "date_debut"]
    search_fields = ["titre", "lieu"]
    prepopulated_fields = {"slug": ["titre"]}
    autocomplete_fields = ["organisateur"]
    readonly_fields = ["legacy_id", "cree_le"]
    date_hierarchy = "date_debut"
    inlines = [InscriptionInline]

    def get_inlines(self, request, obj=None):
        if obj is None:
            return []
        return super().get_inlines(request, obj)
