from django.urls import path

from . import adresse_perdue, connexion, suppression, validation, views

app_name = "membres"

urlpatterns = [
    path("annuaire/", views.annuaire, name="annuaire"),
    path("annuaire/<int:pk>/", views.fiche, name="fiche"),
    path("parametres/", views.parametres, name="parametres"),
    path(
        "parametres/supprimer-mon-compte/",
        suppression.supprimer_mon_compte,
        name="supprimer_mon_compte",
    ),
    path("profil/", views.profil, name="profil"),
    path("profil/photo/", views.photo, name="photo"),
]

# « Je n'ai plus accès à cette adresse » (#153). Ajoutée à part, comme les blocs ci-dessous.
urlpatterns += [
    path("adresse-perdue/", adresse_perdue.adresse_perdue, name="adresse_perdue"),
    path(
        "adresse-perdue/transmise/",
        adresse_perdue.demande_transmise,
        name="demande_transmise",
    ),
]

# Page des validateurs (#89). Ajoutée à part, pour ne pas toucher aux lignes de la liste
# ci-dessus que d'autres PR modifient.
urlpatterns += [
    path("validation/", validation.inscriptions_en_attente, name="validation"),
    path("validation/<int:pk>/", validation.decider, name="decider"),
]

# La connexion commence par l'adresse e-mail seule (#85). Ajoutée à part, comme la validation.
urlpatterns += [
    path("connexion/", connexion.connexion, name="connexion"),
    path(
        "connexion/<uidb64>/<jeton>/",
        connexion.definir_mot_de_passe,
        name="definir_mot_de_passe",
    ),
]
