"""La recherche dans tout le site. Membres, entreprises et groupes inventés (règle 1)."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.shortcuts import resolve_url
from django.test import TestCase
from django.urls import reverse

from blog.models import Article
from groupes.models import Groupe
from membres.models import Experience

RECHERCHE = reverse("recherche:recherche")
ACCUEIL = reverse("accueil:index")


def membre(prenom, nom="Test", **champs):
    Membre = get_user_model()
    return Membre.objects.create_user(
        f"{nom.lower()}@exemple.test",
        "motdepasse-factice",
        prenom=prenom,
        nom=nom,
        statut_inscription=Membre.StatutInscription.VALIDEE,
        **champs,
    )


class RechercheTests(TestCase):
    def setUp(self):
        self.alice = membre("Alice")
        self.helene = membre("Hélène", nom="Fictif")
        self.cachee = membre("Helena", nom="Retiree", visible_dans_annuaire=False)
        Experience.objects.create(
            membre=self.alice, intitule="Comptable", organisation="Hélios Exemple", debut=2022
        )
        Groupe.objects.create(nom="Club Hélium", slug="club-helium", statut=Groupe.Statut.VALIDE)
        Groupe.objects.create(nom="Hélices", slug="helices", statut=Groupe.Statut.EN_ATTENTE)
        Article.objects.create(titre="Hello les anciens", slug="hello", statut="publie")
        Article.objects.create(titre="Hello brouillon", slug="hello-2")
        self.client.force_login(self.alice)

    def trouve(self, q):
        reponse = self.client.get(RECHERCHE, {"q": q})
        return {r["sorte"]: r["reponses"] for r in reponse.context["rubriques"]}

    def test_un_visiteur_est_renvoye_vers_la_connexion(self):
        self.client.logout()
        attendue = f"{resolve_url(settings.LOGIN_URL)}?next={RECHERCHE}"
        self.assertRedirects(self.client.get(RECHERCHE), attendue, fetch_redirect_response=False)
        self.assertNotContains(self.client.get(ACCUEIL), "recherche-globale")

    def test_un_mot_cherche_dans_toutes_les_rubriques_sans_les_accents(self):
        trouve = self.trouve("hel")
        # La membre retirée de l'annuaire, le groupe en attente et le brouillon restent cachés.
        # Alice est trouvée par son entreprise, comme dans l'annuaire.
        self.assertEqual(trouve["membres"], [self.helene, self.alice])
        self.assertEqual([e["slug"] for e in trouve["entreprises"]], ["helios-exemple"])
        self.assertEqual([g.nom for g in trouve["groupes"]], ["Club Hélium"])
        self.assertEqual([a.titre for a in trouve["blog"]], ["Hello les anciens"])
        reponse = self.client.get(RECHERCHE, {"q": "hel"})
        self.assertContains(reponse, "5 réponses pour « hel »")
        self.assertNotContains(reponse, "{#")

    def test_une_lettre_seule_ou_un_mot_inconnu_ne_trouve_rien(self):
        self.assertEqual(self.trouve("h"), {})
        self.assertContains(self.client.get(RECHERCHE, {"q": "zzzz"}), "Rien ne correspond")

    def test_le_champ_est_dans_l_en_tete_de_chaque_page(self):
        reponse = self.client.get(ACCUEIL)
        self.assertContains(reponse, f'action="{RECHERCHE}" role="search"')
        # L'accueil d'un membre n'affiche plus les chiffres du réseau, faits pour un visiteur.
        self.assertNotContains(reponse, "Le réseau en chiffres")
        self.client.logout()
        self.assertContains(self.client.get(ACCUEIL), "Le réseau en chiffres")
