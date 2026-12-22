"""Adresses du site. Chaque application déclare les siennes dans son urls.py."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from django.views.i18n import JavaScriptCatalog

urlpatterns = [
    path("admin/", admin.site.urls),
    # Page d'allauth fermée (#208) : un membre ne change pas seul son adresse de connexion, il
    # passe par l'équipe (#153). Placée avant allauth, elle renvoie vers Paramètres, en GET
    # comme en POST. Pour la rouvrir un jour : ACCOUNT_CHANGE_EMAIL = True et retirer cette ligne.
    path("compte/email/", RedirectView.as_view(pattern_name="membres:parametres")),
    # Connexion, déconnexion, mot de passe oublié… fournis par django-allauth.
    path("compte/", include("allauth.urls")),
    # Les applications qui ont leur propre début d'adresse, PAR ORDRE ALPHABÉTIQUE de l'adresse.
    # Une nouvelle application s'insère à sa place, jamais à la fin : deux PR qui ajoutent
    # chacune la leur n'entrent ainsi pas en conflit.
    path("blog/", include("blog.urls")),
    path("carte/", include("carte.urls")),
    path("coups-de-main/", include("entraide.urls")),
    path("debouches/", include("debouches.urls")),
    path("emplois/", include("offres.urls")),
    path("entreprises/", include("entreprises.urls")),
    path("envois/", include("envois.urls")),
    path("evenements/", include("evenements.urls")),
    path("fil/", include("fil.urls")),
    path("groupes/", include("groupes.urls")),
    path("images/", include("images.urls")),
    path("inviter/", include("invitations.urls")),
    # Les libellés français des boîtes de dialogue de l'éditeur de texte, hors back-office.
    path(
        "jsi18n/",
        JavaScriptCatalog.as_view(packages=["django_prose_editor"]),
        name="traductions-js",
    ),
    path("mentorat/", include("mentorat.urls")),
    path("messages/", include("messagerie.urls")),
    path("notifications/", include("notifications.urls")),
    path("page/", include("pages_libres.urls")),
    path("pilotage/", include("pilotage.urls")),
    path("recherche/", include("recherche.urls")),
    path("ressources/", include("ressources.urls")),
    # Les applications sans début d'adresse, à la fin et dans cet ordre : gabarit en dernier,
    # car ses pages provisoires « Bientôt disponible » ne doivent rien masquer.
    path("", include("datalumni.urls")),  # anciens liens de Datalumni : /directory, /profile/…
    path("", include("membres.urls")),  # /annuaire/ et /parametres/
    path("", include("accueil.urls")),
    path("", include("gabarit.urls")),
]

# En développement seulement (DEBUG) : Django sert lui-même les fichiers envoyés.
# Sur le vrai serveur, static() ne renvoie rien : à décider sur l'issue #92.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
