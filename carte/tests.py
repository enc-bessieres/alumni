"""La carte des membres. Membres inventés ; aucun appel au réseau (règle 1)."""

from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.shortcuts import resolve_url
from django.test import TestCase
from django.urls import reverse

from membres.models import Experience
from referentiels.models import Diplome, Formation

from .exemples import creer_exemples
from .models import Ville

CARTE = reverse("carte:carte")


def membre(prenom, **champs):
    Membre = get_user_model()
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test",
        "motdepasse-factice",
        prenom=prenom,
        nom="Test",
        statut_inscription=Membre.StatutInscription.VALIDEE,
        **champs,
    )


class CarteTests(TestCase):
    def setUp(self):
        self.alice = membre("Alice", localisation="Lyon")
        membre("Bruno", localisation="lyon")  # une autre écriture de la même ville
        membre("Chloe", localisation="Lyon", visible_dans_annuaire=False)
        membre("Dan", localisation="Canada")
        # Sans ville au profil, c'est celle du poste actuel.
        emma = membre("Emma")
        Experience.objects.create(
            membre=emma, intitule="Comptable", organisation="Exemple SA", lieu="Nantes", debut=2022
        )
        Ville.objects.create(nom="Lyon", latitude=45.76, longitude=4.84)
        Ville.objects.create(nom="Nantes", latitude=47.22, longitude=-1.55)
        self.client.force_login(self.alice)

    def test_un_visiteur_est_renvoye_vers_la_connexion(self):
        self.client.logout()
        attendue = f"{resolve_url(settings.LOGIN_URL)}?next={CARTE}"
        self.assertRedirects(self.client.get(CARTE), attendue, fetch_redirect_response=False)

    def test_la_carte_compte_les_membres_de_l_annuaire_par_ville(self):
        reponse = self.client.get(CARTE)
        points = {point["nom"]: point for point in reponse.context["points"]}
        # Chloé s'est retirée de l'annuaire : elle n'est pas comptée (règle 5).
        self.assertEqual(
            {nom: point["n"] for nom, point in points.items()}, {"Lyon": 2, "Nantes": 1}
        )
        self.assertEqual(points["Lyon"]["lien"], reverse("membres:annuaire") + "?lieu=Lyon")
        # Le Canada n'a pas de coordonnées : son membre est compté à part.
        self.assertEqual(reponse.context["hors_carte"], 1)
        self.assertContains(reponse, "vendor/leaflet/leaflet.js")
        self.assertContains(reponse, "🗺️", count=0)
        self.assertNotContains(reponse, "{#")
        self.assertContains(self.client.get(reverse("membres:annuaire")), CARTE)

    def test_la_carte_se_filtre_comme_l_annuaire(self):
        dcg, sio = Diplome.objects.get(nom="DCG"), Diplome.objects.get(nom="BTS SIO")
        Formation.objects.create(membre=self.alice, diplome=dcg, promo=2020)
        Formation.objects.create(
            membre=get_user_model().objects.get(prenom="Emma"), diplome=sio, promo=2020
        )
        reponse = self.client.get(CARTE, {"diplome": dcg.pk, "promo": 2020, "tri": "promo"})
        points = reponse.context["points"]
        self.assertEqual([(point["nom"], point["n"]) for point in points], [("Lyon", 1)])
        # Le lien vers l'annuaire garde les filtres (pas le tri, qui n'en est pas un).
        attendu = f"?lieu=Lyon&diplome={dcg.pk}&promo=2020"
        self.assertEqual(points[0]["lien"], reverse("membres:annuaire") + attendu)
        self.assertContains(reponse, "Tout effacer")
        # Des filtres sans résultat : un message, pas « La carte est encore vide ».
        vide = self.client.get(CARTE, {"promo": 2020, "diplome": Diplome.objects.get(nom="ECG").pk})
        self.assertContains(vide, "Aucun membre placé sur la carte avec ces filtres.")
        # Une valeur invalide est ignorée.
        self.assertEqual(len(self.client.get(CARTE, {"promo": "abc"}).context["points"]), 2)

    def test_la_carte_s_ouvre_sur_la_france(self):
        script = (Path(settings.BASE_DIR) / "static/js/carte.js").read_text(encoding="utf-8")
        self.assertIn("carte.fitBounds(FRANCE);", script)
        self.assertIn("Voir le monde entier", script)

    def test_le_fond_de_carte_dit_de_quel_site_il_est_demande(self):
        # Sans cela, OpenStreetMap répond « Access blocked » à la place de la carte.
        script = (Path(settings.BASE_DIR) / "static/js/carte.js").read_text(encoding="utf-8")
        self.assertIn('referrerPolicy: "strict-origin-when-cross-origin"', script)

    def test_la_commande_cherche_seulement_les_villes_inconnues(self):
        with mock.patch("carte.geocodage.chercher", return_value=None) as chercher:
            call_command("geocoder_villes", stdout=mock.Mock())
            call_command("geocoder_villes", stdout=mock.Mock())  # rejouable sans rechercher
        chercher.assert_called_once_with("Canada")
        self.assertIsNone(Ville.objects.get(cle="canada").latitude)

    def test_les_exemples_placent_les_faux_membres_sans_reseau(self):
        with mock.patch("carte.geocodage.chercher") as chercher:
            places = creer_exemples(get_user_model().objects.all())
        chercher.assert_not_called()
        self.assertGreater(places, 0)
        self.assertTrue(Ville.objects.filter(nom="Paris", latitude__isnull=False).exists())
