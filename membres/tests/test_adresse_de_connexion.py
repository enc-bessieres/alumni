"""
La page d'allauth « /compte/email/ » est fermée (#208) : un membre ne change pas seul son
adresse de connexion, la demande passe par l'équipe (#153). Membres inventés (règle 1).
"""

from allauth.account.models import EmailAddress
from django.test import TestCase
from django.urls import reverse

from membres.models import Membre

PARAMETRES = reverse("membres:parametres")
PAGE_FERMEE = reverse("account_email")


class AdresseDeConnexionTests(TestCase):
    def setUp(self):
        self.membre = Membre.objects.create_user(
            "lea.martin@exemple.test",
            "motdepasse-de-test",
            prenom="Léa",
            nom="Martin",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        self.client.force_login(self.membre)

    def test_la_page_renvoie_vers_parametres(self):
        reponse = self.client.get(PAGE_FERMEE)

        self.assertRedirects(reponse, PARAMETRES, fetch_redirect_response=False)

    def test_on_ne_peut_pas_ajouter_une_adresse(self):
        reponse = self.client.post(
            PAGE_FERMEE, {"email": "autre.adresse@exemple.test", "action_add": ""}
        )

        self.assertRedirects(reponse, PARAMETRES, fetch_redirect_response=False)
        self.assertFalse(EmailAddress.objects.filter(email="autre.adresse@exemple.test").exists())
        self.membre.refresh_from_db()
        self.assertEqual(self.membre.email, "lea.martin@exemple.test")
