# Droits : permissions du groupe Administrateur, dans membres/droits.py (règle 3).
from django.contrib import admin

from .models import Invitation


@admin.register(Invitation)
class InvitationAdmin(admin.ModelAdmin):
    """Les invitations envoyées : pour répondre à quelqu'un qui demande d'où vient un e-mail."""

    list_display = ["email", "invitant", "envoyee_le"]
    search_fields = ["email", "invitant__nom", "invitant__prenom"]
    date_hierarchy = "envoyee_le"

    def has_add_permission(self, request):
        return False  # une invitation ne se crée que par la page, qui envoie l'e-mail

    def has_change_permission(self, request, obj=None):
        return False
