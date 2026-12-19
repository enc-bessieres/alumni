"""L'accueil personnalisé d'un membre validé. Membres, offres et événements inventés (règle 1)."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from entraide.models import Demande
from referentiels.models import Diplome, Formation

from .pour_vous import camarades_de, pour_vous

ACCUEIL = reverse("accueil:index")


def membre(prenom, **champs):
    Membre = get_user_model()
    champs.setdefault("statut_inscription", Membre.StatutInscription.VALIDEE)
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test", "motdepasse-factice", prenom=prenom, nom="Test", **champs
    )


class PourVousTests(TestCase):
    def setUp(self):
        self.sio = Diplome.objects.get(nom="BTS SIO")
        self.alice, self.bruno, self.chloe = membre("Alice"), membre("Bruno"), membre("Chloe")
        for ancien, promo in ((self.alice, 2024), (self.bruno, 2024), (self.chloe, 2019)):
            Formation.objects.create(membre=ancien, diplome=self.sio, promo=promo)

    def test_un_visiteur_et_un_inscrit_en_attente_gardent_l_accueil_public(self):
        self.assertNotContains(self.client.get(ACCUEIL), "voici pour vous")
        Membre = get_user_model()
        self.client.force_login(
            membre("Dan", statut_inscription=Membre.StatutInscription.EN_ATTENTE)
        )
        self.assertNotContains(self.client.get(ACCUEIL), "voici pour vous")

    def test_un_membre_voit_son_accueil(self):
        Demande.objects.create(auteur=self.chloe, sorte_id="cv", texte="Mon CV")
        self.client.force_login(self.alice)
        reponse = self.client.get(ACCUEIL)
        self.assertContains(reponse, "Bonjour Alice, voici pour vous")
        self.assertContains(reponse, "<strong>2024</strong> Ma promo")
        self.assertContains(reponse, "Dans votre promo")
        self.assertContains(reponse, "Bruno Test")
        self.assertContains(reponse, "<strong>1</strong> coup de main à donner")
        self.assertContains(reponse, "Indiquer mon secteur")
        self.assertNotContains(reponse, "{#")

    def test_les_camarades_sont_ceux_de_la_meme_promo_et_de_l_annuaire(self):
        self.assertEqual(camarades_de(self.alice), [self.bruno])
        self.bruno.visible_dans_annuaire = False
        self.bruno.save()
        self.assertEqual(camarades_de(self.alice), [])
        # Sans camarade, la troisième carte propose les coups de main à donner.
        Demande.objects.create(auteur=self.chloe, sorte_id="entretien", texte="Entretien jeudi")
        etat = pour_vous(self.alice)
        self.assertEqual([d.auteur for d in etat["demandes"]], [self.chloe])
        self.client.force_login(self.alice)
        self.assertContains(self.client.get(ACCUEIL), "Un coup de main à donner ?")
