from django.test import TestCase
from django.urls import reverse

from membres.models import Experience
from referentiels.models import Diplome, Formation

from .models import Message
from .tests import creer_membre


class MessagesToutPretsTests(TestCase):
    def setUp(self):
        self.ines, self.bruno = creer_membre("Ines"), creer_membre("Bruno")
        Formation.objects.create(
            membre=self.ines, diplome=Diplome.objects.get(nom="BTS SIO"), promo=2027
        )
        Experience.objects.create(
            membre=self.bruno, intitule="Comptable", organisation="Exemple SA", debut=2020
        )
        self.ecrire = reverse("messagerie:ecrire", args=[self.bruno.pk])
        self.client.force_login(self.ines)

    def test_la_page_propose_les_modeles_sans_rien_remplir(self):
        reponse = self.client.get(self.ecrire)
        self.assertContains(reponse, "?modele=stage")
        self.assertContains(reponse, "Découvrir son métier")
        self.assertIsNone(reponse.context["formulaire"].initial.get("texte"))

    def test_un_modele_remplit_la_zone_avec_ce_que_le_site_sait(self):
        texte = (
            self.client.get(self.ecrire, {"modele": "metier"})
            .context["formulaire"]
            .initial["texte"]
        )
        self.assertIn("Bonjour Bruno,", texte)
        self.assertIn("Je suis Ines Test, BTS SIO (promo 2027).", texte)
        self.assertIn("Votre métier (Comptable)", texte)
        # Ce que le site ne sait pas reste à compléter, bien visible.
        stage = self.client.get(self.ecrire, {"modele": "stage"})
        self.assertContains(stage, "[à compléter : durée]")
        self.assertContains(stage, "Complétez les passages entre crochets")

    def test_rien_n_est_envoye_tant_que_le_membre_n_envoie_pas(self):
        self.client.get(self.ecrire, {"modele": "stage"})
        self.assertFalse(Message.objects.exists())
        # Un modèle inconnu est ignoré.
        inconnu = self.client.get(self.ecrire, {"modele": "nimporte"})
        self.assertIsNone(inconnu.context["choisi"])
