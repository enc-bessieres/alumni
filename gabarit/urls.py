"""Pages provisoires « Bientôt disponible ».

Quand un domaine livre sa vraie page, il supprime sa ligne ici,
déclare ses adresses dans sa propre application et met à jour gabarit/menu.py.
"""

from django.urls import path

from . import views

app_name = "gabarit"

urlpatterns = [
    path("groupes/", views.bientot, {"titre": "Groupes"}, name="groupes"),
    path("actualites/", views.bientot, {"titre": "Actualités"}, name="actualites"),
    path("ressources/", views.bientot, {"titre": "Ressources"}, name="ressources"),
]
