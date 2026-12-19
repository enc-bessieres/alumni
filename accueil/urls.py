from django.urls import path

from . import application, views

app_name = "accueil"

urlpatterns = [
    path("", views.index, name="index"),
    path("hors-ligne/", application.hors_ligne, name="hors_ligne"),
    path("sante/", views.sante, name="sante"),
    path("sw.js", application.service_worker, name="service_worker"),
]
