from django.apps import AppConfig
from django.db.models.signals import post_migrate


class MembresConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "membres"
    verbose_name = "Membres"

    def ready(self):
        # Après chaque `migrate`, crée ou met à jour les groupes définis dans membres/droits.py.
        from allauth.account.signals import password_reset

        from . import connexion, droits

        post_migrate.connect(droits.creer_groupes, dispatch_uid="creer_groupes")
        # Un compte importé qui passe par « Mot de passe oublié » est activé lui aussi (#85).
        password_reset.connect(
            connexion.activer_apres_mot_de_passe_oublie, dispatch_uid="activer_compte"
        )
