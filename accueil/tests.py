from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from blog.models import Article
from membres.models import Membre
from referentiels.models import Diplome, Formation, Site


class AccueilTests(TestCase):
    def test_la_page_d_accueil_s_affiche(self):
        reponse = self.client.get(reverse("accueil:index"))

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Alumni ENC Bessières")

    def test_la_page_d_accueil_charge_htmx(self):
        reponse = self.client.get(reverse("accueil:index"))

        self.assertContains(reponse, "htmx-2.0.11.min.js")

    def test_sante_repond_ok(self):
        reponse = self.client.get(reverse("accueil:sante"))

        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.content, b"ok")

    def test_le_bandeau_presente_le_reseau(self):
        reponse = self.client.get(reverse("accueil:index"))

        self.assertNotContains(reponse, "À COMPLÉTER : phrase de présentation")


def creer_membre(email, nom="Test", **champs):
    return Membre.objects.create_user(
        email, prenom="Test", nom=nom, categorie=Membre.Categorie.ADMINISTRATIF, **champs
    )


class ChiffresClesTests(TestCase):
    def chiffres(self):
        return self.client.get(reverse("accueil:index")).context["chiffres"]

    def test_seuls_les_membres_valides_sont_comptes(self):
        creer_membre("valide@exemple.test", statut_inscription=Membre.StatutInscription.VALIDEE)
        creer_membre("en-attente@exemple.test")
        creer_membre(
            "inactif@exemple.test",
            statut_inscription=Membre.StatutInscription.VALIDEE,
            is_active=False,
        )
        creer_membre(  # importé de Datalumni, jamais activé (#85)
            "jamais-active@exemple.test",
            statut_inscription=Membre.StatutInscription.VALIDEE,
            compte_active=False,
        )

        self.assertEqual(self.chiffres()["membres"], 1)

    def test_une_formation_sans_promo_n_ajoute_pas_de_promo(self):
        # Import Datalumni (#84) : une formation peut ne pas avoir de promo.
        Formation.objects.create(
            membre=creer_membre("a@exemple.test"), diplome=Diplome.objects.first()
        )
        self.assertEqual(self.chiffres()["promos"], 0)

    def test_une_promo_n_est_comptee_qu_une_fois(self):
        diplome = Diplome.objects.first()
        site = Site.objects.first()
        for email, promo in [
            ("a@exemple.test", 2024),
            ("b@exemple.test", 2024),
            ("c@exemple.test", 2023),
        ]:
            Formation.objects.create(
                membre=creer_membre(email), diplome=diplome, site=site, promo=promo
            )

        self.assertEqual(self.chiffres()["promos"], 2)


class DerniersInscritsTests(TestCase):
    def setUp(self):
        valide = Membre.StatutInscription.VALIDEE
        creer_membre(
            "visible@exemple.test",
            nom="Visible",
            statut_inscription=valide,
            visible_dans_annuaire=True,
        )
        creer_membre(
            "cache@exemple.test",
            nom="Cache",
            statut_inscription=valide,
            visible_dans_annuaire=False,
        )
        creer_membre("attente@exemple.test", nom="Attente", visible_dans_annuaire=True)
        self.lecteur = creer_membre("lecteur@exemple.test", statut_inscription=valide)

    def test_un_visiteur_ne_voit_aucun_nom(self):
        reponse = self.client.get(reverse("accueil:index"))

        self.assertNotContains(reponse, "Derniers inscrits")
        self.assertNotContains(reponse, "Visible")
        self.assertContains(reponse, "Rejoindre le réseau")

    def test_un_membre_voit_seulement_les_membres_de_l_annuaire(self):
        self.client.force_login(self.lecteur)

        reponse = self.client.get(reverse("accueil:index"))

        self.assertContains(reponse, "Visible")
        self.assertNotContains(reponse, "Cache")
        self.assertNotContains(reponse, "Attente")


class ALaUneTests(TestCase):
    def creer_article(self, slug, il_y_a_jours, statut=Article.Statut.PUBLIE):
        return Article.objects.create(
            titre=f"Article {slug}",
            slug=slug,
            contenu="<p>Texte</p>",
            statut=statut,
            publie_le=timezone.now() - timedelta(days=il_y_a_jours),
        )

    def a_la_une(self):
        reponse = self.client.get(reverse("accueil:index"))
        return [article.slug for article in reponse.context["a_la_une"]]

    def test_seuls_les_articles_publies_sont_a_la_une(self):
        self.creer_article("publie", il_y_a_jours=1)
        self.creer_article("brouillon", il_y_a_jours=0, statut=Article.Statut.BROUILLON)
        self.assertEqual(self.a_la_une(), ["publie"])

    def test_trois_au_plus_les_plus_recents_d_abord(self):
        for jours in range(5):
            self.creer_article(f"article-{jours}", il_y_a_jours=jours)
        self.assertEqual(self.a_la_une(), ["article-0", "article-1", "article-2"])

    def test_sans_article_le_bloc_n_apparait_pas(self):
        reponse = self.client.get(reverse("accueil:index"))
        self.assertNotContains(reponse, "À la une")
