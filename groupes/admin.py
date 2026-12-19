# Droits : permissions du groupe Administrateur, dans membres/droits.py (règle 3).
from django.contrib import admin

from notifications.models import notifier

from .models import Adhesion, Groupe


@admin.action(description="Valider les groupes sélectionnés")
def valider(modeladmin, request, queryset):
    """Rend le groupe visible et prévient son créateur."""
    for groupe in queryset.exclude(statut=Groupe.Statut.VALIDE):
        groupe.statut = Groupe.Statut.VALIDE
        groupe.save(update_fields=["statut"])
        if groupe.createur:
            notifier(
                groupe.createur,
                f"Votre groupe « {groupe.nom} » est validé : invitez-y vos camarades !",
                groupe.get_absolute_url(),
            )


@admin.action(description="Refuser les groupes sélectionnés")
def refuser(modeladmin, request, queryset):
    queryset.update(statut=Groupe.Statut.REFUSE)


class AdhesionInline(admin.TabularInline):
    model = Adhesion
    extra = 0
    autocomplete_fields = ["membre"]
    readonly_fields = ["cree_le"]


@admin.register(Groupe)
class GroupeAdmin(admin.ModelAdmin):
    """Les demandes de création arrivent « en attente » : le filtre par statut les liste."""

    list_display = ["nom", "statut", "promo", "createur", "cree_le"]
    list_filter = ["statut", "diplome"]
    search_fields = ["nom", "description"]
    readonly_fields = ["createur", "diplome", "promo", "cree_le"]
    inlines = [AdhesionInline]
    actions = [valider, refuser]
