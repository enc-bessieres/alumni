from allauth.account.models import EmailAddress
from allauth.core import context
from allauth.socialaccount.adapter import get_adapter
from allauth.socialaccount.helpers import complete_social_login
from allauth.socialaccount.models import SocialAccount, SocialLogin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from membres.models import Membre

GOOGLE = {"google": {"APPS": [{"client_id": "identifiant-de-test", "secret": "secret-de-test"}]}}
LINKEDIN = {
    "openid_connect": {
        "APPS": [
            {
                "provider_id": "linkedin",
                "name": "LinkedIn",
                "client_id": "identifiant-de-test",
                "secret": "secret-de-test",
                "settings": {"server_url": "https://www.linkedin.com/oauth"},
            }
        ]
    }
}


class BoutonsTests(TestCase):
    def test_sans_cle_aucun_bouton(self):
        reponse = self.client.get(reverse("membres:connexion"))
        self.assertNotContains(reponse, "Continuer avec")

    @override_settings(SOCIALACCOUNT_PROVIDERS=GOOGLE | LINKEDIN)
    def test_avec_les_cles_un_bouton_par_fournisseur(self):
        for page in ("membres:connexion", "account_signup"):
            with self.subTest(page=page):
                reponse = self.client.get(reverse(page))
                self.assertContains(reponse, "Continuer avec Google")
                self.assertContains(reponse, "Continuer avec LinkedIn")
                self.assertContains(reponse, 'action="/compte/google/login/')
                self.assertContains(reponse, 'action="/compte/oidc/linkedin/login/')


@override_settings(SOCIALACCOUNT_PROVIDERS=GOOGLE)
class RetourDeGoogleTests(TestCase):
    """Ce qui se passe quand Google vient de certifier une adresse e-mail."""

    def retour_de_google(self, email, verifiee=True):
        """Rejoue la dernière étape d'allauth, comme au retour de chez Google."""
        request = RequestFactory().get("/compte/google/login/callback/")
        SessionMiddleware(lambda r: None).process_request(request)
        MessageMiddleware(lambda r: None).process_request(request)
        request.user = AnonymousUser()
        connexion = SocialLogin(
            user=get_user_model()(email=email),
            account=SocialAccount(provider="google", uid="123456"),
            provider=get_adapter().get_provider(request, "google"),
            email_addresses=[EmailAddress(email=email, verified=verifiee, primary=True)],
        )
        # allauth garde la requête en cours de côté : son middleware le fait sur le vrai site.
        with context.request_context(request):
            return request, complete_social_login(request, connexion)

    def test_un_compte_importe_entre_en_un_clic(self):
        membre = get_user_model().objects.create_user(
            email="ancien@exemple.test",
            statut_inscription=Membre.StatutInscription.VALIDEE,
            compte_active=False,  # importé de Datalumni, jamais venu
        )
        self.assertFalse(membre.compte_active)
        self.assertFalse(membre.has_usable_password())

        request, _ = self.retour_de_google("ancien@exemple.test")

        self.assertEqual(request.user, membre)
        membre.refresh_from_db()
        self.assertTrue(membre.compte_active)
        self.assertIsNotNone(membre.cgu_acceptees_le)
        # Google a certifié l'adresse : le site ne redemande pas de la vérifier par e-mail.
        self.assertTrue(EmailAddress.objects.get(user=membre).verified)
        self.assertTrue(SocialAccount.objects.filter(user=membre, provider="google").exists())

    def test_une_adresse_non_certifiee_n_ouvre_pas_le_compte(self):
        membre = get_user_model().objects.create_user(
            email="ancien@exemple.test",
            statut_inscription=Membre.StatutInscription.VALIDEE,
            compte_active=False,  # importé de Datalumni, jamais venu
        )
        request, _ = self.retour_de_google("ancien@exemple.test", verifiee=False)
        self.assertFalse(request.user.is_authenticated)
        membre.refresh_from_db()
        self.assertFalse(membre.compte_active)

    def test_une_inscription_refusee_reste_refusee(self):
        get_user_model().objects.create_user(
            email="refuse@exemple.test",
            statut_inscription=Membre.StatutInscription.REFUSEE,
        )
        request, reponse = self.retour_de_google("refuse@exemple.test")
        self.assertFalse(request.user.is_authenticated)
        self.assertEqual(reponse.status_code, 302)

    def test_une_adresse_inconnue_passe_par_le_formulaire_d_inscription(self):
        request, reponse = self.retour_de_google("nouveau@exemple.test")
        self.assertFalse(request.user.is_authenticated)
        self.assertEqual(reponse.url, reverse("socialaccount_signup"))
        self.assertFalse(get_user_model().objects.exists())
