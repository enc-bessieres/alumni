from django.urls import path

from . import views

app_name = "mentorat"

urlpatterns = [
    path("", views.liste_des_mentors, name="liste"),
    path("mes-preferences/", views.mes_preferences, name="mes_preferences"),
    path("mes-relations/", views.mes_relations, name="mes_relations"),
    path("mes-relations/<int:pk>/repondre/", views.repondre, name="repondre"),
    path("mes-relations/<int:pk>/retour/", views.ecrire_un_retour, name="retour"),
    path("mes-relations/<int:pk>/terminer/", views.terminer, name="terminer"),
    path("solliciter/<int:pk>/", views.solliciter, name="solliciter"),
]
