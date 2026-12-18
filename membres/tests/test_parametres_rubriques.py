"""La page des paramètres en rubriques (#144). Membres inventés (règle 1)."""

from django.test import TestCase
from django.urls import reverse

from membres.models import Membre

PARAMETRES = reverse("membres:parametres")


def rubrique(nom):
    return reverse("membres:parametres_rubrique", args=[nom])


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
        self.assertContains(
            self.client.get(rubrique("securite")), reverse("account_change_password")
        )
        self.assertContains(
            self.client.get(rubrique("mentorat")), reverse("mentorat:mes_preferences")
        )
        # L'adresse de connexion s'affiche, sans lien pour la changer (#208).
        self.assertNotContains(self.client.get(rubrique("securite")), reverse("account_email"))

    def test_une_page_par_rubrique_et_le_menu_signale_la_rubrique_ouverte(self):
        for nom, titre in [
            ("compte", "Mon compte"),
            ("visibilite", "Visibilité"),
            ("securite", "Sécurité"),
            ("mentorat", "Mentorat"),
            ("donnees", "Mes données"),
        ]:
            with self.subTest(rubrique=nom):
                reponse = self.client.get(rubrique(nom))

                self.assertEqual(reponse.status_code, 200)
                self.assertContains(reponse, f'id="titre-{nom}"')
                self.assertContains(reponse, f"<title>{titre} · Paramètres")
                self.assertContains(reponse, 'aria-current="page"', count=1)
        # Chaque page ne montre que sa rubrique.
        self.assertNotContains(self.client.get(PARAMETRES), 'id="titre-securite"')

    def test_une_rubrique_inconnue_donne_404(self):
        self.assertEqual(self.client.get(rubrique("inconnue")).status_code, 404)

    def test_seule_la_visibilite_accepte_un_envoi(self):
        self.assertEqual(self.client.post(rubrique("securite")).status_code, 405)

    def test_en_attente_la_page_ne_mene_ni_a_la_fiche_ni_au_mentorat(self):
        # Paramètres est ouvert aux membres en attente (décision 0005), pas leur fiche ni le
        # mentorat : la page ne doit pas y mener.
        self.membre.statut_inscription = Membre.StatutInscription.EN_ATTENTE
        self.membre.save()

        reponse = self.client.get(PARAMETRES)

        self.assertContains(reponse, "attend la validation")
        self.assertNotContains(reponse, reverse("membres:fiche", args=[self.membre.pk]))
        self.assertNotContains(
            self.client.get(rubrique("mentorat")), reverse("mentorat:mes_preferences")
        )
