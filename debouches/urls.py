from django.urls import path

from . import views

app_name = "debouches"

urlpatterns = [
    path("", views.liste, name="liste"),
    path("<slug:adresse>/", views.detail, name="detail"),
]
