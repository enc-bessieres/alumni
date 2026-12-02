from django.urls import path

from . import views

app_name = "mentorat"

urlpatterns = [
    path("", views.liste_des_mentors, name="liste"),
    path("mes-preferences/", views.mes_preferences, name="mes_preferences"),
]
