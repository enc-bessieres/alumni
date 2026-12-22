"""Réglages Django du projet Alumni ENC Bessières.

Toutes les valeurs propres à un poste ou à un serveur (secrets, base, e-mail)
viennent des variables d'environnement, définies dans le fichier .env.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.environ.get("DJANGO_DEBUG") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost").split(",")

# Sur un serveur, le site est derrière un proxy qui porte le HTTPS (docs/deploiement.md).
# DJANGO_HTTPS=1 : Django fait confiance à l'en-tête du proxy pour savoir que la page est en
# HTTPS, n'envoie ses cookies que par HTTPS, et accepte les formulaires venus de ces adresses.
HTTPS = os.environ.get("DJANGO_HTTPS") == "1"
if HTTPS:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    CSRF_TRUSTED_ORIGINS = [f"https://{hote}" for hote in ALLOWED_HOSTS]

INSTALLED_APPS = [
    "config.apps.AdminDuProjet",  # le back-office de Django (voir config/admin.py)
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Fonctions propres à PostgreSQL, dont la recherche sans accents de l'annuaire (unaccent)
    "django.contrib.postgres",
    # Connexion, mot de passe oublié, puis Google et LinkedIn (django-allauth)
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "allauth.socialaccount.providers.openid_connect",  # LinkedIn
    # Éditeur de texte riche (docs/decisions/0002-editeur-de-texte.md)
    "django_prose_editor",
    # Les applications du projet, PAR ORDRE ALPHABÉTIQUE. Une nouvelle application s'insère à sa
    # place, jamais à la fin : deux PR qui ajoutent chacune la leur n'entrent ainsi pas en conflit.
    "accueil",
    "blog",
    "carte",
    "datalumni",
    "debouches",
    "entraide",
    "entreprises",
    "envois",
    "evenements",
    "fil",
    "gabarit",  # Steeve : gabarit des pages, menu, application installable
    "groupes",
    "invitations",
    "membres",  # Alex : comptes, profils, annuaire
    "mentorat",  # Steeve : mentorat
    "messagerie",  # Steeve : messagerie privée
    "moderation",
    "notifications",  # Steeve : notifications dans le site
    "offres",
    "pages_libres",
    "pilotage",
    "recherche",
    "referentiels",  # Luc : sites, niveaux, diplômes
    "ressources",
    "texte_riche",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]

ROOT_URLCONF = "config.urls"

# En développement, les gabarits sont relus à chaque requête : une
# modification s'affiche sans redémarrer le serveur.
_LOADERS = [
    "django.template.loaders.filesystem.Loader",
    "django.template.loaders.app_directories.Loader",
]
if not DEBUG:
    _LOADERS = [("django.template.loaders.cached.Loader", _LOADERS)]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "gabarit.context_processors.menu",
                "gabarit.context_processors.compte",
                "gabarit.context_processors.pied_de_page",
            ],
            "loaders": _LOADERS,
        },
    },
]

ASGI_APPLICATION = "config.asgi.application"
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["POSTGRES_DB"],
        "USER": os.environ["POSTGRES_USER"],
        "PASSWORD": os.environ["POSTGRES_PASSWORD"],
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}

# Le compte de connexion est notre modèle Membre (membres/models.py). Il doit être déclaré
# avant la première migration qui crée les tables de connexion : Django ne sait pas en changer
# ensuite. Datalumni ne fournit pas les mots de passe : chaque compte importé définit le sien
# par un lien reçu par e-mail à sa première connexion (#85, docs/migration/export-reel.md).
AUTH_USER_MODEL = "membres.Membre"

# --- Connexion avec django-allauth -----------------------------------------------------------
# La connexion commence par l'adresse e-mail seule, puis le mot de passe ou, pour un compte
# importé de Datalumni, un lien reçu par e-mail (#85, membres/connexion.py).
LOGIN_URL = "membres:connexion"
LOGIN_REDIRECT_URL = "accueil:index"
# ModelBackend : le back-office de Django ; celui d'allauth : la connexion par e-mail du site.
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]
ACCOUNT_LOGIN_METHODS = {"email"}  # on se connecte avec son e-mail

# Connexion avec Google ou LinkedIn. Un bouton n'apparaît que si ses deux clés sont dans .env
# (docs/deploiement.md) : sans clé, le site fonctionne comme avant.
# - L'adresse e-mail fait le lien : si Google ou LinkedIn certifie une adresse déjà connue du
#   site, c'est ce compte qui s'ouvre (un compte importé de Datalumni entre ainsi en un clic).
# - Une adresse inconnue passe par notre formulaire d'inscription (catégorie, CGU), puis par
#   la validation de l'équipe, comme toute inscription (décision 0005).
SOCIALACCOUNT_ADAPTER = "membres.adapter.AdaptateurReseaux"
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True
SOCIALACCOUNT_AUTO_SIGNUP = False
SOCIALACCOUNT_PROVIDERS = {}
if os.environ.get("GOOGLE_CLIENT_ID"):
    SOCIALACCOUNT_PROVIDERS["google"] = {
        "APPS": [
            {
                "client_id": os.environ["GOOGLE_CLIENT_ID"],
                "secret": os.environ.get("GOOGLE_CLIENT_SECRET", ""),
            }
        ],
        "SCOPE": ["profile", "email"],
    }
if os.environ.get("LINKEDIN_CLIENT_ID"):
    # LinkedIn passe par le protocole standard OpenID Connect.
    SOCIALACCOUNT_PROVIDERS["openid_connect"] = {
        "APPS": [
            {
                "provider_id": "linkedin",
                "name": "LinkedIn",
                "client_id": os.environ["LINKEDIN_CLIENT_ID"],
                "secret": os.environ.get("LINKEDIN_CLIENT_SECRET", ""),
                "settings": {"server_url": "https://www.linkedin.com/oauth"},
            }
        ],
    }
ACCOUNT_USER_MODEL_USERNAME_FIELD = None  # notre Membre n'a pas d'identifiant
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
# Nos champs en plus à l'inscription : identité, catégorie, CGU (membres/inscription.py).
ACCOUNT_SIGNUP_FORM_CLASS = "membres.inscription.InscriptionForm"
# Un clic sur le lien de vérification connecte le nouveau membre (allauth ne le fait que dans
# le navigateur qui a servi à s'inscrire). Une inscription refusée reste dehors (adapter.py).
ACCOUNT_LOGIN_ON_EMAIL_CONFIRMATION = True
# Les limites d'allauth comptent par adresse IP. Derrière le proxy de l'hébergeur, Django ne
# voit que l'adresse du proxy : sans ce réglage, tous les visiteurs auraient la même et la
# limite d'inscriptions vaudrait pour tout le site. 0 en développement (pas de proxy) ; en
# production, le nombre de proxys devant le site, à fixer dans .env avec l'hébergeur.
ALLAUTH_TRUSTED_PROXY_COUNT = int(os.environ.get("ALLAUTH_TRUSTED_PROXY_COUNT", "0"))
# Inscription ouverte à tous (décision 0005) : on limite le nombre de comptes créés depuis
# une même adresse IP (allauth autorise 20 par minute par défaut).
ACCOUNT_RATE_LIMITS = {
    "signup": "5/m/ip,20/h/ip",
    # Lien de la première connexion et mot de passe oublié (#85) : la limite d'allauth par
    # minute, plus un plafond par heure pour une même adresse, contre l'inondation d'une boîte.
    "reset_password": "20/m/ip,5/m/key,10/h/key",
}
# Une adresse doit être vérifiée avant de se connecter. Les comptes importés de Datalumni
# arrivent sans mot de passe et avec une adresse non vérifiée : c'est le lien de la première
# connexion (#85) qui la vérifie, avec le mot de passe.
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_ADAPTER = "membres.adapter.AdaptateurCompte"
# La page du mot de passe, avec l'adresse saisie à l'étape 1 déjà remplie (#85).
ACCOUNT_FORMS = {"login": "membres.connexion.FormulaireConnexion"}
# Mot de passe oublié : aucun e-mail n'est envoyé à une adresse qui n'est pas celle d'un membre.
ACCOUNT_EMAIL_UNKNOWN_ACCOUNTS = False
# Le lien reçu par e-mail est valable une heure (Django le garde 3 jours par défaut).
PASSWORD_RESET_TIMEOUT = 60 * 60

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Europe/Paris"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
# Fichiers envoyés par les membres (images d'articles, photos de profil…) : voir l'issue #92.
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# E-mails : en développement, tout part dans Mailpit (http://localhost:8026).
EMAIL_HOST = os.environ.get("EMAIL_HOST", "mailpit")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "1025"))
# Pour un vrai service d'envoi (production) : identifiant, mot de passe et chiffrement.
# Vides en développement et en recette, où tout part dans Mailpit.
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS") == "1"
# Ce que le service d'envoi accepte par jour pour les envois groupés (300 chez Brevo, gratuit).
ENVOIS_PAR_JOUR = int(os.environ.get("ENVOIS_PAR_JOUR", "250"))
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "alumni@bessieres-alumni.org")
# L'adresse du site, pour les liens des e-mails envoyés sans requête (résumé de la semaine).
ADRESSE_DU_SITE = os.environ.get("ADRESSE_DU_SITE") or (
    f"https://{ALLOWED_HOSTS[0]}" if HTTPS else "http://localhost:8000"
)

# Mot de passe commun des faux membres créés par charger_donnees_dev (développement uniquement :
# la commande refuse de tourner sans DJANGO_DEBUG=1).
MOT_DE_PASSE_DONNEES_DEV = os.environ.get("MOT_DE_PASSE_DONNEES_DEV", "motdepasse-factice")
# Sur un serveur de recette, DJANGO_DEBUG reste à 0 (pas de page d'erreur détaillée en ligne) :
# FAUSSES_DONNEES=1 autorise quand même charger_donnees_dev. Jamais en production.
FAUSSES_DONNEES = os.environ.get("FAUSSES_DONNEES") == "1"
