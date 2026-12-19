from django.urls import path

from . import views

app_name = "messagerie"

urlpatterns = [
    path("", views.liste, name="liste"),
    path("<int:pk>/", views.conversation, name="conversation"),
    path("<int:pk>/nouveaux/", views.nouveaux, name="nouveaux"),
    path("ecrire/<int:pk>/", views.ecrire, name="ecrire"),
    path("non-lues/", views.pastille, name="pastille"),
]
