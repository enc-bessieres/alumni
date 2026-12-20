from django.urls import path

from . import views, vues_alertes, vues_candidatures, vues_enregistrees

app_name = "offres"

urlpatterns = [
    path("", views.liste, name="liste"),
    path("alertes/", vues_alertes.alertes, name="alertes"),
    path("alertes/<int:pk>/supprimer/", vues_alertes.supprimer_alerte, name="supprimer_alerte"),
    path("deposer/", views.deposer, name="deposer"),
    path("enregistrees/", vues_enregistrees.enregistrees, name="enregistrees"),
    path("mes-offres/", views.mes_offres, name="mes_offres"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/enregistrer/", vues_enregistrees.enregistrer, name="enregistrer"),
    path("<int:pk>/modifier/", views.modifier, name="modifier"),
    path("<int:pk>/pourvue/", views.marquer_pourvue, name="marquer_pourvue"),
    path("<int:pk>/postuler/", vues_candidatures.postuler, name="postuler"),
    path("mes-candidatures/", vues_candidatures.mes_candidatures, name="mes_candidatures"),
]
