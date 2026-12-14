# Droits : permissions du groupe Administrateur, dans membres/droits.py (règle 3).
from django.contrib import admin

from .models import ProfilMentorat, Relation, RetourExperience, Sujet


@admin.register(Sujet)
class SujetAdmin(admin.ModelAdmin):
    list_display = ["nom"]
    search_fields = ["nom"]


@admin.register(ProfilMentorat)
class ProfilMentoratAdmin(admin.ModelAdmin):
    list_display = ["membre", "role", "nb_max_mentores", "modifie_le"]
    list_filter = ["role", "sujets"]
    search_fields = ["membre__nom", "membre__prenom", "membre__email"]
    autocomplete_fields = ["membre"]
    filter_horizontal = ["sujets"]


class RetourInline(admin.TabularInline):
    """Les retours d'expérience, lus sur la page de la relation."""

    model = RetourExperience
    extra = 0
    fields = ["auteur", "texte", "ecrit_le"]
    readonly_fields = ["auteur", "texte", "ecrit_le"]


@admin.register(Relation)
class RelationAdmin(admin.ModelAdmin):
    """L'école consulte les relations de mentorat ; elle ne les modifie pas (droits.py)."""

    list_display = ["mentore", "mentor", "statut", "demandee_le", "repondue_le", "terminee_le"]
    list_filter = ["statut"]
    search_fields = ["mentor__nom", "mentor__prenom", "mentore__nom", "mentore__prenom"]
    date_hierarchy = "demandee_le"
    inlines = [RetourInline]
