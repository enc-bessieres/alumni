# Droits : permissions du groupe Administrateur, dans membres/droits.py (règle 3).
from django.contrib import admin

from .models import Ville


@admin.register(Ville)
class VilleAdmin(admin.ModelAdmin):
    """Les villes de la carte. Une ville sans coordonnées n'a pas été trouvée : les saisir ici."""

    list_display = ["nom", "latitude", "longitude"]
    list_filter = [("latitude", admin.EmptyFieldListFilter)]
    search_fields = ["nom"]
