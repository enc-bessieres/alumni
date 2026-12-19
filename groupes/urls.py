from django.urls import path

from . import views

app_name = "groupes"

urlpatterns = [
    path("", views.liste, name="liste"),
    path("creer/", views.creer, name="creer"),
    path("mes-classes/", views.mes_classes, name="mes_classes"),
    path("<slug:slug>/", views.detail, name="detail"),
    path("<slug:slug>/rejoindre/", views.rejoindre, name="rejoindre"),
    path("<slug:slug>/quitter/", views.quitter, name="quitter"),
    path("<slug:slug>/publier/", views.publier, name="publier"),
]
