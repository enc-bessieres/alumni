from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from .models import Page

PAGES_DE_DEPART = ["a-propos", "mentions-legales", "cgu", "confidentialite", "charte-du-mentorat"]

# Remplies avec le texte de l'ENC par la migration 0004 (#81).
PAGES_REMPLIES = {"a-propos", "cgu", "confidentialite", "charte-du-mentorat", "mentions-legales"}


class PagesLibresTests(TestCase):
    def test_l_adresse_d_une_page(self):
        self.assertEqual(reverse("pages_libres:detail", args=["a-propos"]), "/page/a-propos/")

    def test_une_page_publiee_s_affiche(self):
        Page.objects.create(titre="Essai", slug="essai", contenu="Bonjour", publiee=True)

        reponse = self.client.get(reverse("pages_libres:detail", args=["essai"]))

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Bonjour")

    def test_une_page_non_publiee_donne_une_404(self):
        Page.objects.create(titre="Brouillon", slug="brouillon", contenu="x", publiee=False)

        reponse = self.client.get(reverse("pages_libres:detail", args=["brouillon"]))

        self.assertEqual(reponse.status_code, 404)

    def test_une_page_inconnue_donne_une_404(self):
        reponse = self.client.get(reverse("pages_libres:detail", args=["nexiste-pas"]))

        self.assertEqual(reponse.status_code, 404)

    def test_les_pages_de_depart_existent(self):
        for slug in PAGES_DE_DEPART:
            with self.subTest(slug=slug):
                if slug not in PAGES_REMPLIES:
                    contenu = Page.objects.get(slug=slug).contenu
                    self.assertTrue(contenu.startswith("<p>À COMPLÉTER : "))
                reponse = self.client.get(reverse("pages_libres:detail", args=[slug]))
                self.assertEqual(reponse.status_code, 200)

    def test_l_enregistrement_direct_est_aussi_nettoye(self):
        page = Page.objects.create(
            titre="X", slug="x", contenu="<p>Texte</p><script>alert(1)</script>", publiee=True
        )
        page.refresh_from_db()
        self.assertNotIn("<script", page.contenu)
        self.assertIn("Texte", page.contenu)

    def test_la_page_publique_affiche_le_html_nettoye(self):
        Page.objects.create(
            titre="X",
            slug="x",
            contenu="<h2>Titre</h2><script>alert(1)</script>",
            publiee=True,
        )
        reponse = self.client.get(reverse("pages_libres:detail", args=["x"]))
        self.assertContains(reponse, "<h2>Titre</h2>")
        self.assertNotContains(reponse, "<script>alert(1)</script>")


class BackOfficeTests(TestCase):
    """Back-office réservé à l'équipe ; un non-administrateur connecté reçoit une 403."""

    @classmethod
    def setUpTestData(cls):
        utilisateurs = get_user_model().objects
        mdp = "motdepasse-factice"
        identite = {"prenom": "Test", "nom": "Exemple"}
        cls.admin = utilisateurs.create_superuser("admin@exemple.test", mdp, **identite)
        cls.equipe = utilisateurs.create_user("equipe@exemple.test", mdp, is_staff=True, **identite)
        cls.membre = utilisateurs.create_user("membre@exemple.test", mdp, **identite)
        cls.liste = reverse("admin:pages_libres_page_changelist")

    def test_l_administrateur_voit_les_pages(self):
        self.client.force_login(self.admin)

        reponse = self.client.get(self.liste)

        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Mentions légales")

    def test_l_administrateur_modifie_une_page(self):
        page = Page.objects.get(slug="cgu")
        self.client.force_login(self.admin)

        self.client.post(
            reverse("admin:pages_libres_page_change", args=[page.pk]),
            {"titre": page.titre, "slug": "cgu", "contenu": "Nouveau texte", "publiee": "on"},
        )

        page.refresh_from_db()
        self.assertEqual(page.contenu, "Nouveau texte")

    def test_un_non_administrateur_recoit_une_403(self):
        self.client.force_login(self.membre)

        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 403)
        self.assertEqual(self.client.get(self.liste).status_code, 403)

    def test_un_visiteur_non_connecte_est_renvoye_a_la_connexion(self):
        reponse = self.client.get(self.liste)

        self.assertRedirects(reponse, f"{reverse('admin:login')}?next={self.liste}")

    def test_l_equipe_sans_permission_ne_peut_rien_modifier(self):
        self.client.force_login(self.equipe)

        self.assertEqual(self.client.get(self.liste).status_code, 403)
        ajout = reverse("admin:pages_libres_page_add")
        reponse = self.client.post(ajout, {"titre": "Pirate", "slug": "pirate", "contenu": "x"})
        self.assertEqual(reponse.status_code, 403)
        self.assertFalse(Page.objects.filter(slug="pirate").exists())

    def test_l_equipe_avec_la_permission_peut_modifier(self):
        self.equipe.user_permissions.add(Permission.objects.get(codename="change_page"))
        self.client.force_login(self.equipe)

        self.assertEqual(self.client.get(self.liste).status_code, 200)

    def test_un_membre_hors_equipe_peut_se_deconnecter(self):
        self.client.force_login(self.membre)
        reponse = self.client.post(reverse("admin:logout"))
        self.assertEqual(reponse.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_le_formulaire_supprime_le_html_dangereux(self):
        self.client.force_login(self.admin)
        contenu = (
            "<p>Bonjour</p><script>alert(1)</script>"
            '<p onclick="alert(2)">Clic</p>'
            '<p><a href="javascript:alert(3)">Piège</a></p>'
        )
        self.client.post(
            reverse("admin:pages_libres_page_add"),
            {"titre": "Test", "slug": "test", "contenu": contenu, "publiee": "on"},
        )
        page = Page.objects.get(slug="test")
        self.assertNotIn("<script", page.contenu)
        self.assertNotIn("onclick", page.contenu)
        self.assertNotIn("javascript:", page.contenu)
        self.assertIn("Bonjour", page.contenu)

    def test_le_formulaire_garde_la_mise_en_forme_autorisee(self):
        self.client.force_login(self.admin)
        contenu = (
            "<h2>Nos rencontres</h2>"
            '<p><strong>Important</strong> : <a href="https://exemple.test">le site</a></p>'
        )
        self.client.post(
            reverse("admin:pages_libres_page_add"),
            {"titre": "Test", "slug": "test", "contenu": contenu, "publiee": "on"},
        )
        page = Page.objects.get(slug="test")
        self.assertIn("<h2>Nos rencontres</h2>", page.contenu)
        self.assertIn("<strong>Important</strong>", page.contenu)
        self.assertIn('href="https://exemple.test"', page.contenu)
