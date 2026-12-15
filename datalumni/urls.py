"""Les anciens liens de Datalumni (#159), avec ou sans « / » final comme chez Datalumni."""

from django.urls import path

from . import anciens_liens

app_name = "datalumni"

urlpatterns = [
    path("directory", anciens_liens.annuaire, name="annuaire"),
    path("directory/", anciens_liens.annuaire),
    path("profile/<uuid:legacy_id>", anciens_liens.profil, name="profil"),
    path("profile/<uuid:legacy_id>/", anciens_liens.profil),
]
