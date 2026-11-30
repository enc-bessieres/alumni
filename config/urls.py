"""Adresses du site. Chaque application déclare les siennes dans son urls.py."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    # Connexion, déconnexion, mot de passe oublié… fournis par django-allauth.
    path("compte/", include("allauth.urls")),
    path("page/", include("pages_libres.urls")),
    path("", include("membres.urls")),  # /annuaire/ et /parametres/
    # Avant gabarit : /mentorat/ reste la page provisoire, ses sous-pages viennent d'ici.
    path("mentorat/", include("mentorat.urls")),
    path("", include("accueil.urls")),
    path("blog/", include("blog.urls")),
    path("evenements/", include("evenements.urls")),
    path("messages/", include("messagerie.urls")),
    path("", include("gabarit.urls")),
    path("fil/", include("fil.urls")),
]

# En développement seulement (DEBUG) : Django sert lui-même les fichiers envoyés.
# Sur le vrai serveur, static() ne renvoie rien : à décider sur l'issue #92.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
