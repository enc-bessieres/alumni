from django.urls import path

from . import views

app_name = "blog"

urlpatterns = [
    path("", views.liste, name="liste"),
    path("ecrire/", views.ecrire, name="ecrire"),
    path(
        "commentaires/<int:pk>/modifier/", views.modifier_commentaire, name="modifier_commentaire"
    ),
    path(
        "commentaires/<int:pk>/supprimer/",
        views.supprimer_commentaire,
        name="supprimer_commentaire",
    ),
    path("<slug:slug>/", views.detail, name="detail"),
    path("<slug:slug>/commenter/", views.commenter, name="commenter"),
    path("<slug:slug>/modifier/", views.modifier, name="modifier"),
    path("<slug:slug>/signaler/", views.signaler, name="signaler"),
    path("<slug:slug>/supprimer/", views.supprimer, name="supprimer"),
    path("<slug:slug>/aimer/", views.aimer, name="aimer"),
]
