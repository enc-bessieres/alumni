"""Les pages entreprises. Membres, entreprises et offres inventés (règle 1)."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.shortcuts import resolve_url
from django.test import TestCase
from django.urls import reverse

from membres.models import Experience

LISTE = reverse("entreprises:liste")
EXEMPLE = reverse("entreprises:detail", args=["exemple-sa"])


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


class EntreprisesTests(TestCase):
    def setUp(self):
        self.alice, self.bruno = membre("Alice"), membre("Bruno")
        self.cache = membre("Chloe", visible_dans_annuaire=False)
        Experience.objects.create(
            membre=self.alice, intitule="Comptable", organisation="Exemple SA", debut=2022
        )
        # Une autre écriture du même nom, et un poste terminé.
        Experience.objects.create(
            membre=self.bruno, intitule="Stagiaire", organisation="exemple sa", debut=2019, fin=2020
        )
        Experience.objects.create(
            membre=self.cache, intitule="Directrice", organisation="Exemple SA", debut=2015
        )
        Experience.objects.create(
            membre=self.bruno, intitule="Développeur", organisation="Autre SARL", debut=2021
        )
        self.client.force_login(self.bruno)

    def test_un_visiteur_est_renvoye_vers_la_connexion(self):
        self.client.logout()
        connexion = resolve_url(settings.LOGIN_URL)
        for adresse in (LISTE, EXEMPLE):
            self.assertRedirects(
                self.client.get(adresse),
                f"{connexion}?next={adresse}",
                fetch_redirect_response=False,
            )

    def test_la_liste_regroupe_les_ecritures_d_un_meme_nom(self):
        reponse = self.client.get(LISTE)
        entreprises = {e["slug"]: e for e in reponse.context["page"]}
        self.assertEqual(set(entreprises), {"exemple-sa", "autre-sarl"})
        exemple = entreprises["exemple-sa"]
        self.assertEqual((exemple["nb_membres"], exemple["nb_en_poste"]), (2, 1))
        self.assertContains(reponse, "2 membres, dont 1 en poste")
        self.assertNotContains(reponse, "{#")
        self.assertEqual(len(self.client.get(LISTE, {"q": "autre"}).context["page"]), 1)

    def test_la_page_montre_qui_y_travaille_et_qui_y_est_passe(self):
        reponse = self.client.get(EXEMPLE)
        self.assertEqual([e.membre for e in reponse.context["en_poste"]], [self.alice])
        self.assertEqual([e.membre for e in reponse.context["passes"]], [self.bruno])
        self.assertContains(reponse, "Comptable")
        self.assertContains(reponse, reverse("messagerie:ecrire", args=[self.alice.pk]))
        # Celle qui s'est retirée de l'annuaire n'apparaît pas (règle 5).
        self.assertNotContains(reponse, "Directrice")
        inconnue = reverse("entreprises:detail", args=["inconnue"])
        self.assertEqual(self.client.get(inconnue).status_code, 404)

    def test_la_fiche_d_un_membre_mene_a_la_page_de_son_entreprise(self):
        fiche = self.client.get(reverse("membres:fiche", args=[self.alice.pk]))
        self.assertContains(fiche, f'<a href="{EXEMPLE}">Exemple SA</a>')
        offres = self.client.get(reverse("offres:liste"))
        self.assertContains(offres, f'href="{LISTE}"')
