from django.urls import path

from . import views, vues_candidatures

app_name = "offres"

urlpatterns = [
    path("", views.liste, name="liste"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/postuler/", vues_candidatures.postuler, name="postuler"),
    path("mes-candidatures/", vues_candidatures.mes_candidatures, name="mes_candidatures"),
]
