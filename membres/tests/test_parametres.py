from django.conf import settings
from django.contrib.auth.models import Group
from django.shortcuts import resolve_url
from django.test import TestCase
from django.urls import reverse

from membres.models import Membre

# Le formulaire est sur la page « Visibilité » (une page par rubrique).
PARAMETRES = reverse("membres:parametres_rubrique", args=["visibilite"])
# La première page des paramètres, celle du menu du compte.
ACCUEIL_PARAMETRES = reverse("membres:parametres")
ANNUAIRE = reverse("membres:annuaire")


def creer(prenom="Léa", nom="Martin", **champs):
    champs.setdefault("statut_inscription", Membre.StatutInscription.VALIDEE)
    return Membre.objects.create_user(
        f"{prenom}.{nom}@exemple.test".lower(),
        "motdepasse-de-test",
        prenom=prenom,
        nom=nom,
        **champs,
    )


class AccesParametresTests(TestCase):
    def test_un_visiteur_est_renvoye_vers_la_connexion(self):
        reponse = self.client.get(PARAMETRES)

        connexion = resolve_url(settings.LOGIN_URL)
        self.assertRedirects(
            reponse, f"{connexion}?next={PARAMETRES}", fetch_redirect_response=False
        )

    def test_un_membre_non_valide_recoit_une_403(self):
        self.client.force_login(creer(statut_inscription=Membre.StatutInscription.REFUSEE))

        self.assertEqual(self.client.get(PARAMETRES).status_code, 403)

    def test_la_zone_membre_mene_aux_parametres(self):
        self.client.force_login(creer())

        reponse = self.client.get(ANNUAIRE)

        self.assertContains(reponse, f'<a href="{ACCUEIL_PARAMETRES}">Paramètres</a>')


class ParametresTests(TestCase):
    def setUp(self):
        self.membre = creer()
        self.client.force_login(self.membre)

    def test_visible_dans_l_annuaire_par_defaut_mais_e_mail_cache(self):
        # Décision 0004 : présent dans l'annuaire par défaut ; l'e-mail reste privé par défaut.
        reponse = self.client.get(PARAMETRES)

        formulaire = reponse.context["formulaire"]
        self.assertTrue(formulaire["visible_dans_annuaire"].value())  # case cochée
        self.assertFalse(formulaire["email_visible"].value())  # case décochée

    def test_cocher_la_case_rend_visible_dans_l_annuaire(self):
        reponse = self.client.post(PARAMETRES, {"visible_dans_annuaire": "on"}, follow=True)

        self.assertRedirects(reponse, PARAMETRES)
        self.assertContains(reponse, "Vos paramètres sont enregistrés.")
        self.membre.refresh_from_db()
        self.assertTrue(self.membre.visible_dans_annuaire)
        annuaire = self.client.get(ANNUAIRE)
        self.assertIn(self.membre, annuaire.context["page"].object_list)

    def test_decocher_la_case_masque_le_membre(self):
        # Une case décochée n'est pas envoyée par le navigateur : le POST est vide.
        self.membre.visible_dans_annuaire = True
        self.membre.save()

        self.client.post(PARAMETRES, {})

        self.membre.refresh_from_db()
        self.assertFalse(self.membre.visible_dans_annuaire)
        annuaire = self.client.get(ANNUAIRE)
        self.assertNotIn(self.membre, annuaire.context["page"].object_list)

    def test_on_ne_peut_pas_se_donner_d_autres_droits(self):
        # Un champ ajouté à la main dans la requête est ignoré par le formulaire.
        administrateur = Group.objects.get(name="Administrateur")
        self.client.post(
            PARAMETRES,
            {
                "visible_dans_annuaire": "on",
                "is_staff": "on",
                "is_superuser": "on",
                "groups": [administrateur.pk],
                "email": "pirate@exemple.test",
                "statut_inscription": Membre.StatutInscription.EN_ATTENTE,
            },
        )

        self.membre.refresh_from_db()
        self.assertFalse(self.membre.is_staff)
        self.assertFalse(self.membre.is_superuser)
        self.assertFalse(self.membre.groups.exists())
        self.assertEqual(self.membre.email, "léa.martin@exemple.test")
        self.assertEqual(self.membre.statut_inscription, Membre.StatutInscription.VALIDEE)

    def test_on_ne_modifie_que_son_propre_compte(self):
        autre = creer("Hugo", "Lefevre")

        self.client.post(PARAMETRES, {})  # se retirer de l'annuaire

        autre.refresh_from_db()
        self.assertTrue(autre.visible_dans_annuaire)


class MembreEnAttenteTests(TestCase):
    """Décision 0005, précisée le 1er décembre : Paramètres s'ouvre dès l'inscription."""

    def setUp(self):
        self.lea = creer(statut_inscription=Membre.StatutInscription.EN_ATTENTE)
        self.client.force_login(self.lea)

    def test_un_membre_en_attente_ouvre_ses_parametres(self):
        self.assertContains(self.client.get(PARAMETRES), "Apparaître dans l&#x27;annuaire")

    def test_un_membre_en_attente_enregistre_ses_choix(self):
        reponse = self.client.post(
            PARAMETRES,
            {
                "visible_dans_annuaire": "on",
                "email_visible": "on",
                "linkedin": "https://www.linkedin.com/in/lea-martin/",
            },
        )

        self.assertRedirects(reponse, PARAMETRES)
        self.lea.refresh_from_db()
        self.assertTrue(self.lea.email_visible)
        self.assertEqual(self.lea.linkedin, "https://www.linkedin.com/in/lea-martin/")

    def test_l_annuaire_et_les_fiches_restent_fermes(self):
        autre = creer(prenom="Inès", nom="Dupont")
        for url in (ANNUAIRE, reverse("membres:fiche", args=[autre.pk])):
            reponse = self.client.get(url)
            self.assertEqual(reponse.status_code, 403)
            self.assertContains(reponse, "en attente de validation", status_code=403)

    def test_la_page_d_attente_mene_aux_parametres(self):
        reponse = self.client.get(ANNUAIRE)
        self.assertContains(reponse, f'href="{ACCUEIL_PARAMETRES}"', status_code=403)

    def test_il_n_apparait_pas_dans_l_annuaire_pour_autant(self):
        self.client.post(PARAMETRES, {"visible_dans_annuaire": "on"})
        self.client.force_login(creer(prenom="Inès", nom="Dupont"))
        self.assertNotContains(self.client.get(ANNUAIRE, {"q": "Martin"}), "Léa")

    def test_un_compte_desactive_n_ouvre_pas_ses_parametres(self):
        self.lea.is_active = False
        self.lea.save()
        # Un compte désactivé est déconnecté par Django : il repasse par la connexion.
        self.assertEqual(self.client.get(PARAMETRES).status_code, 302)
