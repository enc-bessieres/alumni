from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from referentiels.models import TypeDeContrat

from .models import Offre


class OffreModeleTests(TestCase):
    def test_une_offre_sans_statut_est_en_attente(self):
        contrat = TypeDeContrat.objects.create(nom="Contrat de test")
        offre = Offre.objects.create(
            titre="Développeuse web",
            organisation="Entreprise de test",
            type_de_contrat=contrat,
            lieu="Paris",
            description="<p>Description de test</p>",
            email_contact="contact@example.org",
        )
        self.assertEqual(offre.statut, Offre.Statut.EN_ATTENTE)


class OffreAdminTests(TestCase):
    def creer_membre(self, email):
        Membre = get_user_model()
        return Membre.objects.create_user(
            email=email,
            password="mot-de-passe-de-test",
            prenom="Test",
            nom="Membre",
            categorie=Membre.Categorie.ADMINISTRATIF,
            statut_inscription=Membre.StatutInscription.VALIDEE,
            is_staff=True,
        )

    def test_un_administrateur_peut_ajouter_une_offre(self):
        membre = self.creer_membre("admin@example.org")
        membre.groups.add(Group.objects.get(name="Administrateur"))
        self.client.force_login(membre)
        reponse = self.client.get(reverse("admin:offres_offre_add"))
        self.assertEqual(reponse.status_code, 200)

    def test_un_membre_sans_groupe_ne_peut_pas_ajouter_une_offre(self):
        membre = self.creer_membre("simple@example.org")
        self.client.force_login(membre)
        reponse = self.client.get(reverse("admin:offres_offre_add"))
        self.assertEqual(reponse.status_code, 403)


class OffreVuesTests(TestCase):
    def setUp(self):
        Membre = get_user_model()
        self.membre = Membre.objects.create_user(
            email="membre@example.org",
            password="mot-de-passe-de-test",
            prenom="Test",
            nom="Membre",
            categorie=Membre.Categorie.ALUMNI,
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        contrat = TypeDeContrat.objects.create(nom="Contrat de test")
        champs = dict(
            organisation="Entreprise de test",
            type_de_contrat=contrat,
            lieu="Paris",
            description="<p>Description</p>",
            email_contact="contact@example.org",
        )
        self.publiee = Offre.objects.create(
            titre="Offre publiée", statut=Offre.Statut.PUBLIEE, **champs
        )
        self.en_attente = Offre.objects.create(titre="Offre en attente", **champs)

    def test_un_visiteur_est_renvoye_vers_la_connexion(self):
        reponse = self.client.get(reverse("offres:liste"))
        self.assertEqual(reponse.status_code, 302)

    def test_la_liste_montre_seulement_les_offres_publiees(self):
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("offres:liste"))
        self.assertContains(reponse, "Offre publiée")
        self.assertNotContains(reponse, "Offre en attente")

    def test_la_page_d_une_offre_publiee_s_affiche(self):
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("offres:detail", args=[self.publiee.pk]))
        self.assertEqual(reponse.status_code, 200)

    def test_une_offre_en_attente_renvoie_404(self):
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("offres:detail", args=[self.en_attente.pk]))
        self.assertEqual(reponse.status_code, 404)

    def test_une_offre_dont_la_date_limite_est_passee_disparait(self):
        Offre.objects.filter(pk=self.publiee.pk).update(
            date_limite=timezone.localdate() - timedelta(days=1)
        )
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("offres:liste"))
        self.assertNotContains(reponse, "Offre publiée")
        reponse = self.client.get(reverse("offres:detail", args=[self.publiee.pk]))
        self.assertEqual(reponse.status_code, 404)
