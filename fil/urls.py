from django.urls import path

from . import views

app_name = "fil"

urlpatterns = [
    path("", views.fil, name="fil"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/aimer/", views.aimer, name="aimer"),
    path("<int:pk>/voter/", views.voter, name="voter"),
    path("signaler/<slug:sorte>/<int:pk>/", views.signaler, name="signaler"),
    path("<int:pk>/supprimer/", views.supprimer, name="supprimer"),
    path("<int:pk>/modifier/", views.modifier, name="modifier"),
    path("<int:pk>/commenter/", views.commenter, name="commenter"),
    path(
        "commentaires/<int:pk>/modifier/", views.modifier_commentaire, name="modifier_commentaire"
    ),
    path(
        "commentaires/<int:pk>/supprimer/",
        views.supprimer_commentaire,
        name="supprimer_commentaire",
    ),
]
