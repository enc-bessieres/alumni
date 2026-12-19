"""Les groupes. Membres et groupes inventés (règle 1)."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.shortcuts import resolve_url
from django.test import TestCase
from django.urls import reverse

from fil.models import Post
from notifications.models import Notification

from .admin import valider
from .exemples import creer_exemples
from .models import Adhesion, Groupe

LISTE = reverse("groupes:liste")
CREER = reverse("groupes:creer")


def membre(prenom):
    Membre = get_user_model()
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test",
        "motdepasse-factice",
        prenom=prenom,
        nom="Test",
        statut_inscription=Membre.StatutInscription.VALIDEE,
    )


class GroupesTests(TestCase):
    def setUp(self):
        self.alice, self.bruno = membre("Alice"), membre("Bruno")
        self.groupe = Groupe.objects.create(
            nom="Anciens de Lyon",
            description="Pour se retrouver.",
            createur=self.alice,
            statut=Groupe.Statut.VALIDE,
        )
        Adhesion.objects.create(groupe=self.groupe, membre=self.alice, animateur=True)
        self.page = self.groupe.get_absolute_url()
        self.post = Post.objects.create(
            auteur=self.alice, groupe=self.groupe, texte="Apéro jeudi à Bellecour"
        )
        self.client.force_login(self.bruno)

    def adresse(self, nom):
        return reverse(f"groupes:{nom}", args=[self.groupe.slug])

    def test_un_visiteur_est_renvoye_vers_la_connexion(self):
        self.client.logout()
        connexion = resolve_url(settings.LOGIN_URL)
        for adresse in (LISTE, CREER, self.page):
            self.assertRedirects(
                self.client.get(adresse),
                f"{connexion}?next={adresse}",
                fetch_redirect_response=False,
            )

    def test_un_groupe_propose_attend_la_validation_puis_apparait(self):
        reponse = self.client.post(
            CREER, {"nom": "Promo SIO 2024", "description": "La promo.", "couleur": "bleu"}
        )
        self.assertRedirects(reponse, LISTE)
        promo = Groupe.objects.get(nom="Promo SIO 2024")
        self.assertEqual((promo.statut, promo.slug), (Groupe.Statut.EN_ATTENTE, "promo-sio-2024"))
        self.assertTrue(promo.adhesions.get(membre=self.bruno).animateur)
        # Son créateur voit que la demande attend ; personne ne voit encore le groupe.
        self.assertContains(self.client.get(LISTE), "attend la validation")
        self.assertEqual(self.client.get(promo.get_absolute_url()).status_code, 404)
        self.client.force_login(self.alice)
        self.assertNotContains(self.client.get(LISTE), "Promo SIO 2024")
        # La validation dans le back-office le rend visible et prévient son créateur.
        valider(None, None, Groupe.objects.filter(pk=promo.pk))
        self.assertContains(self.client.get(LISTE), "Promo SIO 2024")
        self.assertTrue(
            Notification.objects.filter(destinataire=self.bruno, texte__contains="validé").exists()
        )

    def test_la_liste_montre_les_groupes_et_filtre_les_miens(self):
        reponse = self.client.get(LISTE)
        self.assertContains(reponse, "Anciens de Lyon")
        self.assertContains(reponse, "1 membre<")
        self.assertContains(reponse, f'href="{LISTE}" aria-current="page"')
        self.assertNotContains(reponse, "{#")
        self.assertNotContains(self.client.get(LISTE, {"vue": "mes-groupes"}), "Anciens de Lyon")
        self.assertNotContains(self.client.get(LISTE, {"q": "Marseille"}), "Anciens de Lyon")
        self.assertContains(self.client.get(LISTE, {"q": "lyon"}), "Anciens de Lyon")

    def test_rejoindre_puis_quitter_le_groupe(self):
        self.assertRedirects(self.client.post(self.adresse("rejoindre")), self.page)
        self.client.post(self.adresse("rejoindre"))
        self.assertEqual(self.groupe.adhesions.count(), 2)
        notification = Notification.objects.get(destinataire=self.alice)
        self.assertIn("Bruno Test a rejoint", notification.texte)
        self.assertContains(self.client.get(self.page), "Quitter le groupe")
        self.client.post(self.adresse("quitter"))
        self.assertFalse(self.groupe.adhesions.filter(membre=self.bruno).exists())

    def test_les_posts_du_groupe_sont_reserves_a_ses_membres(self):
        page = self.client.get(self.page)
        self.assertContains(page, "réservés à ses membres")
        self.assertNotContains(page, "Apéro jeudi")
        self.assertNotContains(self.client.get(reverse("fil:fil")), "Apéro jeudi")
        # Ni lecture, ni J'aime, ni commentaire, ni signalement, ni publication par le numéro.
        for nom in ("detail", "aimer", "commenter"):
            adresse = reverse(f"fil:{nom}", args=[self.post.pk])
            appel = self.client.get if nom == "detail" else self.client.post
            self.assertEqual(appel(adresse, {"texte": "Coucou"}).status_code, 404, nom)
        signaler = reverse("fil:signaler", args=["post", self.post.pk])
        self.assertEqual(self.client.post(signaler).status_code, 404)
        self.assertEqual(self.client.post(self.adresse("publier"), {"texte": "x"}).status_code, 404)
        self.assertEqual(Post.objects.count(), 1)

    def test_un_membre_du_groupe_lit_ecrit_et_retrouve_les_posts_dans_son_fil(self):
        self.client.post(self.adresse("rejoindre"))
        self.assertContains(self.client.get(self.page), "Apéro jeudi")
        reponse = self.client.post(self.adresse("publier"), {"texte": "Je viens !"})
        self.assertRedirects(reponse, self.page)
        self.assertEqual(Post.objects.get(texte="Je viens !").groupe, self.groupe)
        # Dans le fil général, le post porte le nom de son groupe.
        fil = self.client.get(reverse("fil:fil"))
        self.assertContains(fil, "Apéro jeudi")
        self.assertContains(fil, f'href="{self.page}">Anciens de Lyon</a>')
        self.assertEqual(
            self.client.get(reverse("fil:detail", args=[self.post.pk])).status_code, 200
        )
        # Supprimer son post ramène au groupe.
        mien = Post.objects.get(texte="Je viens !")
        suppression = self.client.post(reverse("fil:supprimer", args=[mien.pk]))
        self.assertRedirects(suppression, self.page)

    def test_les_exemples_se_rejouent(self):
        faux = get_user_model().objects.all()
        self.assertEqual(creer_exemples(faux), creer_exemples(faux))
        exemples = Groupe.objects.filter(nom__endswith="(exemple)")
        self.assertEqual(exemples.count(), 4)
        self.assertTrue(Adhesion.objects.filter(groupe__in=exemples).exists())
