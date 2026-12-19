# Droits : permissions du groupe Administrateur, dans membres/droits.py (règle 3).
from django.contrib import admin

from .models import Contact, Fiche


class ContactInline(admin.TabularInline):
    model = Contact
    extra = 1


@admin.register(Fiche)
class FicheAdmin(admin.ModelAdmin):
    """Le site, la présentation et les contacts d'une entreprise, ajoutés à sa page."""

    list_display = ["nom", "site_web", "siren"]
    search_fields = ["nom"]
    inlines = [ContactInline]
