"""
La page ouverte par le lien de la première connexion (#85, partie 3).
Adresses et mots de passe inventés (règle 1).
"""

import re
from unittest import mock

from allauth.account.models import EmailAddress
from django.conf import settings
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from membres.models import Membre

from .test_connexion_par_adresse import CONNEXION, MOT_DE_PASSE_PAGE, importer

MOT_DE_PASSE_OUBLIE = reverse("account_reset_password")

NOUVEAU = "un-nouveau-mot-de-passe-2026"


class OutilsLien:
    """Demander le lien de la première connexion, puis définir le mot de passe."""

    def setUp(self):
        cache.clear()  # les limites d'envoi d'allauth comptent dans le cache

    def demander_lien(self, email):
        """Étape 1 de la connexion, puis le lien lu dans l'e-mail reçu."""
        self.client.post(CONNEXION, {"email": email})
        return re.search(rf"http://testserver({CONNEXION}\S+/)", mail.outbox[-1].body).group(1)

    def definir(self, lien, mot_de_passe=NOUVEAU, confirmation=None, cgu="on"):
        donnees = {"new_password1": mot_de_passe, "new_password2": confirmation or mot_de_passe}
        if cgu:
            donnees["cgu"] = cgu  # un compte importé accepte les CGU à cette étape
        return self.client.post(lien, donnees)


class PremiereConnexionTests(OutilsLien, TestCase):
    def test_l_e_mail_et_la_page_disent_modifier_pour_un_inscrit_chez_datalumni(self):
        importer("ancien@exemple.test", compte_active=True)
        lien = self.demander_lien("ancien@exemple.test")
        self.assertIn("Modifier", mail.outbox[-1].subject)
        page = self.client.get(lien)
        self.assertContains(
            page, '<h1 class="titre-compte">Modifier mon mot de passe</h1>', html=True
        )

    def test_l_e_mail_et_la_page_disent_definir_pour_un_compte_jamais_active(self):
        importer("jamais@exemple.test", compte_active=False)
        lien = self.demander_lien("jamais@exemple.test")
        self.assertIn("Définir", mail.outbox[-1].subject)
        page = self.client.get(lien)
        self.assertContains(
            page, '<h1 class="titre-compte">Définir mon mot de passe</h1>', html=True
        )

    def test_la_page_ne_demande_jamais_l_ancien_mot_de_passe(self):
        importer("ancien@exemple.test", compte_active=True)
        page = self.client.get(self.demander_lien("ancien@exemple.test"))
        self.assertContains(page, 'name="new_password1"')
        self.assertContains(page, 'name="new_password2"')
        self.assertNotContains(page, 'name="old_password"')

    def test_le_mot_de_passe_enregistre_active_verifie_et_connecte(self):
        membre = importer("jamais@exemple.test", compte_active=False)
        reponse = self.definir(self.demander_lien("jamais@exemple.test"))

        self.assertRedirects(reponse, "/", fetch_redirect_response=False)
        membre.refresh_from_db()
        self.assertTrue(membre.check_password(NOUVEAU))
        self.assertTrue(membre.compte_active)  # il entre dans l'annuaire
        self.assertTrue(EmailAddress.objects.get(user=membre).verified)
        self.assertEqual(int(self.client.session["_auth_user_id"]), membre.pk)

    def test_ensuite_c_est_une_connexion_ordinaire(self):
        importer("jamais@exemple.test", compte_active=False)
        self.definir(self.demander_lien("jamais@exemple.test"))
        self.client.logout()

        reponse = self.client.post(CONNEXION, {"email": "jamais@exemple.test"})
        self.assertRedirects(reponse, MOT_DE_PASSE_PAGE, fetch_redirect_response=False)
        self.client.post(MOT_DE_PASSE_PAGE, {"login": "jamais@exemple.test", "password": NOUVEAU})
        self.assertIn("_auth_user_id", self.client.session)

    def test_le_lien_ne_sert_qu_une_fois(self):
        importer("ancien@exemple.test", compte_active=True)
        lien = self.demander_lien("ancien@exemple.test")
        self.definir(lien)
        self.client.logout()

        self.assertContains(self.client.get(lien), "Ce lien n'est plus valable")
        reponse = self.definir(lien, "un-autre-mot-de-passe-2026")
        self.assertContains(reponse, "Ce lien n'est plus valable")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_un_lien_expire_ou_faux_est_refuse(self):
        importer("ancien@exemple.test", compte_active=True)
        lien = self.demander_lien("ancien@exemple.test")
        with self.settings(PASSWORD_RESET_TIMEOUT=-1):
            self.assertContains(self.client.get(lien), "Ce lien n'est plus valable")
        self.assertContains(self.client.get(lien[:-3] + "xx/"), "Ce lien n'est plus valable")
        faux = reverse("membres:definir_mot_de_passe", args=["Zm9v", "abc"])
        self.assertContains(self.client.get(faux), "Ce lien n'est plus valable")

    def test_deux_mots_de_passe_differents_sont_refuses(self):
        membre = importer("ancien@exemple.test", compte_active=True)
        reponse = self.definir(
            self.demander_lien("ancien@exemple.test"), confirmation="pas-le-meme-2026"
        )
        self.assertEqual(reponse.status_code, 200)
        membre.refresh_from_db()
        self.assertFalse(membre.has_usable_password())
        self.assertFalse(EmailAddress.objects.get(user=membre).verified)

    def test_un_mot_de_passe_trop_simple_est_refuse(self):
        membre = importer("ancien@exemple.test", compte_active=True)
        self.definir(self.demander_lien("ancien@exemple.test"), "1234")
        membre.refresh_from_db()
        self.assertFalse(membre.has_usable_password())

    def test_un_compte_refuse_entre_temps_ne_peut_pas_utiliser_le_lien(self):
        membre = importer("ancien@exemple.test", compte_active=True)
        lien = self.demander_lien("ancien@exemple.test")
        Membre.objects.filter(pk=membre.pk).update(
            statut_inscription=Membre.StatutInscription.REFUSEE
        )
        self.assertContains(self.client.get(lien), "Ce lien n'est plus valable")

    def test_si_l_e_mail_ne_part_pas_le_membre_le_sait(self):
        importer("ancien@exemple.test", compte_active=True)
        with mock.patch("membres.connexion.send_mail", side_effect=OSError):
            reponse = self.client.post(CONNEXION, {"email": "ancien@exemple.test"})
        self.assertContains(reponse, "L&#x27;e-mail n&#x27;a pas pu partir.")


class MotDePasseOublieTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_un_compte_importe_passe_par_mot_de_passe_oublie_est_active_aussi(self):
        membre = importer("jamais@exemple.test", compte_active=False)
        self.client.post(MOT_DE_PASSE_OUBLIE, {"email": "jamais@exemple.test"})
        lien = re.search(rf"http://testserver({MOT_DE_PASSE_OUBLIE}key/\S+/)", mail.outbox[-1].body)
        page = self.client.get(lien.group(1), follow=True)  # allauth redirige vers set-password
        self.client.post(
            page.redirect_chain[-1][0],
            {"password1": NOUVEAU, "password2": NOUVEAU},
        )
        membre.refresh_from_db()
        self.assertTrue(membre.check_password(NOUVEAU))
        self.assertTrue(membre.compte_active)
        self.assertTrue(EmailAddress.objects.get(user=membre).verified)


class ProtectionsTests(OutilsLien, TestCase):
    """#85, partie 4 : renvoyer le lien, et les limites (docs/migration/export-reel.md)."""

    def test_renvoyer_le_lien_en_envoie_un_nouveau(self):
        importer("ancien@exemple.test", compte_active=True)
        self.client.post(CONNEXION, {"email": "ancien@exemple.test"})
        reponse = self.client.post(CONNEXION, {"email": "ancien@exemple.test", "renvoyer": ""})
        self.assertContains(reponse, "Un nouveau lien vient de partir.")
        self.assertEqual(len(mail.outbox), 2)

    def test_la_page_propose_de_renvoyer_le_lien(self):
        importer("ancien@exemple.test", compte_active=True)
        reponse = self.client.post(CONNEXION, {"email": "ancien@exemple.test"})
        self.assertContains(reponse, 'name="renvoyer"')
        self.assertContains(reponse, 'value="ancien@exemple.test"')
        self.assertNotContains(reponse, "Un nouveau lien vient de partir.")

    def test_un_lien_utilise_rend_les_autres_inutilisables(self):
        importer("ancien@exemple.test", compte_active=True)
        premier = self.demander_lien("ancien@exemple.test")
        second = self.demander_lien("ancien@exemple.test")
        self.definir(second)
        self.client.logout()
        self.assertContains(self.client.get(premier), "Ce lien n'est plus valable")

    def test_l_etape_1_est_limitee_par_adresse_ip(self):
        # « login » d'allauth : 30 par minute pour une IP, quelle que soit l'adresse tapée.
        for i in range(30):
            self.client.post(CONNEXION, {"email": f"essai{i}@exemple.test"})
        reponse = self.client.post(CONNEXION, {"email": "encore@exemple.test"})
        self.assertContains(reponse, "Trop de demandes. Réessayez dans quelques minutes.")

    def test_les_envois_sont_plafonnes_par_heure_pour_une_adresse(self):
        self.assertIn("/h/key", settings.ACCOUNT_RATE_LIMITS["reset_password"])
        importer("ancien@exemple.test", compte_active=True)
        limites = {"reset_password": "100/m/ip,100/m/key,3/h/key"}
        with self.settings(ACCOUNT_RATE_LIMITS=limites):
            for _ in range(3):
                self.client.post(CONNEXION, {"email": "ancien@exemple.test"})
            reponse = self.client.post(CONNEXION, {"email": "ancien@exemple.test"})
        self.assertContains(reponse, "Trop de demandes.")
        self.assertEqual(len(mail.outbox), 3)
