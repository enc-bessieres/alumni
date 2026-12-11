"""
La connexion commence par l'adresse e-mail seule (#85, partie 2).
Adresses et mots de passe inventés (règle 1).
"""

from allauth.account.models import EmailAddress
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from membres.models import Membre

from .test_connexion import MOT_DE_PASSE, creer_membre

# Les adresses viennent de reverse() : les tests suivent si une adresse change.
CONNEXION = reverse("membres:connexion")
MOT_DE_PASSE_PAGE = reverse("account_login")
ANNUAIRE = reverse("membres:annuaire")


def importer(email, compte_active, **champs):
    """Un compte importé de Datalumni : sans mot de passe, adresse non vérifiée (#84)."""
    membre = creer_membre(email, adresse_verifiee=False, compte_active=compte_active, **champs)
    membre.set_unusable_password()
    membre.save()
    return membre


class ConnexionParAdresseTests(TestCase):
    def setUp(self):
        cache.clear()  # les limites d'envoi d'allauth comptent dans le cache

    def continuer(self, email, **donnees):
        return self.client.post(CONNEXION, {"email": email, **donnees})

    def test_la_premiere_etape_ne_demande_que_l_adresse(self):
        reponse = self.client.get(CONNEXION)
        self.assertContains(reponse, 'name="email"')
        self.assertContains(reponse, "Continuer")
        self.assertNotContains(reponse, 'type="password"')

    def test_le_menu_et_les_pages_reservees_menent_a_la_premiere_etape(self):
        reponse = self.client.get(ANNUAIRE)
        self.assertRedirects(reponse, f"{CONNEXION}?next={ANNUAIRE}", fetch_redirect_response=False)

    def test_un_compte_avec_mot_de_passe_passe_au_mot_de_passe_avec_l_adresse_remplie(self):
        creer_membre("ines@exemple.test")
        reponse = self.continuer("ines@exemple.test")
        self.assertRedirects(reponse, MOT_DE_PASSE_PAGE, fetch_redirect_response=False)
        page = self.client.get(MOT_DE_PASSE_PAGE)
        self.assertContains(page, 'value="ines@exemple.test"')
        self.assertEqual(len(mail.outbox), 0)

    def test_puis_le_membre_se_connecte_avec_son_mot_de_passe(self):
        creer_membre("ines@exemple.test")
        self.continuer("ines@exemple.test")
        self.client.post(
            MOT_DE_PASSE_PAGE, {"login": "ines@exemple.test", "password": MOT_DE_PASSE}
        )
        self.assertIn("_auth_user_id", self.client.session)

    def test_une_adresse_inconnue_suit_le_meme_chemin_sans_rien_envoyer(self):
        # Rien ne distingue une adresse inconnue d'un compte qui a un mot de passe.
        reponse = self.continuer("personne@exemple.test")
        self.assertRedirects(reponse, MOT_DE_PASSE_PAGE, fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 0)

    def test_l_adresse_suivante_est_transmise_au_mot_de_passe(self):
        creer_membre("ines@exemple.test")
        reponse = self.continuer("ines@exemple.test", next=ANNUAIRE)
        self.assertRedirects(
            reponse, f"{MOT_DE_PASSE_PAGE}?next=%2Fannuaire%2F", fetch_redirect_response=False
        )

    def test_une_adresse_suivante_vers_un_autre_site_est_ignoree(self):
        creer_membre("ines@exemple.test")
        reponse = self.continuer("ines@exemple.test", next="https://exemple.com/")
        self.assertRedirects(reponse, MOT_DE_PASSE_PAGE, fetch_redirect_response=False)

    def test_deja_inscrit_chez_datalumni_on_l_invite_a_modifier_son_mot_de_passe(self):
        importer("ancien@exemple.test", compte_active=True)
        reponse = self.continuer("ancien@exemple.test")
        self.assertContains(reponse, "Pour continuer, modifiez votre mot de passe.")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["ancien@exemple.test"])
        self.assertIn("Modifier mon mot de passe", mail.outbox[0].body)

    def test_jamais_inscrit_on_l_invite_a_definir_son_mot_de_passe(self):
        importer("jamais@exemple.test", compte_active=False)
        reponse = self.continuer("Jamais@Exemple.test")  # majuscules comprises
        self.assertContains(reponse, "Pour activer votre compte, définissez votre mot de passe.")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["jamais@exemple.test"])
        self.assertIn("Définir mon mot de passe", mail.outbox[0].body)

    def test_le_lien_ne_connecte_pas_et_ne_verifie_rien_a_lui_seul(self):
        membre = importer("jamais@exemple.test", compte_active=False)
        self.continuer("jamais@exemple.test")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertFalse(EmailAddress.objects.get(user=membre).verified)

    def test_un_compte_refuse_ou_desactive_ne_recoit_pas_de_lien(self):
        importer(
            "refuse@exemple.test",
            compte_active=False,
            statut_inscription=Membre.StatutInscription.REFUSEE,
        )
        importer("parti@exemple.test", compte_active=True, is_active=False)
        for adresse in ("refuse@exemple.test", "parti@exemple.test"):
            reponse = self.continuer(adresse)
            self.assertRedirects(reponse, MOT_DE_PASSE_PAGE, fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 0)

    def test_les_envois_sont_limites_pour_une_meme_adresse(self):
        importer("ancien@exemple.test", compte_active=True)
        for _ in range(5):  # « reset_password » d'allauth : 5 par minute pour une adresse
            self.continuer("ancien@exemple.test")
        reponse = self.continuer("ancien@exemple.test")
        self.assertContains(reponse, "Trop de demandes. Réessayez dans quelques minutes.")
        self.assertEqual(len(mail.outbox), 5)

    def test_un_membre_deja_connecte_va_a_l_accueil(self):
        creer_membre("ines@exemple.test")
        self.client.login(email="ines@exemple.test", password=MOT_DE_PASSE)
        self.assertRedirects(self.client.get(CONNEXION), reverse("accueil:index"))
