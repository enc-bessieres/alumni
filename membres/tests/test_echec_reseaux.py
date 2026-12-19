from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import get_adapter
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, TestCase


class EchecDeConnexionParReseauTests(TestCase):
    """Le retour de Google ou LinkedIn joué deux fois : la seconde fois échoue toujours."""

    def setUp(self):
        self.requete = RequestFactory().get("/compte/google/login/callback/")

    def test_un_membre_deja_connecte_est_renvoye_a_l_accueil(self):
        self.requete.user = get_user_model().objects.create_user(
            "alice@exemple.test", "mot-de-passe-d-essai", prenom="Alice", nom="Exemple"
        )
        with self.assertRaises(ImmediateHttpResponse) as echec:
            get_adapter().on_authentication_error(self.requete, None)
        self.assertEqual(echec.exception.response.status_code, 302)

    def test_un_visiteur_voit_toujours_la_page_d_erreur(self):
        self.requete.user = AnonymousUser()
        # Pas d'exception : allauth affiche ensuite sa page « Échec de la connexion ».
        get_adapter().on_authentication_error(self.requete, None)
