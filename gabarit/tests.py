import json
import re
import struct
from types import SimpleNamespace

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.storage.cookie import CookieStorage
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import include, path, reverse
from django.utils.html import escape
from django.views.defaults import permission_denied

from config.urls import urlpatterns as adresses_du_site

from .menu import MENU, NB_ENTREES_MOBILE, PIED_DE_PAGE
from .urls import urlpatterns as pages_provisoires


class GabaritCommunTests(TestCase):
    def test_l_entete_affiche_le_nom_du_site_et_mene_a_l_accueil(self):
        reponse = self.client.get(reverse("accueil:index"))

        self.assertContains(reponse, '<a class="marque" href="/">')
        self.assertContains(reponse, "Alumni ENC Bessières")

    def test_le_menu_d_ordinateur_est_dans_l_en_tete(self):
        reponse = self.client.get("/")
        html = reponse.content.decode()
        entete = html[html.index('<header class="entete">') : html.index("</header>")]
        self.assertIn('<nav class="menu-principal" aria-label="Menu principal">', entete)
        self.assertIn("Ressources", entete)

    def test_un_lien_permet_d_aller_directement_au_contenu(self):
        reponse = self.client.get(reverse("accueil:index"))

        self.assertContains(reponse, '<a class="evitement" href="#contenu">Aller au contenu</a>')
        self.assertContains(reponse, '<main id="contenu" class="contenu contenu--accueil">')

    def test_chaque_rubrique_a_sa_classe_pour_sa_mise_en_page(self):
        # pages.css met en forme chaque rubrique d'après la classe de <main>.
        reponse = self.client.get(reverse("account_login"))

        self.assertContains(reponse, '<main id="contenu" class="contenu contenu--compte">')
        self.assertContains(reponse, "/static/css/pages.css")

    def test_le_pied_de_page_cite_les_deux_sites(self):
        reponse = self.client.get(reverse("accueil:index"))

        self.assertContains(reponse, "<footer")
        self.assertContains(reponse, "ENC Bessières Apprentissage")

    def test_l_en_tete_affiche_le_logo_de_l_ecole(self):
        reponse = self.client.get(reverse("accueil:index"))

        self.assertContains(reponse, 'alt="ENC Bessières, École nationale de commerce"')
        self.assertNotContains(reponse, "À COMPLÉTER : logo")
        logo = settings.BASE_DIR / "static" / "images" / "logo-enc-bessieres.png"
        self.assertTrue(logo.is_file())

    def test_un_visiteur_peut_rejoindre_le_reseau_depuis_l_en_tete(self):
        reponse = self.client.get(reverse("accueil:index"))
        html = reponse.content.decode()
        entete = html[html.index('<header class="entete">') : html.index("</header>")]

        self.assertIn(f'href="{reverse("account_signup")}">Rejoindre le réseau</a>', entete)

    def test_le_pied_de_page_reprend_les_rubriques_du_menu(self):
        reponse = self.client.get(reverse("accueil:index"))
        html = reponse.content.decode()
        pied = html[html.index('<footer class="pied">') : html.index("</footer>")]

        for entree in MENU[1:]:
            with self.subTest(entree=entree.libelle):
                self.assertIn(escape(entree.libelle), pied)


class MenuTests(TestCase):
    def test_le_menu_affiche_tous_les_libelles(self):
        reponse = self.client.get(reverse("accueil:index"))

        for entree in MENU:
            self.assertContains(reponse, escape(entree.libelle))

    def test_la_barre_mobile_a_quatre_entrees_puis_plus(self):
        reponse = self.client.get(reverse("accueil:index"))

        self.assertEqual(len(reponse.context["menu_mobile"]), NB_ENTREES_MOBILE)
        # « Plus » : les entrées restantes, et « Coup de main », que la barre ne montre pas.
        plus = [entree["libelle"] for entree in reponse.context["menu_plus"]]
        self.assertEqual(len(plus), len(MENU) - NB_ENTREES_MOBILE + 1)
        self.assertEqual(plus[0], "Coup de main")
        self.assertContains(reponse, "<summary>Plus</summary>")

    def test_le_fil_d_actualite_est_dans_le_menu_et_court_sur_mobile(self):
        reponse = self.client.get(reverse("accueil:index"))

        fil = reponse.context["menu_mobile"][1]
        self.assertEqual((fil["libelle"], fil["url"]), ("Fil d'actualité", reverse("fil:fil")))
        self.assertEqual(fil["libelle_court"], "Fil")
        # Le blog garde son entrée « Actualités », distincte du fil.
        self.assertIn("Actualités", [entree["libelle"] for entree in reponse.context["menu"]])

    def test_sans_libelle_court_le_mobile_affiche_le_libelle(self):
        reponse = self.client.get(reverse("accueil:index"))

        accueil = reponse.context["menu_mobile"][0]
        self.assertEqual(accueil["libelle_court"], "Accueil")

    def test_l_entree_de_la_page_courante_est_active(self):
        # Une page publique : l'annuaire, lui, demande d'être connecté.
        reponse = self.client.get(reverse("blog:liste"))

        actives = [e["libelle"] for e in reponse.context["menu"] if e["actif"]]
        self.assertEqual(actives, ["Actualités"])
        self.assertContains(reponse, 'aria-current="page"')

    def test_seules_les_listes_des_menus_perdent_leurs_puces(self):
        css = (settings.BASE_DIR / "static" / "css" / "site.css").read_text(encoding="utf-8")

        # Aucune règle ne vise toutes les listes du site : celles du contenu gardent leurs puces.
        self.assertNotRegex(css, r"(?m)^ul\s*[,{]")
        self.assertIn("nav ul {", css)

    def test_les_pages_provisoires_affichent_bientot_disponible(self):
        for page in pages_provisoires:
            if page.name in ("profil", "parametres"):
                continue  # réservées aux membres connectés : voir test_pages_privees.py
            with self.subTest(page=page.name):
                reponse = self.client.get(reverse(f"gabarit:{page.name}"))

                self.assertContains(reponse, "Bientôt disponible.")
                self.assertContains(reponse, "Revenir à l'accueil")


class FauxMembre:
    """Un membre connecté, sans base de données.

    La zone membre n'utilise que les méthodes standard d'un compte Django : elle fonctionne
    avec le modèle Membre d'Alex (issue #9) comme avec le compte par défaut.
    """

    is_authenticated = True

    def __init__(self, prenom, nom, email):
        self.prenom = prenom
        self.nom = nom
        self.email = email

    def get_short_name(self):
        return self.prenom

    def get_full_name(self):
        return f"{self.prenom} {self.nom}".strip()

    def get_username(self):
        return self.email


class ZoneMembreTests(SimpleTestCase):
    def afficher(self, utilisateur):
        requete = RequestFactory().get("/")
        requete.user = utilisateur
        return render_to_string("gabarit/zone_membre.html", request=requete)

    def test_un_visiteur_voit_se_connecter(self):
        html = self.afficher(AnonymousUser())

        self.assertIn("Se connecter", html)
        self.assertNotIn("Paramètres", html)

    def test_un_membre_voit_son_prenom_ses_initiales_et_son_menu(self):
        html = self.afficher(FauxMembre("Chloé", "Petit", "chloe.petit@exemple.test"))

        self.assertIn("Chloé", html)
        self.assertIn(">CP<", html)
        self.assertIn("Profil", html)
        self.assertIn("Paramètres", html)
        self.assertIn("Messages", html)
        self.assertNotIn("Se connecter", html)

    def test_sans_nom_l_initiale_vient_de_l_identifiant(self):
        html = self.afficher(FauxMembre("", "", "bruno@exemple.test"))

        self.assertIn(">B<", html)
        self.assertIn("bruno@exemple.test", html)


class CouleursTests(SimpleTestCase):
    def lire_css(self):
        chemin = settings.BASE_DIR / "static" / "css" / "site.css"
        return chemin.read_text(encoding="utf-8")

    def test_le_bordeaux_est_declare_dans_root(self):
        racine = re.search(r":root\s*\{(.*?)\}", self.lire_css(), re.DOTALL).group(1)

        self.assertIn("--bordeaux:", racine)

    def test_les_couleurs_ne_sont_ecrites_que_dans_root(self):
        hors_racine = re.sub(r":root\s*\{.*?\}", "", self.lire_css(), count=1, flags=re.DOTALL)

        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", hors_racine), [])


class FocusClavierTests(SimpleTestCase):
    """Accessibilité, « focus visible » : au clavier, on voit toujours où l'on est (#163)."""

    def test_les_cases_a_cocher_gardent_le_contour_du_focus(self):
        css = (settings.BASE_DIR / "static" / "css" / "site.css").read_text(encoding="utf-8")

        # Chaque règle qui retire le contour doit laisser de côté les cases et les radios.
        for selecteur in re.findall(r"([^{}]+)\{[^}]*outline:\s*none", css):
            with self.subTest(selecteur=selecteur.strip()):
                self.assertIn('input:not([type="checkbox"], [type="radio"])', selecteur)


class PagesErreurTests(TestCase):
    def test_la_page_404_utilise_le_gabarit(self):
        reponse = self.client.get("/cette-page-n-existe-pas/")

        self.assertContains(reponse, "Page introuvable", status_code=404)
        self.assertContains(reponse, "Annuaire", status_code=404)

    def test_la_page_403_utilise_le_gabarit(self):
        requete = RequestFactory().get("/page-interdite/")

        reponse = permission_denied(requete, PermissionDenied())

        self.assertContains(reponse, "Accès refusé", status_code=403)
        self.assertContains(reponse, "Annuaire", status_code=403)


class ComposantsPartagesTests(SimpleTestCase):
    """Les composants que les autres domaines reprennent dans leurs gabarits (fil, blog…)."""

    def test_le_css_definit_les_composants_partages(self):
        css = (settings.BASE_DIR / "static" / "css" / "site.css").read_text(encoding="utf-8")

        for classe in ("carte", "carte-entete", "etiquette", "avatar", "depliant", "vignette"):
            with self.subTest(classe=classe):
                self.assertRegex(css, rf"(?m)^\.{classe}\b")
        for type_d_element in ("post", "article", "evenement"):
            with self.subTest(etiquette=type_d_element):
                self.assertIn(f".etiquette--{type_d_element} {{", css)

    def test_l_avatar_affiche_les_initiales_du_membre(self):
        membre = SimpleNamespace(prenom="léa", nom="Martin")

        html = render_to_string("gabarit/_avatar.html", {"membre": membre})
        petit = render_to_string("gabarit/_avatar.html", {"membre": membre, "petit": True})

        self.assertInHTML('<span class="avatar" aria-hidden="true">LM</span>', html)
        self.assertInHTML('<span class="avatar avatar--petit" aria-hidden="true">LM</span>', petit)


class ApplicationInstallableTests(TestCase):
    statique = settings.BASE_DIR / "static"

    def lire_manifeste(self):
        return json.loads((self.statique / "manifest.webmanifest").read_text(encoding="utf-8"))

    def bordeaux_du_css(self):
        css = (self.statique / "css" / "site.css").read_text(encoding="utf-8")
        return re.search(r"--bordeaux:\s*(#[0-9a-fA-F]{6})", css).group(1).lower()

    def dimensions_png(self, chemin):
        """Lit la largeur et la hauteur dans l'en-tête du fichier PNG."""
        entete = chemin.read_bytes()[:24]
        self.assertEqual(entete[:8], b"\x89PNG\r\n\x1a\n", f"{chemin.name} n'est pas un PNG")
        return struct.unpack(">II", entete[16:24])

    def test_le_manifeste_decrit_une_application_installable(self):
        manifeste = self.lire_manifeste()

        self.assertEqual(manifeste["name"], "Alumni ENC Bessières")
        self.assertEqual(manifeste["start_url"], "/")
        self.assertEqual(manifeste["display"], "standalone")

    def test_les_icones_du_manifeste_existent_a_la_bonne_taille(self):
        tailles = set()
        for icone in self.lire_manifeste()["icons"]:
            with self.subTest(icone=icone["src"]):
                largeur, hauteur = self.dimensions_png(self.statique / icone["src"])

                self.assertEqual(f"{largeur}x{hauteur}", icone["sizes"])
                tailles.add(icone["sizes"])

        # Android exige au moins une icône 192 et une 512.
        self.assertTrue({"192x192", "512x512"} <= tailles)

    def test_l_icone_iphone_fait_180_pixels(self):
        icone = self.statique / "icones" / "apple-touch-icon.png"

        self.assertEqual(self.dimensions_png(icone), (180, 180))

    def test_la_couleur_du_theme_est_le_bordeaux_du_css(self):
        bordeaux = self.bordeaux_du_css()
        reponse = self.client.get(reverse("accueil:index"))

        self.assertEqual(self.lire_manifeste()["theme_color"].lower(), bordeaux)
        self.assertContains(reponse, f'<meta name="theme-color" content="{bordeaux}">')

    def test_le_gabarit_annonce_le_manifeste_et_l_icone_iphone(self):
        reponse = self.client.get(reverse("accueil:index"))

        self.assertContains(reponse, 'rel="manifest"')
        self.assertContains(reponse, "manifest.webmanifest")
        self.assertContains(reponse, 'rel="apple-touch-icon"')


class AccueilEtFicheTests(SimpleTestCase):
    """L'accueil et la fiche d'un membre sont mis en forme par site.css, sans changer leurs
    gabarits (domaines de Marie-Dominique et d'Alex)."""

    def test_site_css_met_en_forme_le_bandeau_de_l_accueil_et_la_fiche(self):
        css = (settings.BASE_DIR / "static" / "css" / "site.css").read_text(encoding="utf-8")

        self.assertIn(".contenu--accueil > h1:first-child + section {", css)
        self.assertIn('section[aria-labelledby="titre-chiffres"] ul {', css)
        self.assertIn(".fiche-membre::before {", css)


class MessagesTests(SimpleTestCase):
    def afficher_la_page(self, *textes, niveau=messages.SUCCESS):
        requete = RequestFactory().get("/")
        requete.user = AnonymousUser()
        # Le stockage des messages, que le middleware de Django installe sur chaque requête.
        requete._messages = CookieStorage(requete)
        for texte in textes:
            messages.add_message(requete, niveau, texte)
        return render_to_string("base.html", request=requete)

    def test_les_messages_s_affichent_dans_le_gabarit(self):
        html = self.afficher_la_page("Vous êtes déconnecté.")

        self.assertIn('<ul class="messages" role="status">', html)
        self.assertIn('<li class="message message--success">Vous êtes déconnecté.</li>', html)

    def test_une_erreur_ne_s_affiche_pas_comme_un_succes(self):
        html = self.afficher_la_page("Mot de passe incorrect.", niveau=messages.ERROR)

        self.assertIn('<li class="message message--error">Mot de passe incorrect.</li>', html)

    def test_sans_message_rien_ne_s_affiche(self):
        html = self.afficher_la_page()

        self.assertNotIn('class="messages"', html)


def page_libre_factice(request, slug):
    """Remplace la vue des pages libres de Marie-Dominique (issue #12) le temps d'un test."""
    return HttpResponse(slug)


class AdressesSansPagesLibres:
    """Les vraies adresses du site, moins celles de l'application « pages_libres ».

    Partir des vraies adresses garde celles des autres applications, par exemple la connexion
    d'Alex (/compte/) : sans elle, la zone membre ne trouverait pas l'adresse de connexion.
    """

    urlpatterns = [
        adresse
        for adresse in adresses_du_site
        if getattr(adresse, "namespace", None) != "pages_libres"
    ]


class AdressesAvecPagesLibres:
    """Les mêmes, plus une application « pages_libres » factice, à la même adresse que la vraie."""

    pages_libres = [path("<slug:slug>/", page_libre_factice, name="detail")]
    urlpatterns = AdressesSansPagesLibres.urlpatterns + [
        path("page/", include((pages_libres, "pages_libres"))),
    ]


class PiedDePageTests(TestCase):
    @override_settings(ROOT_URLCONF=AdressesSansPagesLibres)
    def test_sans_les_pages_libres_le_pied_de_page_reste_a_completer(self):
        reponse = self.client.get(reverse("accueil:index"))

        self.assertContains(reponse, "À COMPLÉTER : liens vers les mentions légales")
        self.assertNotContains(reponse, "liens-du-pied")

    @override_settings(ROOT_URLCONF=AdressesAvecPagesLibres)
    def test_avec_les_pages_libres_le_pied_de_page_affiche_leurs_liens(self):
        reponse = self.client.get(reverse("accueil:index"))

        for lien in PIED_DE_PAGE:
            with self.subTest(page=lien.slug):
                self.assertContains(reponse, f'<a href="/page/{lien.slug}/">{lien.libelle}</a>')
        self.assertNotContains(reponse, "À COMPLÉTER : liens vers les mentions légales")


class BoutonsDesOutilsTests(SimpleTestCase):
    """
    Les boutons d'outils (type="button", comme la barre de l'éditeur d'article) gardent leur
    propre style : seuls les boutons d'envoi prennent celui du bouton principal.
    """

    def test_le_style_du_bouton_principal_ne_vise_que_les_boutons_d_envoi(self):
        css = (settings.BASE_DIR / "static" / "css" / "site.css").read_text(encoding="utf-8")

        selecteurs = re.findall(r"\.contenu form:not\(\.filtres\) button[^,{]*", css)
        self.assertTrue(selecteurs)
        for selecteur in selecteurs:
            with self.subTest(selecteur=selecteur):
                self.assertIn(':not([type="button"])', selecteur)


class PagesDeConnexionTests(TestCase):
    """Le parcours de connexion garde la même allure d'une page à l'autre (#227)."""

    def test_le_bandeau_des_rubriques_epargne_les_titres_de_connexion(self):
        css = (settings.BASE_DIR / "static" / "css" / "site.css").read_text(encoding="utf-8")
        bandeaux = [ligne for ligne in css.splitlines() if "> h1:first-of-type" in ligne]
        self.assertTrue(bandeaux)
        for ligne in bandeaux:
            self.assertIn(":not(.titre-compte)", ligne)

    def test_la_page_de_connexion_porte_le_titre_sans_bandeau(self):
        reponse = self.client.get(reverse("membres:connexion"))
        self.assertContains(reponse, '<h1 class="titre-compte">Connexion</h1>')


class SousMenuTests(TestCase):
    """Mentorat et Coup de main partagent une entrée du menu."""

    def test_l_entree_mentorat_ouvre_un_sous_menu_de_deux_pages(self):
        reponse = self.client.get(reverse("accueil:index"))
        mentorat = next(e for e in reponse.context["menu"] if e["libelle"] == "Mentorat")
        self.assertEqual(
            [(page["libelle"], page["url"]) for page in mentorat["sous"]],
            [
                ("Mentorat", reverse("mentorat:liste")),
                ("Coup de main", reverse("entraide:liste")),
            ],
        )
        self.assertContains(reponse, '<li class="sous-menu">')
        self.assertNotIn("Coup de main", [e["libelle"] for e in reponse.context["menu"]])
        # Le pied de page liste toutes les pages, sans regroupement.
        a_plat = [e["libelle"] for e in reponse.context["menu_a_plat"]]
        self.assertEqual(a_plat.count("Mentorat"), 1)
        self.assertIn("Coup de main", a_plat)

    def test_l_entree_est_active_sur_les_pages_de_son_sous_menu(self):
        Membre = get_user_model()
        membre = Membre.objects.create_user(
            "alice@exemple.test",
            "motdepasse-factice",
            prenom="Alice",
            nom="Test",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        self.client.force_login(membre)
        reponse = self.client.get(reverse("entraide:liste"))
        actives = [e["libelle"] for e in reponse.context["menu"] if e["actif"]]
        self.assertEqual(actives, ["Mentorat"])
