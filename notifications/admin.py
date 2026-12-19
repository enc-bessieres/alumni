from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["texte", "destinataire", "creee_le", "lue_le"]
    list_filter = ["lue_le"]
    search_fields = ["texte", "destinataire__email"]
    raw_id_fields = ["destinataire"]
