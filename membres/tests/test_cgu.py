"""
Les CGU de l'ENC : acceptées à l'inscription, ou à la première connexion d'un compte importé
de Datalumni (l'export n'a pas la date d'acceptation : docs/migration/export-reel.md).
Adresses et mots de passe inventés (règle 1).
"""

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from membres.models import Membre

from .test_connexion_par_adresse import importer
from .test_inscription import EMAIL, INSCRIPTION, formulaire
from .test_premiere_connexion import NOUVEAU, OutilsLien

PAGE_CGU = reverse("pages_libres:detail", args=["cgu"])


class CguPremiereConnexionTests(OutilsLien, TestCase):
    def test_un_compte_importe_voit_la_case_et_le_lien_vers_les_cgu(self):
        importer("jamais@exemple.test", compte_active=False)
        page = self.client.get(self.demander_lien("jamais@exemple.test"))

        self.assertContains(page, 'name="cgu"')
        self.assertContains(page, f'href="{PAGE_CGU}"')

    def test_sans_la_case_le_mot_de_passe_n_est_pas_enregistre(self):
        membre = importer("jamais@exemple.test", compte_active=False)
        reponse = self.definir(self.demander_lien("jamais@exemple.test"), cgu=None)

        self.assertContains(reponse, "Vous devez accepter les CGU pour entrer sur le site.")
        membre.refresh_from_db()
        self.assertFalse(membre.has_usable_password())
        self.assertFalse(membre.compte_active)
        self.assertIsNone(membre.cgu_acceptees_le)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_avec_la_case_la_date_d_acceptation_est_enregistree(self):
        membre = importer("ancien@exemple.test", compte_active=True)
        avant = timezone.now()
        self.definir(self.demander_lien("ancien@exemple.test"))

        membre.refresh_from_db()
        self.assertTrue(membre.check_password(NOUVEAU))
        self.assertGreaterEqual(membre.cgu_acceptees_le, avant)

    def test_des_cgu_deja_acceptees_ne_sont_pas_redemandees(self):
        acceptees = timezone.now() - timezone.timedelta(days=30)
        membre = importer("jamais@exemple.test", compte_active=False, cgu_acceptees_le=acceptees)
        lien = self.demander_lien("jamais@exemple.test")

        self.assertNotContains(self.client.get(lien), 'name="cgu"')
        self.definir(lien, cgu=None)
        membre.refresh_from_db()
        self.assertTrue(membre.check_password(NOUVEAU))
        self.assertEqual(membre.cgu_acceptees_le, acceptees)  # la première date est gardée


class CguInscriptionTests(TestCase):
    def setUp(self):
        cache.clear()  # les limites d'inscription d'allauth comptent dans le cache

    def test_l_inscription_enregistre_la_date_d_acceptation(self):
        avant = timezone.now()
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(INSCRIPTION, formulaire())

        self.assertGreaterEqual(Membre.objects.get(email=EMAIL).cgu_acceptees_le, avant)
