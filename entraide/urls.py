from django.urls import path

from . import views

app_name = "entraide"

urlpatterns = [
    path("", views.liste, name="liste"),
    path("<int:pk>/aider/", views.aider, name="aider"),
    path("<int:pk>/regler/", views.regler, name="regler"),
    path("aides/<int:pk>/remercier/", views.remercier, name="remercier"),
]
