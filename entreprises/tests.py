"""Les pages entreprises. Membres, entreprises et offres inventés (règle 1)."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.shortcuts import resolve_url
from django.test import TestCase
from django.urls import reverse

from membres.models import Experience

from .models import Contact, Fiche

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


class FicheEntrepriseTests(TestCase):
    """Ce que l'école ajoute dans le back-office : site, présentation, SIREN, contacts."""

    def setUp(self):
        self.alice, self.bruno = membre("Alice"), membre("Bruno")
        Experience.objects.create(
            membre=self.alice,
            intitule="Comptable",
            organisation="Exemple SA",
            service="Comptabilité",
            debut=2022,
        )
        Experience.objects.create(
            membre=self.bruno, intitule="Vendeur", organisation="Exemple SA", debut=2023
        )
        self.client.force_login(self.bruno)

    def test_sans_fiche_la_page_cherche_l_entreprise_sur_pappers_et_societe_com(self):
        reponse = self.client.get(EXEMPLE)
        self.assertContains(reponse, "https://www.pappers.fr/recherche?q=Exemple+SA")
        self.assertContains(reponse, "https://www.societe.com/cgi-bin/search?champs=Exemple+SA")
        self.assertNotContains(reponse, ">Site web<")

    def test_les_membres_en_poste_sont_ranges_par_service(self):
        services = self.client.get(EXEMPLE).context["services"]
        self.assertEqual([s["nom"] for s in services], ["Comptabilité", "Autres services"])
        self.assertEqual([e.membre for e in services[0]["experiences"]], [self.alice])
        self.assertEqual([e.membre for e in services[1]["experiences"]], [self.bruno])

    def test_la_fiche_ajoute_le_site_le_siren_et_les_contacts(self):
        fiche = Fiche.objects.create(
            nom="exemple sa", site_web="https://exemple.test", siren="123456789"
        )
        Contact.objects.create(
            fiche=fiche, service="comptabilité", nom="Mme Factice", email="rh@exemple.test"
        )
        Contact.objects.create(fiche=fiche, service="Ressources humaines", nom="M. Inventé")
        reponse = self.client.get(EXEMPLE)
        self.assertContains(reponse, 'href="https://exemple.test"')
        self.assertContains(reponse, "https://www.pappers.fr/entreprise/123456789")
        services = {s["nom"]: s for s in reponse.context["services"]}
        # Le contact rejoint le service des membres, quelle que soit l'écriture.
        self.assertEqual(len(services["comptabilité"]["contacts"]), 1)
        self.assertEqual(len(services["comptabilité"]["experiences"]), 1)
        self.assertContains(reponse, "mailto:rh@exemple.test")
        self.assertContains(reponse, "M. Inventé")
        # Une fiche suffit à donner une page, même sans membre ni offre.
        Fiche.objects.create(nom="Nouvelle SARL")
        nouvelle = self.client.get(reverse("entreprises:detail", args=["nouvelle-sarl"]))
        self.assertEqual(nouvelle.status_code, 200)
