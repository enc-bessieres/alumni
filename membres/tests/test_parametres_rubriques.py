"""La page des paramètres en rubriques (#144). Membres inventés (règle 1)."""

from django.test import TestCase
from django.urls import reverse

from membres.models import Membre

PARAMETRES = reverse("membres:parametres")


class RubriquesDesParametresTests(TestCase):
    def setUp(self):
        self.membre = Membre.objects.create_user(
            "lea.martin@exemple.test",
            "motdepasse-de-test",
            prenom="Léa",
            nom="Martin",
            categorie=Membre.Categorie.ALUMNI,
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        self.client.force_login(self.membre)

    def test_la_page_montre_le_compte_et_mene_aux_reglages(self):
        reponse = self.client.get(PARAMETRES)

        self.assertContains(reponse, "lea.martin@exemple.test")
        self.assertContains(reponse, "Inscription validée")
        for adresse in ("account_change_password", "mentorat:mes_preferences"):
            with self.subTest(adresse=adresse):
                self.assertContains(reponse, reverse(adresse))
        # L'adresse de connexion s'affiche, sans lien pour la changer (#208).
        self.assertNotContains(reponse, reverse("account_email"))

    def test_en_attente_la_page_ne_mene_ni_a_la_fiche_ni_au_mentorat(self):
        # Paramètres est ouvert aux membres en attente (décision 0005), pas leur fiche ni le
        # mentorat : la page ne doit pas y mener.
        self.membre.statut_inscription = Membre.StatutInscription.EN_ATTENTE
        self.membre.save()

        reponse = self.client.get(PARAMETRES)

        self.assertContains(reponse, "attend la validation")
        self.assertNotContains(reponse, reverse("membres:fiche", args=[self.membre.pk]))
        self.assertNotContains(reponse, reverse("mentorat:mes_preferences"))

    def test_mes_donnees_donne_l_adresse_de_contact_de_l_enc(self):
        reponse = self.client.get(PARAMETRES)
        # Des guillemets droits : avec des guillemets typographiques (“ ”), le navigateur
        # prend le lien pour une adresse du site et ouvre une page d'erreur.
        self.assertContains(
            reponse,
            '<a href="mailto:bessieres.alumni@enc-bessieres.org">'
            "bessieres.alumni@enc-bessieres.org</a>",
            html=True,
        )
        self.assertNotContains(reponse, "adresse de contact de l'ENC pour ces demandes")
