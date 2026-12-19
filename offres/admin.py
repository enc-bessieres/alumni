from django.contrib import admin, messages
from django.db.models import Case, Value, When

from .models import Alerte, Offre
from .validation import publier_offre, refuser_offre


@admin.register(Offre)
class OffreAdmin(admin.ModelAdmin):
    list_display = ["titre", "organisation", "type_de_contrat", "statut", "creee_le"]
    list_filter = ["statut", "type_de_contrat"]
    search_fields = ["titre", "organisation"]
    list_select_related = ["type_de_contrat"]
    # Les offres en attente d'abord, puis les plus récentes.
    ordering = [
        Case(When(statut=Offre.Statut.EN_ATTENTE, then=Value(0)), default=Value(1)).asc(),
        "-creee_le",
    ]
    actions = ["publier", "refuser"]
    # Le statut change seulement par les deux actions : modifié dans la fiche, il contournerait
    # la permission « valider_offre » et l'auteur ne recevrait pas d'e-mail.
    readonly_fields = ["statut"]

    def has_valider_permission(self, request):
        """Appelée par Django pour les actions marquées permissions=["valider"]."""
        return request.user.has_perm("offres.valider_offre")

    @admin.action(description="Publier les offres sélectionnées", permissions=["valider"])
    def publier(self, request, queryset):
        self.appliquer(request, queryset, publier_offre, "publiée(s)")

    @admin.action(description="Refuser les offres sélectionnées", permissions=["valider"])
    def refuser(self, request, queryset):
        self.appliquer(request, queryset, refuser_offre, "refusée(s)")

    def appliquer(self, request, queryset, decision, participe):
        """Applique la décision à chaque offre, puis résume le résultat en haut de la page."""
        decidees = ignorees = sans_email = 0
        for offre in queryset:
            decidee, email_envoye = decision(request, offre)
            if not decidee:
                ignorees += 1
                continue
            decidees += 1
            if not email_envoye:
                sans_email += 1
        if decidees:
            self.message_user(request, f"{decidees} offre(s) {participe}.", messages.SUCCESS)
        if ignorees:
            texte = f"{ignorees} offre(s) ignorée(s) : leur statut ne permet pas cette décision."
            self.message_user(request, texte, messages.WARNING)
        if sans_email:
            texte = f"{sans_email} auteur(s) non prévenu(s) : offre sans auteur ou e-mail en échec."
            self.message_user(request, texte, messages.WARNING)


@admin.register(Alerte)
class AlerteAdmin(admin.ModelAdmin):
    """Les alertes des membres : à consulter, et à supprimer si un membre le demande."""

    list_display = ["membre", "resume", "creee_le"]
    search_fields = ["membre__nom", "membre__prenom", "q", "lieu"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
