from django.urls import path

from . import views

app_name = "ressources"

urlpatterns = [
    path("", views.liste, name="liste"),
    path("proposer/", views.proposer, name="proposer"),
    path("<int:pk>/ouvrir/", views.ouvrir, name="ouvrir"),
]
