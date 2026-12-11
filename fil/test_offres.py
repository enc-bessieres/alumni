from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from offres.models import Offre
from referentiels.models import TypeDeContrat


class FilOffresTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Membre = get_user_model()
        cls.membre = Membre.objects.create_user(
            "lit-le-fil@exemple.test",
            "motdepasse-factice",
            prenom="Test",
            nom="Exemple",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        cls.contrat = TypeDeContrat.objects.create(nom="Contrat de test")

    def creer_offre(self, titre, **champs):
        return Offre.objects.create(
            titre=titre,
            organisation="Entreprise de test",
            type_de_contrat=self.contrat,
            lieu="Paris",
            description="<p>Description de test</p>",
            email_contact="contact@exemple.test",
            **champs,
        )

    def test_une_offre_publiee_apparait_dans_le_fil(self):
        offre = self.creer_offre("Offre publiée", statut=Offre.Statut.PUBLIEE)
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("fil:fil"))
        self.assertContains(reponse, "Offre publiée")
        self.assertContains(reponse, reverse("offres:detail", args=[offre.pk]))

    def test_une_offre_en_attente_n_apparait_pas(self):
        self.creer_offre("Offre en attente")
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("fil:fil"))
        self.assertNotContains(reponse, "Offre en attente")

    def test_une_offre_expiree_n_apparait_pas(self):
        hier = timezone.localdate() - timedelta(days=1)
        self.creer_offre("Offre expirée", statut=Offre.Statut.PUBLIEE, date_limite=hier)
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("fil:fil"))
        self.assertNotContains(reponse, "Offre expirée")
