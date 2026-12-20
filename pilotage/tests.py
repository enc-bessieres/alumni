from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import Group
from django.shortcuts import resolve_url
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from membres.models import Experience, Membre
from referentiels.models import Diplome, Formation

TABLEAU, EXPORT = reverse("pilotage:tableau"), reverse("pilotage:export")


def membre(prenom, **champs):
    champs.setdefault("statut_inscription", Membre.StatutInscription.VALIDEE)
    champs.setdefault("categorie", Membre.Categorie.ALUMNI)
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test", "motdepasse-factice", prenom=prenom, nom="Test", **champs
    )


class TableauDeBordTests(TestCase):
    def setUp(self):
        self.pilote = membre("Pilote", categorie=Membre.Categorie.ENSEIGNANT)
        self.pilote.groups.add(Group.objects.get(name="Pilotage"))
        self.alice = membre("Alice", cgu_acceptees_le=timezone.now(), localisation="Lyon")
        self.alice.last_login = timezone.now()
        self.alice.save()
        membre("Dormant", compte_active=False)  # importé, jamais ouvert
        membre("Attente", statut_inscription=Membre.StatutInscription.EN_ATTENTE)
        sio = Diplome.objects.get(nom="BTS SIO")
        Formation.objects.create(membre=self.alice, diplome=sio, promo=2015)
        Formation.objects.create(
            membre=Membre.objects.get(prenom="Dormant"), diplome=sio, promo=2012
        )
        Experience.objects.create(
            membre=self.alice, intitule="Comptable", organisation="Exemple SA", debut=2020
        )
        self.client.force_login(self.pilote)

    def test_le_tableau_est_reserve_a_qui_pilote(self):
        self.client.logout()
        attendue = f"{resolve_url(settings.LOGIN_URL)}?next={TABLEAU}"
        self.assertRedirects(self.client.get(TABLEAU), attendue, fetch_redirect_response=False)
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(TABLEAU).status_code, 403)
        self.assertEqual(self.client.get(EXPORT).status_code, 403)
        # Le lien du menu n'est montré qu'à qui a la permission.
        self.assertNotContains(self.client.get(reverse("accueil:index")), TABLEAU)
        self.client.force_login(self.pilote)
        self.assertContains(self.client.get(reverse("accueil:index")), TABLEAU)

    def test_le_groupe_pilotage_ne_donne_que_le_tableau(self):
        codes = Group.objects.get(name="Pilotage").permissions.values_list("codename", flat=True)
        self.assertEqual(list(codes), ["voir_le_tableau_de_bord"])
        self.assertFalse(self.pilote.is_staff)

    def test_la_vue_d_ensemble_distingue_comptes_et_membres_actives(self):
        ensemble = self.client.get(TABLEAU).context["ensemble"]
        # Pilote, Alice, Dormant et Attente sont des comptes ; Pilote et Alice sont activés.
        self.assertEqual((ensemble["comptes"], ensemble["membres"]), (4, 2))
        self.assertEqual(ensemble["taux_activation"], 50)
        self.assertEqual(ensemble["dormants"], 1)
        # Connectés : Alice, et Pilote qui vient de se connecter pour ce test.
        self.assertEqual((ensemble["connectes"], ensemble["arrives"]), (2, 1))

    def test_l_activation_par_diplome_et_par_decennie(self):
        contexte = self.client.get(TABLEAU).context
        sio = contexte["par_diplome"][0]
        self.assertEqual(
            (sio["nom"], sio["comptes"], sio["membres"], sio["taux"]), ("BTS SIO", 2, 1, 50)
        )
        self.assertEqual(contexte["par_decennie"][0]["nom"], "2010-2019")
        self.assertEqual(contexte["par_decennie"][0]["comptes"], 2)

    def test_les_carrieres_et_ce_qui_est_a_traiter(self):
        contexte = self.client.get(TABLEAU).context
        self.assertEqual(contexte["carrieres"]["entreprises"][0]["nom"], "Exemple SA")
        self.assertEqual(contexte["carrieres"]["villes"][0]["nom"], "Lyon")
        self.assertEqual(contexte["a_traiter"][0][:2], ("Inscriptions à valider", 1))

    def test_la_periode_change_les_mesures_et_une_valeur_inconnue_donne_30_jours(self):
        Membre.objects.filter(pk=self.alice.pk).update(
            cgu_acceptees_le=timezone.now() - timedelta(days=60)
        )
        self.assertEqual(self.client.get(TABLEAU).context["ensemble"]["arrives"], 0)
        trimestre = self.client.get(TABLEAU, {"periode": 90})
        self.assertEqual(trimestre.context["ensemble"]["arrives"], 1)
        self.assertEqual(self.client.get(TABLEAU, {"periode": "abc"}).context["jours"], 30)

    def test_la_page_et_l_export_ne_donnent_aucun_nom_de_membre(self):
        page = self.client.get(TABLEAU)
        self.assertNotContains(page, "alice@exemple.test")
        self.assertNotContains(page, "Alice")
        export = self.client.get(EXPORT)
        self.assertEqual(export["Content-Type"], "text/csv; charset=utf-8")
        contenu = export.content.decode("utf-8")
        self.assertIn("Vue d'ensemble;Membres activés;2;50 %", contenu)
        self.assertIn("Activation par diplôme;BTS SIO;2;1 activés (50 %)", contenu)
        self.assertNotIn("Alice", contenu)
