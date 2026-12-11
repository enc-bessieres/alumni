from django.test import TestCase
from django.urls import reverse

from membres.models import Membre
from mentorat.models import ProfilMentorat

from .tests import creer_membre

VALIDEE = Membre.StatutInscription.VALIDEE


def creer_mentor(email, role=ProfilMentorat.Role.MENTOR, **champs):
    membre = creer_membre(email, statut_inscription=VALIDEE, **champs)
    ProfilMentorat.objects.create(membre=membre, role=role)
    return membre


class EncartMentoratTests(TestCase):
    def setUp(self):
        self.lecteur = creer_membre("lecteur@exemple.test", statut_inscription=VALIDEE)

    def test_un_visiteur_ne_voit_pas_l_encart(self):
        reponse = self.client.get(reverse("accueil:index"))

        self.assertNotContains(reponse, "Devenir mentor")

    def test_un_membre_valide_voit_l_encart_avec_ses_liens(self):
        creer_mentor("mentor@exemple.test", visible_dans_annuaire=True)
        self.client.force_login(self.lecteur)

        reponse = self.client.get(reverse("accueil:index"))

        # Le menu a déjà un lien vers le mentorat : on cherche le lien de l'encart lui-même.
        self.assertContains(reponse, f'<a href="{reverse("mentorat:liste")}">1 mentor</a>')
        self.assertContains(reponse, reverse("mentorat:mes_preferences"))

    def test_seuls_les_mentors_de_l_annuaire_sont_comptes(self):
        creer_mentor("mentor@exemple.test", visible_dans_annuaire=True)
        creer_mentor(
            "les-deux@exemple.test", role=ProfilMentorat.Role.LES_DEUX, visible_dans_annuaire=True
        )
        creer_mentor("cache@exemple.test", visible_dans_annuaire=False)
        creer_mentor(
            "mentore@exemple.test", role=ProfilMentorat.Role.MENTORE, visible_dans_annuaire=True
        )
        self.client.force_login(self.lecteur)

        reponse = self.client.get(reverse("accueil:index"))

        self.assertEqual(reponse.context["nb_mentors"], 2)

    def test_sans_mentor_l_encart_invite_a_le_devenir(self):
        self.client.force_login(self.lecteur)

        reponse = self.client.get(reverse("accueil:index"))

        self.assertContains(reponse, "Aucun mentor pour l'instant")
