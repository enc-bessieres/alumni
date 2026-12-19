from django.test import SimpleTestCase
from django.urls import reverse

from .champs import EXTENSIONS, nettoyer
from .templatetags.integrations import avec_integrations


class ImagesDansLeTexteTests(SimpleTestCase):
    def test_une_figure_et_sa_legende_sont_gardees(self):
        html = nettoyer(
            '<figure><img src="/media/articles/texte/a.jpg" alt="La salle" onerror="x()">'
            "<figcaption>La salle 12</figcaption></figure>"
        )
        self.assertIn('<img src="/media/articles/texte/a.jpg" alt="La salle">', html)
        self.assertIn("<figcaption>La salle 12</figcaption>", html)
        self.assertNotIn("onerror", html)

    def test_l_editeur_ouvre_la_page_d_envoi_des_images(self):
        self.assertEqual(EXTENSIONS["Figure"]["pickerUrl"], reverse("images:envoyer"))


class IntegrationsTests(SimpleTestCase):
    def test_un_lien_youtube_seul_sur_sa_ligne_devient_un_lecteur(self):
        for adresse in (
            "https://www.youtube.com/watch?v=abcdefghijk",
            "https://youtu.be/abcdefghijk?si=xyz",
            "https://www.youtube.com/shorts/abcdefghijk",
        ):
            with self.subTest(adresse=adresse):
                html = avec_integrations(f'<p><a href="{adresse}">{adresse}</a></p>')
                self.assertIn(
                    '<iframe src="https://www.youtube-nocookie.com/embed/abcdefghijk"', html
                )
                self.assertNotIn("<a ", html)

    def test_une_adresse_youtube_ecrite_sans_lien_devient_aussi_un_lecteur(self):
        html = avec_integrations("<p>https://youtu.be/abcdefghijk</p>")
        self.assertIn("youtube-nocookie.com/embed/abcdefghijk", html)

    def test_un_lien_youtube_dans_une_phrase_reste_un_lien(self):
        texte = '<p>À voir : <a href="https://youtu.be/abcdefghijk">la vidéo</a>.</p>'
        self.assertEqual(avec_integrations(texte), texte)

    def test_un_lien_vers_un_reseau_seul_sur_sa_ligne_devient_un_encadre(self):
        for adresse, reseau in (
            ("https://www.linkedin.com/posts/enc-bessieres_remise-activity-712", "LinkedIn"),
            ("https://www.instagram.com/p/Cabc123/", "Instagram"),
            ("https://www.tiktok.com/@encbessieres/video/712", "TikTok"),
            ("https://vm.tiktok.com/ZMabc/", "TikTok"),
            ("https://www.facebook.com/encbessieres/posts/712", "Facebook"),
            ("https://x.com/ENCBessieres/status/1234567890", "X"),
            ("https://twitter.com/ENCBessieres/status/1234567890", "X"),
        ):
            with self.subTest(adresse=adresse):
                html = avec_integrations(f'<p><a href="{adresse}">{adresse}</a></p>')
                self.assertIn(f'class="publication publication--{reseau.lower()}"', html)
                self.assertIn(f'href="{adresse}"', html)
                self.assertIn(f"Voir la publication sur {reseau}", html)

    def test_l_adresse_d_un_reseau_n_est_pas_protegee_deux_fois(self):
        adresse = "https://www.facebook.com/watch/?v=1&amp;t=2"
        html = avec_integrations(f'<p><a href="{adresse}">vidéo</a></p>')
        self.assertIn(f'href="{adresse}"', html)

    def test_un_site_au_nom_voisin_n_est_pas_pris_pour_un_reseau(self):
        texte = '<p><a href="https://fauxlinkedin.com/x">https://fauxlinkedin.com/x</a></p>'
        self.assertEqual(avec_integrations(texte), texte)

    def test_le_reste_du_texte_ne_change_pas(self):
        texte = "<h2>Titre</h2><p>Un paragraphe.</p>"
        self.assertEqual(avec_integrations(texte), texte)
