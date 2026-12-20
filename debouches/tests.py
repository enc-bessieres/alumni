"""« Que deviennent nos anciens ? ». Membres, postes et entreprises inventés (règle 1)."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from membres.models import Experience
from referentiels.models import Diplome, Formation, Secteur

LISTE = reverse("debouches:liste")
SIO = reverse("debouches:detail", args=["bts-sio"])


class DebouchesTests(TestCase):
    def setUp(self):
        self.sio = Diplome.objects.get(nom="BTS SIO")
        self.secteur = Secteur.objects.create(nom="Informatique factice")

    def ancien(self, numero, organisation="Exemple SA", lieu="Paris", **champs):
        Membre = get_user_model()
        champs.setdefault("statut_inscription", Membre.StatutInscription.VALIDEE)
        membre = Membre.objects.create_user(
            f"ancien{numero}@exemple.test",
            "motdepasse-factice",
            prenom=f"Prenom{numero}",
            nom=f"Nomdefamille{numero}",
            secteur=self.secteur,
            **champs,
        )
        Formation.objects.create(membre=membre, diplome=self.sio, promo=2020)
        Experience.objects.create(
            membre=membre, intitule="Développeuse web", organisation=organisation, lieu=lieu
        )
        return membre

    def test_la_page_est_publique_et_ne_montre_aucun_nom(self):
        for numero in range(5):
            self.ancien(numero)
        self.assertContains(self.client.get(LISTE), "5 anciens en poste")
        page = self.client.get(SIO)
        for attendu in ("Informatique factice", "100 %", "Paris", "Développeuse web", "Exemple SA"):
            self.assertContains(page, attendu)
        self.assertNotContains(page, "Nomdefamille")
        self.assertNotContains(page, "Prenom")
        self.assertContains(page, reverse("account_signup"))

    def test_en_dessous_du_seuil_le_diplome_n_a_pas_de_page(self):
        for numero in range(4):
            self.ancien(numero)
        self.assertContains(self.client.get(LISTE), "Pas encore assez de parcours")
        self.assertEqual(self.client.get(SIO).status_code, 404)

    def test_un_membre_retire_de_l_annuaire_n_est_pas_compte(self):
        for numero in range(5):
            self.ancien(numero)
        self.ancien(5, organisation="Entreprise Cachée", visible_dans_annuaire=False)
        page = self.client.get(SIO)
        self.assertContains(page, "<strong>5</strong> anciens")
        self.assertNotContains(page, "Entreprise Cachée")

    def test_une_part_n_apparait_qu_a_partir_de_trois_personnes(self):
        for numero in range(5):
            self.ancien(numero, lieu="Paris" if numero < 3 else "Lyon")
        page = self.client.get(SIO)
        self.assertContains(page, "Paris")
        self.assertNotContains(page, "Lyon")

    def test_le_pied_de_page_y_mene(self):
        self.assertContains(self.client.get(LISTE), f'href="{LISTE}"')
