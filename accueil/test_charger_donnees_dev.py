"""La commande charger_donnees_dev, testée sur la base de test."""

from io import StringIO

from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib.auth import authenticate
from django.core.management import CommandError, call_command
from django.shortcuts import resolve_url
from django.test import TestCase, override_settings
from django.urls import reverse

from membres.models import Membre
from referentiels.models import Diplome, Formation

from .fausses_donnees import NOMBRE_PAR_DEFAUT


def charger(*arguments):
    sortie = StringIO()
    call_command("charger_donnees_dev", *arguments, stdout=sortie)
    return sortie.getvalue()


# Les tests tournent toujours avec DEBUG=False : on se met « en développement ». Le mot de passe
# est fixé ici : les tests ne dépendent pas de ce que chacun a mis dans son .env.
MOT_DE_PASSE_DE_TEST = "mot-de-passe-des-tests"


@override_settings(DEBUG=True, MOT_DE_PASSE_DONNEES_DEV=MOT_DE_PASSE_DE_TEST)
class ChargerDonneesDevTests(TestCase):
    def test_cree_les_1222_membres_de_l_annuaire_par_defaut(self):
        sortie = charger()
        self.assertEqual(Membre.objects.count(), NOMBRE_PAR_DEFAUT)
        self.assertIn(f"0 faux membres supprimés, {NOMBRE_PAR_DEFAUT} créés", sortie)

    def test_le_nombre_se_choisit(self):
        charger("--nombre", "5")
        self.assertEqual(Membre.objects.count(), 5)

    def test_relancer_remet_la_base_dans_le_meme_etat(self):
        charger("--nombre", "20")
        avant = sorted(Membre.objects.values_list("email", "nom", "categorie"))
        formations_avant = Formation.objects.count()
        # On abîme les fausses données : un membre renommé, un autre supprimé.
        premier, second = Membre.objects.all()[:2]
        premier.nom = "Modifié"
        premier.save()
        second.delete()

        sortie = charger("--nombre", "20")

        self.assertIn("19 faux membres supprimés, 20 créés", sortie)
        self.assertEqual(sorted(Membre.objects.values_list("email", "nom", "categorie")), avant)
        self.assertEqual(Formation.objects.count(), formations_avant)

    def test_relancer_apres_avoir_passe_un_faux_membre_dans_l_equipe(self):
        charger("--nombre", "5")
        promu = Membre.objects.first()
        promu.is_staff = True
        promu.save()

        sortie = charger("--nombre", "5")  # sans le correctif : e-mail déjà pris

        self.assertIn("5 faux membres supprimés, 5 créés", sortie)
        self.assertEqual(Membre.objects.count(), 5)
        self.assertFalse(Membre.objects.filter(is_staff=True).exists())

    def test_les_comptes_crees_a_la_main_ne_sont_jamais_touches(self):
        Membre.objects.create_superuser(
            "admin@exemple.test", "motdepasse-de-test", prenom="Admin", nom="Exemple"
        )
        Membre.objects.create_user(
            "ines.martin@exemple.test", "motdepasse-de-test", prenom="Inès", nom="Martin"
        )
        charger("--nombre", "5")
        charger("--nombre", "5")
        self.assertTrue(Membre.objects.filter(email="admin@exemple.test").exists())
        self.assertTrue(Membre.objects.filter(email="ines.martin@exemple.test").exists())
        self.assertEqual(Membre.objects.count(), 5 + 2)

    def test_les_faux_membres_sont_valides_et_ont_le_mot_de_passe_commun(self):
        charger("--nombre", "20")
        for membre in Membre.objects.all():
            membre.full_clean(exclude=["password"])  # respecte toutes les règles du modèle
            self.assertEqual(membre.statut_inscription, Membre.StatutInscription.VALIDEE)
            self.assertFalse(membre.is_staff)
        # Un membre qui a un mot de passe : 2 sur 10 n'en ont pas (première connexion, #85).
        un_membre = next(m for m in Membre.objects.all() if m.has_usable_password())
        self.assertEqual(
            authenticate(email=un_membre.email, password=MOT_DE_PASSE_DE_TEST), un_membre
        )

    def test_un_faux_membre_se_connecte_par_la_page_de_connexion(self):
        charger("--nombre", "3")
        membre = Membre.objects.first()
        # Par le nom des adresses (remarque d'Alex sur #34) : le test suit si elles changent.
        reponse = self.client.post(
            reverse("account_login"), {"login": membre.email, "password": MOT_DE_PASSE_DE_TEST}
        )
        attendue = resolve_url(settings.LOGIN_REDIRECT_URL)
        self.assertRedirects(reponse, attendue, fetch_redirect_response=False)
        self.assertEqual(int(self.client.session["_auth_user_id"]), membre.pk)

    def test_chaque_faux_membre_a_une_seule_adresse_verifiee_meme_apres_relance(self):
        charger("--nombre", "5")
        charger("--nombre", "5")
        self.assertEqual(EmailAddress.objects.count(), 5)
        self.assertEqual(EmailAddress.objects.filter(verified=True, primary=True).count(), 5)

    def test_les_trois_situations_de_la_premiere_connexion(self):
        # #85 : 2 faux membres sur 10 sont importés sans mot de passe (rangs 8 et 9).
        charger("--nombre", "20")
        importes = [m for m in Membre.objects.order_by("pk") if not m.has_usable_password()]
        self.assertEqual([m.compte_active for m in importes], [True, False, True, False])
        self.assertFalse(EmailAddress.objects.filter(user__in=importes, verified=True).exists())
        ordinaires = Membre.objects.exclude(pk__in=[m.pk for m in importes])
        self.assertEqual(ordinaires.count(), 16)
        self.assertTrue(all(m.compte_active and m.has_usable_password() for m in ordinaires))

    def test_les_referentiels_sont_deja_la_grace_a_la_migration(self):
        charger("--nombre", "1")
        self.assertEqual(Diplome.objects.count(), 20)

    def test_chaque_alumni_a_son_parcours(self):
        charger("--nombre", "50")
        for membre in Membre.objects.filter(categorie="alumni").prefetch_related("formations"):
            self.assertIn(membre.formations.count(), (1, 2))

    @override_settings(DEBUG=False, FAUSSES_DONNEES=False)
    def test_refuse_de_tourner_hors_developpement(self):
        with self.assertRaises(CommandError):
            charger("--nombre", "1")
        self.assertEqual(Membre.objects.count(), 0)

    @override_settings(DEBUG=False, FAUSSES_DONNEES=True)
    def test_la_recette_l_autorise_sans_le_mode_debogage(self):
        charger("--nombre", "3")
        self.assertEqual(Membre.objects.count(), 3)


@override_settings(DEBUG=True, MOT_DE_PASSE_DONNEES_DEV=MOT_DE_PASSE_DE_TEST)
class RetirerLesFaussesDonneesTests(TestCase):
    def test_retirer_efface_les_faux_sans_toucher_aux_autres_comptes(self):
        from offres.models import Offre

        vrai = Membre.objects.create_user("vrai.membre@exemple.org", "motdepasse-factice")
        a_la_main = Membre.objects.create_user("admin@exemple.test", "motdepasse-factice")
        call_command("charger_donnees_dev", "--nombre", "20", stdout=StringIO())
        self.assertEqual(Membre.objects.count(), 22)

        sortie = StringIO()
        call_command("charger_donnees_dev", "--retirer", stdout=sortie)

        self.assertIn("20 faux membre(s)", sortie.getvalue())
        self.assertIn("Rien n'a été recréé", sortie.getvalue())
        self.assertEqual(set(Membre.objects.all()), {vrai, a_la_main})
        self.assertFalse(Offre.objects.filter(email_contact__endswith="@exemple.test").exists())
