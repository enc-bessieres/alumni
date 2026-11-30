from django.urls import path

from . import views

app_name = "fil"

urlpatterns = [
    path("", views.fil, name="fil"),
    path("<int:pk>/supprimer/", views.supprimer, name="supprimer"),
]
