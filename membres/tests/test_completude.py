"""Le profil guidé : la jauge de l'accueil et de la page Profil. Membre inventé (règle 1)."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from membres.completude import completude
from membres.models import Experience


class CompletudeTests(TestCase):
    def setUp(self):
        Membre = get_user_model()
        self.alice = Membre.objects.create_user(
            "alice@exemple.test",
            "motdepasse-factice",
            prenom="Alice",
            nom="Test",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        self.client.force_login(self.alice)

    def test_la_jauge_avance_avec_le_profil(self):
        self.assertEqual(completude(self.alice)["pourcentage"], 0)
        self.alice.localisation = "Lyon"
        self.alice.save()
        Experience.objects.create(
            membre=self.alice, intitule="Stagiaire", organisation="Exemple SA", debut=2024
        )
        etat = completude(self.alice)
        self.assertEqual((etat["pourcentage"], etat["complet"]), (50, False))
        self.assertEqual(etat["suivante"]["lien"], reverse("membres:photo"))

    def test_l_accueil_et_le_profil_montrent_la_jauge_au_membre_seulement(self):
        # Sur l'accueil, un nouveau membre voit d'abord « Vos premiers pas » (accueil) : la
        # jauge y revient une fois cette carte fermée. Sur le profil, elle est toujours là.
        self.alice.premiers_pas_masques = True
        self.alice.save()
        for adresse in (reverse("accueil:index"), reverse("membres:profil")):
            reponse = self.client.get(adresse)
            self.assertContains(reponse, "Votre profil est complet à 0 %")
            self.assertContains(reponse, 'value="0" max="100"')
            self.assertNotContains(reponse, "{#")
        self.client.logout()
        self.assertNotContains(
            self.client.get(reverse("accueil:index")), "Votre profil est complet"
        )
