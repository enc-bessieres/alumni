# Droits : permissions du groupe Administrateur, dans membres/droits.py (règle 3).
from django.contrib import admin

from .models import Categorie, Ressource


@admin.register(Categorie)
class CategorieAdmin(admin.ModelAdmin):
    list_display = ["nom", "ordre"]
    list_editable = ["ordre"]
    search_fields = ["nom"]


@admin.action(description="Publier les ressources sélectionnées")
def publier(modeladmin, request, queryset):
    queryset.update(publiee=True)


@admin.register(Ressource)
class RessourceAdmin(admin.ModelAdmin):
    """Les propositions des membres arrivent non publiées : le filtre « publiée » les liste."""

    list_display = [
        "titre",
        "categorie",
        "publiee",
        "a_la_une",
        "consultations",
        "proposee_par",
        "cree_le",
    ]
    list_editable = ["publiee", "a_la_une"]
    list_filter = ["publiee", "a_la_une", "categorie"]
    search_fields = ["titre", "description"]
    readonly_fields = ["proposee_par", "consultations", "cree_le"]
    actions = [publier]
