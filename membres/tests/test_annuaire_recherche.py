"""
L'annuaire : recherche par poste et entreprise, filtres secteur, lieu et « en recherche », tri,
raccourcis « Je cherche ». Membres inventés (règle 1).
"""

from django.test import TestCase
from django.utils import timezone

from membres.models import Experience
from referentiels.models import Diplome, Secteur

from .test_annuaire import ANNUAIRE, creer


class RechercheTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.finance = Secteur.objects.create(nom="Finance")
        # Les diplômes et les sites sont créés par les migrations des référentiels.
        cls.cg = Diplome.objects.get(nom="BTS CG")
        cls.lea = creer(
            "Léa",
            "Martin",
            formations=[("BTS CG", "ENC Bessières", 2020)],
            localisation="Lyon",
            secteur=cls.finance,
        )
        cls.omar = creer("Omar", "Diallo", formations=[("BTS CG", "ENC Bessières", 2024)])
        cls.zoe = creer("Zoé", "Petit", recherche_opportunite=True)
        Experience.objects.create(
            membre=cls.omar, intitule="Auditeur", organisation="Cabinet Dupont", lieu="Lille"
        )
        Experience.objects.create(
            membre=cls.omar, intitule="Stagiaire audit", organisation="Banque Test", fin=2023
        )

    def setUp(self):
        self.client.force_login(self.lea)

    def noms(self, **parametres):
        page = self.client.get(ANNUAIRE, parametres).context["page"]
        return [membre.prenom for membre in page.object_list]

    def test_la_recherche_trouve_un_poste_ou_une_entreprise_une_seule_fois(self):
        self.assertEqual(self.noms(q="audit"), ["Omar"])
        self.assertEqual(self.noms(q="dupont"), ["Omar"])
        self.assertEqual(self.noms(q="lea"), ["Léa"])

    def test_les_filtres_secteur_lieu_et_en_recherche(self):
        self.assertEqual(self.noms(secteur=self.finance.pk), ["Léa"])
        self.assertEqual(self.noms(lieu="lyon"), ["Léa"])
        # La ville du poste actuel compte aussi.
        self.assertEqual(self.noms(lieu="Lille"), ["Omar"])
        self.assertEqual(self.noms(recherche="on"), ["Zoé"])

    def test_le_tri_par_promo_puis_par_inscription(self):
        self.assertEqual(self.noms(), ["Omar", "Léa", "Zoé"])  # par nom : Diallo, Martin, Petit
        creer("Aline", "Zidane", formations=[("BTS CG", "ENC Bessières", 2026)])
        self.assertEqual(self.noms(tri="promo"), ["Aline", "Omar", "Léa", "Zoé"])
        type(self.lea).objects.filter(pk=self.lea.pk).update(cree_le=timezone.now())
        self.assertEqual(self.noms(tri="recents")[0], "Léa")
        self.assertEqual(self.noms(tri="inconnu"), ["Omar", "Léa", "Zoé", "Aline"])

    def test_la_fiche_montre_le_poste_actuel_la_ville_et_la_recherche(self):
        reponse = self.client.get(ANNUAIRE)
        self.assertContains(reponse, "<strong>Auditeur</strong>, Cabinet Dupont")
        self.assertNotContains(reponse, "Stagiaire audit")
        self.assertContains(reponse, '<p class="fiche-lieu">Lyon</p>')
        self.assertContains(reponse, "etiquette--article")

    def test_je_cherche_propose_ma_promo_ma_ville_et_mon_secteur(self):
        reponse = self.client.get(ANNUAIRE)
        self.assertContains(reponse, "Ma promo (BTS CG 2020)")
        self.assertContains(reponse, f"?diplome={self.cg.pk}&amp;promo=2020")
        self.assertContains(reponse, "Près de moi (Lyon)")
        self.assertContains(reponse, "Mon secteur (Finance)")
        self.assertNotContains(reponse, "{#")
        # Un profil vide n'a que les raccourcis qui ne dépendent pas de lui.
        self.client.force_login(self.zoe)
        self.assertNotContains(self.client.get(ANNUAIRE), "Ma promo (")
