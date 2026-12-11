import logging
import smtplib

from django.contrib import admin, messages
from django.core.mail import send_mail
from django.urls import reverse

from .models import Evenement, Inscription


class InscriptionInline(admin.TabularInline):
    model = Inscription
    extra = 0
    fields = ["membre", "visible_dans_liste", "inscrit_le"]
    readonly_fields = ["inscrit_le"]


journal = logging.getLogger(__name__)


@admin.register(Evenement)
class EvenementAdmin(admin.ModelAdmin):
    list_display = [
        "titre",
        "slug",
        "date_debut",
        "date_fin",
        "lieu",
        "places",
        "organisateur",
        "publie",
    ]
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

    actions = ["publier"]

    @admin.action(description="Publier")
    def publier(self, request, queryset):
        nb_publies = 0
        for evenement in queryset.filter(publie=False).select_related("organisateur"):
            evenement.publie = True
            evenement.save(update_fields=["publie"])
            nb_publies += 1
            organisateur = evenement.organisateur
            if organisateur and organisateur.email:
                lien = request.build_absolute_uri(
                    reverse("evenements:detail", kwargs={"slug": evenement.slug})
                )
                try:
                    send_mail(
                        subject=f"Votre événement « {evenement.titre} » est publié",
                        message=(
                            f"Bonjour,\n\n"
                            f"Votre proposition d'événement « {evenement.titre} » a été publiée.\n"
                            f"Vous pouvez le consulter ici : {lien}\n"
                        ),
                        from_email=None,
                        recipient_list=[organisateur.email],
                    )
                except (smtplib.SMTPException, OSError):
                    journal.exception(
                        "E-mail de publication non envoyé pour l'événement %s", evenement.pk
                    )
        self.message_user(
            request,
            f"{nb_publies} événement(s) publié(s).",
            level=messages.SUCCESS,
        )
