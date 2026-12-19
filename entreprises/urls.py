from django.urls import path

from . import views

app_name = "entreprises"

urlpatterns = [
    path("", views.liste, name="liste"),
    path("<slug:slug>/", views.detail, name="detail"),
]
