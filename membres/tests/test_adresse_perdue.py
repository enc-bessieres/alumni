"""
« Je n'ai plus accès à cette adresse » (#153, première partie).
Adresses et noms inventés (règle 1).
"""

import re

from allauth.account.models import EmailAddress
from django.contrib.admin.sites import site
from django.core import mail
from django.core.cache import cache
from django.test import RequestFactory, TestCase
from django.urls import reverse

from membres.models import DemandeAdresse, Membre

from .test_droits import creer
from .test_premiere_connexion import NOUVEAU, OutilsLien

FORMULAIRE = reverse("membres:adresse_perdue")
TRANSMISE = reverse("membres:demande_transmise")
LISTE = reverse("admin:membres_demandeadresse_changelist")
AJOUT = reverse("admin:membres_demandeadresse_add")
CONNEXION = reverse("membres:connexion")


def fiche_demande(demande):
    return reverse("admin:membres_demandeadresse_change", args=[demande.pk])


def changer_l_adresse(demande):
    return reverse("admin:membres_demandeadresse_changer_adresse", args=[demande.pk])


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
        self.assertContains(self.client.get(CONNEXION), f'href="{FORMULAIRE}"')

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
        self.assertEqual(self.client.get(AJOUT).status_code, 403)

    def test_l_administrateur_change_le_statut_mais_pas_les_adresses(self):
        self.client.force_login(creer("admin@exemple.test", groupe="Administrateur"))
        demande_ = DemandeAdresse.objects.get()
        reponse = self.client.post(
            fiche_demande(demande_),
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


class ChangerAdresseTests(TestCase):
    """#153, partie 2 : l'administrateur change l'adresse d'un clic, après vérification."""

    def setUp(self):
        cache.clear()
        self.admin = creer("admin@exemple.test", groupe="Administrateur")
        self.client.force_login(self.admin)

    def demande_pour(self, membre, **champs):
        champs.setdefault("nouvelle_adresse", "lea.nouvelle@exemple.test")
        return DemandeAdresse.objects.create(
            prenom="Léa",
            nom="Martin",
            ancienne_adresse=membre.email if membre else "personne@exemple.test",
            membre=membre,
            **champs,
        )

    def lea_importee(self):
        """Un compte importé de Datalumni, sans mot de passe, avec son adresse de l'école."""
        lea = creer("lea.martin@enc-exemple.test", compte_active=True)
        lea.set_unusable_password()
        lea.save()
        EmailAddress.objects.create(user=lea, email=lea.email, primary=True, verified=False)
        return lea

    def changer(self, demande):
        return self.client.post(changer_l_adresse(demande), follow=True)

    def test_le_bouton_s_affiche_pour_une_demande_reliee_a_un_compte(self):
        demande = self.demande_pour(self.lea_importee())
        page = self.client.get(fiche_demande(demande))
        self.assertContains(page, "Changer l'adresse et envoyer le lien")

    def test_pas_de_bouton_sans_compte_ni_pour_une_demande_traitee(self):
        sans_compte = self.demande_pour(None)
        traitee = self.demande_pour(self.lea_importee(), statut=DemandeAdresse.Statut.TRAITEE)
        for demande in (sans_compte, traitee):
            page = self.client.get(fiche_demande(demande))
            self.assertNotContains(page, "Changer l'adresse et envoyer le lien")

    def test_l_adresse_change_et_le_lien_part_a_la_nouvelle(self):
        lea = self.lea_importee()
        demande = self.demande_pour(lea)

        reponse = self.changer(demande)

        self.assertContains(reponse, "L&#x27;adresse du compte est maintenant lea.nouvelle@")
        lea.refresh_from_db()
        demande.refresh_from_db()
        self.assertEqual(lea.email, "lea.nouvelle@exemple.test")
        self.assertEqual(demande.statut, DemandeAdresse.Statut.TRAITEE)
        adresse = EmailAddress.objects.get(user=lea)
        self.assertEqual((adresse.email, adresse.verified), ("lea.nouvelle@exemple.test", False))

        lien, avertissement = mail.outbox
        self.assertEqual(lien.to, ["lea.nouvelle@exemple.test"])
        self.assertIn(CONNEXION, lien.body)
        self.assertEqual(avertissement.to, ["lea.martin@enc-exemple.test"])
        self.assertIn("lea.martin@enc-exemple.test", avertissement.body)

    def test_le_lien_recu_active_le_compte_a_la_nouvelle_adresse(self):
        lea = self.lea_importee()
        self.changer(self.demande_pour(lea))
        self.client.logout()

        lien = re.search(rf"http://testserver({CONNEXION}\S+/)", mail.outbox[0].body).group(1)
        # Le compte importé accepte les CGU sur la page du lien (#189).
        self.client.post(lien, {"new_password1": NOUVEAU, "new_password2": NOUVEAU, "cgu": "on"})

        lea.refresh_from_db()
        self.assertTrue(lea.check_password(NOUVEAU))
        self.assertTrue(EmailAddress.objects.get(user=lea).verified)

    def test_un_compte_qui_a_deja_un_mot_de_passe_est_prevenu_sans_lien(self):
        ines = creer("ines@enc-exemple.test")  # déjà venue sur le nouveau site
        self.changer(self.demande_pour(ines, nouvelle_adresse="ines@exemple.test"))

        prevenue, avertissement = mail.outbox
        self.assertEqual(prevenue.to, ["ines@exemple.test"])
        self.assertIn("votre mot de passe habituel", prevenue.body)
        self.assertNotIn(CONNEXION, prevenue.body)
        self.assertEqual(avertissement.to, ["ines@enc-exemple.test"])

    def test_une_adresse_deja_prise_ne_change_rien(self):
        creer("lea.nouvelle@exemple.test")
        lea = self.lea_importee()
        demande = self.demande_pour(lea)

        reponse = self.changer(demande)

        self.assertContains(reponse, "Un autre compte utilise déjà la nouvelle adresse")
        lea.refresh_from_db()
        demande.refresh_from_db()
        self.assertEqual(lea.email, "lea.martin@enc-exemple.test")
        self.assertEqual(demande.statut, DemandeAdresse.Statut.A_TRAITER)
        self.assertEqual(len(mail.outbox), 0)

    def test_une_demande_deja_traitee_ne_change_rien(self):
        lea = self.lea_importee()
        demande = self.demande_pour(lea, statut=DemandeAdresse.Statut.REFUSEE)
        self.assertContains(self.changer(demande), "Cette demande est déjà traitée.")
        lea.refresh_from_db()
        self.assertEqual(lea.email, "lea.martin@enc-exemple.test")

    def test_seulement_en_post(self):
        demande = self.demande_pour(self.lea_importee())
        reponse = self.client.get(changer_l_adresse(demande))
        self.assertEqual(reponse.status_code, 405)

    def test_un_validateur_ne_peut_pas_changer_l_adresse(self):
        demande = self.demande_pour(self.lea_importee())
        self.client.force_login(creer("valid@exemple.test", groupe="Validateur"))
        reponse = self.client.post(changer_l_adresse(demande))
        self.assertEqual(reponse.status_code, 403)
        demande.refresh_from_db()
        self.assertEqual(demande.membre.email, "lea.martin@enc-exemple.test")

    def test_un_administrateur_ne_change_pas_l_adresse_d_un_superutilisateur(self):
        chef = creer("chef@enc-exemple.test", is_superuser=True, is_staff=True)
        demande = self.demande_pour(chef)
        reponse = self.client.post(changer_l_adresse(demande))
        self.assertEqual(reponse.status_code, 403)
        chef.refresh_from_db()
        self.assertEqual(chef.email, "chef@enc-exemple.test")

    def test_la_page_lien_envoye_mene_au_formulaire(self):
        self.client.logout()
        self.lea_importee()
        reponse = self.client.post(CONNEXION, {"email": "lea.martin@enc-exemple.test"})
        self.assertContains(reponse, f'href="{FORMULAIRE}"')

    # Après la relecture de Luc (#212)

    def test_le_cadre_du_bouton_passe_sous_le_formulaire(self):
        demande = self.demande_pour(self.lea_importee())
        page = self.client.get(fiche_demande(demande))
        self.assertContains(page, 'style="clear: both"')

    def test_sans_compte_l_administrateur_le_choisit_puis_le_bouton_apparait(self):
        lea = self.lea_importee()
        demande = self.demande_pour(None)  # ancienne adresse mal tapée
        page = self.client.get(fiche_demande(demande))
        self.assertContains(page, 'name="membre"')
        self.assertContains(page, "Aucun compte n'a cette ancienne adresse")

        self.client.post(fiche_demande(demande), {"membre": lea.pk, "statut": "a_traiter"})

        demande.refresh_from_db()
        self.assertEqual(demande.membre, lea)
        page = self.client.get(fiche_demande(demande))
        self.assertContains(page, "Changer l'adresse et envoyer le lien")
        self.assertNotContains(page, 'name="membre"')  # une fois relié, il ne change plus

    def test_une_adresse_prise_dans_allauth_seulement_ne_change_rien(self):
        lea = self.lea_importee()
        autre = creer("autre@exemple.test")
        EmailAddress.objects.create(user=autre, email="lea.nouvelle@exemple.test")
        self.assertContains(
            self.changer(self.demande_pour(lea)),
            "Un autre compte utilise déjà la nouvelle adresse",
        )
        lea.refresh_from_db()
        self.assertEqual(lea.email, "lea.martin@enc-exemple.test")

    def test_un_compte_desactive_n_est_pas_prevenu_a_la_nouvelle_adresse(self):
        lea = self.lea_importee()
        lea.is_active = False
        lea.save()

        reponse = self.changer(self.demande_pour(lea))

        self.assertContains(reponse, "le membre n&#x27;a pas été prévenu")
        self.assertEqual([m.to for m in mail.outbox], [["lea.martin@enc-exemple.test"]])


class AdresseChangeeSurLaFicheTests(OutilsLien, TestCase):
    """Une adresse changée sur la fiche du membre : allauth suit, la première connexion marche."""

    def test_la_premiere_connexion_marche_avec_la_nouvelle_adresse(self):
        lea = ChangerAdresseTests.lea_importee(self)
        admin = creer("admin@exemple.test", groupe="Administrateur")
        lea.email = "lea.fiche@exemple.test"
        requete = RequestFactory().post("/")
        requete.user = admin
        formulaire = type("Formulaire", (), {"changed_data": ["email"]})()
        site._registry[Membre].save_model(requete, lea, formulaire, change=True)

        self.assertEqual(
            list(EmailAddress.objects.filter(user=lea).values_list("email", "primary")),
            [("lea.fiche@exemple.test", True)],  # l'ancienne n'ouvre plus le compte
        )
        self.definir(self.demander_lien("lea.fiche@exemple.test"))

        lea.refresh_from_db()
        self.assertTrue(lea.check_password(NOUVEAU))
        self.assertTrue(EmailAddress.objects.get(user=lea).verified)
