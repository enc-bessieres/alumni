"""
« Je n'ai plus accès à cette adresse » (#153, première partie).
Adresses et noms inventés (règle 1).
"""

from django.core.cache import cache
from django.test import TestCase

from membres.models import DemandeAdresse, Membre

from .test_droits import creer

FORMULAIRE = "/adresse-perdue/"
TRANSMISE = "/adresse-perdue/transmise/"
LISTE = "/admin/membres/demandeadresse/"


def demande(**champs):
    donnees = {
        "prenom": "Léa",
        "nom": "Martin",
        "promo": "2019",
        "diplome": "BTS SIO",
        "ancienne_adresse": "lea.martin@enc-exemple.test",
        "nouvelle_adresse": "lea.martin@exemple.test",
    }
    donnees.update(champs)
    return donnees


class FormulaireTests(TestCase):
    def setUp(self):
        cache.clear()  # la limite d'allauth compte dans le cache

    def test_la_page_de_connexion_y_mene(self):
        self.assertContains(self.client.get("/connexion/"), f'href="{FORMULAIRE}"')

    def test_le_formulaire_s_ouvre_sans_connexion(self):
        reponse = self.client.get(FORMULAIRE)
        self.assertContains(reponse, 'name="ancienne_adresse"')
        self.assertContains(reponse, 'name="nouvelle_adresse"')

    def test_la_demande_est_enregistree_et_reliee_au_compte(self):
        lea = creer("lea.martin@enc-exemple.test")
        reponse = self.client.post(
            FORMULAIRE, demande(ancienne_adresse="Lea.Martin@enc-exemple.test")
        )

        self.assertRedirects(reponse, TRANSMISE)
        enregistree = DemandeAdresse.objects.get()
        self.assertEqual(enregistree.membre, lea)
        self.assertEqual(enregistree.statut, DemandeAdresse.Statut.A_TRAITER)
        self.assertEqual(enregistree.promo, 2019)

    def test_l_adresse_du_compte_ne_change_pas(self):
        lea = creer("lea.martin@enc-exemple.test")
        self.client.post(FORMULAIRE, demande())
        lea.refresh_from_db()
        self.assertEqual(lea.email, "lea.martin@enc-exemple.test")

    def test_une_adresse_inconnue_recoit_la_meme_reponse(self):
        reponse = self.client.post(FORMULAIRE, demande(ancienne_adresse="personne@exemple.test"))
        self.assertRedirects(reponse, TRANSMISE)
        # Enregistrée quand même : l'équipe peut retrouver le compte par le nom ou la promo.
        self.assertIsNone(DemandeAdresse.objects.get().membre)

    def test_la_page_transmise_ne_dit_rien_du_compte(self):
        reponse = self.client.get(TRANSMISE)
        self.assertContains(reponse, "Votre demande a été transmise à l'équipe")

    def test_un_robot_qui_remplit_le_champ_piege_n_enregistre_rien(self):
        reponse = self.client.post(FORMULAIRE, demande(site_web="https://spam.exemple.test"))
        self.assertRedirects(reponse, TRANSMISE)  # même réponse : on ne renseigne pas le robot
        self.assertFalse(DemandeAdresse.objects.exists())

    def test_les_deux_adresses_doivent_etre_differentes(self):
        reponse = self.client.post(
            FORMULAIRE, demande(nouvelle_adresse="LEA.MARTIN@enc-exemple.test")
        )
        self.assertContains(reponse, "La nouvelle adresse doit être différente.")
        self.assertFalse(DemandeAdresse.objects.exists())

    def test_les_champs_obligatoires(self):
        reponse = self.client.post(FORMULAIRE, {})
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(DemandeAdresse.objects.exists())

    def test_les_demandes_sont_limitees_par_adresse_ip(self):
        # « signup » d'allauth : 5 par minute pour une IP.
        for i in range(5):
            self.client.post(FORMULAIRE, demande(nom=f"Martin{i}"))
        reponse = self.client.post(FORMULAIRE, demande(nom="Encore"))
        self.assertContains(reponse, "Trop de demandes.")
        self.assertEqual(DemandeAdresse.objects.count(), 5)


class BackOfficeTests(TestCase):
    def setUp(self):
        DemandeAdresse.objects.create(
            prenom="Léa",
            nom="Martin",
            ancienne_adresse="lea.martin@enc-exemple.test",
            nouvelle_adresse="lea.martin@exemple.test",
        )

    def test_un_administrateur_voit_les_demandes(self):
        self.client.force_login(creer("admin@exemple.test", groupe="Administrateur"))
        self.assertContains(self.client.get(LISTE), "lea.martin@enc-exemple.test")

    def test_un_validateur_ne_les_voit_pas(self):
        self.client.force_login(creer("valid@exemple.test", groupe="Validateur"))
        self.assertEqual(self.client.get(LISTE).status_code, 403)

    def test_un_membre_ne_les_voit_pas(self):
        self.client.force_login(creer("ines@exemple.test"))
        reponse = self.client.get(LISTE)
        self.assertNotEqual(reponse.status_code, 200)
        self.assertNotContains(
            reponse, "lea.martin@enc-exemple.test", status_code=reponse.status_code
        )

    def test_on_ne_cree_pas_de_demande_depuis_le_back_office(self):
        self.client.force_login(creer("admin@exemple.test", groupe="Administrateur"))
        self.assertEqual(self.client.get(LISTE + "add/").status_code, 403)

    def test_l_administrateur_change_le_statut_mais_pas_les_adresses(self):
        self.client.force_login(creer("admin@exemple.test", groupe="Administrateur"))
        demande_ = DemandeAdresse.objects.get()
        reponse = self.client.post(
            f"{LISTE}{demande_.pk}/change/",
            {"statut": "traitee", "nouvelle_adresse": "pirate@exemple.test"},
        )
        self.assertEqual(reponse.status_code, 302)
        demande_.refresh_from_db()
        self.assertEqual(demande_.statut, DemandeAdresse.Statut.TRAITEE)
        self.assertEqual(demande_.nouvelle_adresse, "lea.martin@exemple.test")

    def test_la_plus_ancienne_d_abord(self):
        DemandeAdresse.objects.create(
            prenom="Inès",
            nom="Dupont",
            ancienne_adresse="ines@enc-exemple.test",
            nouvelle_adresse="ines@exemple.test",
        )
        self.assertEqual([d.prenom for d in DemandeAdresse.objects.all()], ["Léa", "Inès"])
        self.assertEqual(Membre.objects.count(), 0)
