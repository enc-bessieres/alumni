"""Les groupes. Membres et groupes inventés (règle 1)."""

from io import StringIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.shortcuts import resolve_url
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from fil.models import Post
from notifications.models import Notification
from referentiels.models import Diplome, Formation

from .admin import valider
from .exemples import creer_exemples
from .models import Adhesion, Depart, Groupe
from .promos import groupe_de_promo, inscrire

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


class GroupesDePromoTests(TestCase):
    def setUp(self):
        self.sio = Diplome.objects.get(nom="BTS SIO")
        self.alice, self.bruno, self.chloe = membre("Alice"), membre("Bruno"), membre("Chloe")
        for ancien in (self.alice, self.bruno):
            Formation.objects.create(membre=ancien, diplome=self.sio, promo=2024)
        Formation.objects.create(membre=self.chloe, diplome=self.sio, promo=2019)
        # Une promo inconnue (import Datalumni) ne donne aucun groupe.
        Formation.objects.create(membre=self.chloe, diplome=Diplome.objects.get(nom="BTS CG"))

    def test_chaque_membre_est_inscrit_dans_le_groupe_de_sa_promo(self):
        self.assertEqual(inscrire(), 3)
        self.assertEqual(inscrire(), 0)  # rejouable
        promo = Groupe.objects.get(diplome=self.sio, promo=2024)
        self.assertEqual(
            (promo.nom, promo.slug, promo.sigle, promo.statut),
            ("BTS SIO · Promo 2024", "bts-sio-promo-2024", "24", Groupe.Statut.VALIDE),
        )
        self.assertEqual(promo.adhesions.count(), 2)
        self.assertEqual(Groupe.objects.count(), 2)

    def test_celui_qui_s_est_retire_de_l_annuaire_n_est_pas_inscrit_d_office(self):
        self.bruno.visible_dans_annuaire = False
        self.bruno.save()
        inscrire()
        self.assertFalse(Adhesion.objects.filter(membre=self.bruno).exists())

    def test_la_liste_inscrit_le_membre_et_ne_montre_que_sa_promo(self):
        inscrire([self.chloe.pk])
        self.client.force_login(self.alice)
        reponse = self.client.get(LISTE)
        self.assertContains(reponse, "BTS SIO · Promo 2024")
        self.assertContains(reponse, "Ma promo")
        self.assertNotContains(reponse, "Promo 2019")
        self.assertContains(self.client.get(LISTE, {"q": "2019"}), "Promo 2019")

    def test_quitter_sa_promo_est_respecte_jusqu_a_ce_qu_on_y_revienne(self):
        inscrire()
        promo = Groupe.objects.get(promo=2024)
        self.client.force_login(self.alice)
        self.client.post(reverse("groupes:quitter", args=[promo.slug]))
        self.assertEqual(inscrire(), 0)
        self.client.get(LISTE)
        self.assertFalse(promo.adhesions.filter(membre=self.alice).exists())
        self.client.post(reverse("groupes:rejoindre", args=[promo.slug]))
        self.assertFalse(Depart.objects.exists())
        self.assertTrue(promo.adhesions.filter(membre=self.alice).exists())


class ClassesDesEnseignantsTests(TestCase):
    """Un enseignant choisit les promos qu'il a suivies ; il n'est inscrit nulle part d'office."""

    def setUp(self):
        self.sio = Diplome.objects.get(nom="BTS SIO")
        self.promos = {annee: groupe_de_promo(self.sio, annee) for annee in (2022, 2023, 2024)}
        self.prof = membre("Paul")
        self.prof.categorie = self.prof.Categorie.ENSEIGNANT
        self.prof.save()
        self.client.force_login(self.prof)
        self.adresse = reverse("groupes:mes_classes")

    def test_un_enseignant_rejoint_les_promos_d_un_diplome_entre_deux_annees(self):
        self.assertContains(self.client.get(reverse("groupes:liste")), "Rejoindre ces promos")
        # 2021 n'existe pas : seules les promos qui ont des membres sont rejointes.
        self.client.post(self.adresse, {"diplome": self.sio.pk, "debut": 2021, "fin": 2023})
        rejointes = Adhesion.objects.filter(membre=self.prof).values_list(
            "groupe__promo", flat=True
        )
        self.assertEqual(sorted(rejointes), [2022, 2023])
        # Il quitte une promo, puis la retrouve en la redemandant.
        self.client.post(reverse("groupes:quitter", args=[self.promos[2022].slug]))
        self.client.post(self.adresse, {"diplome": self.sio.pk, "debut": 2022})
        self.assertEqual(Adhesion.objects.filter(membre=self.prof).count(), 2)
        self.assertFalse(Depart.objects.filter(membre=self.prof).exists())

    def test_un_ancien_n_a_pas_ce_formulaire(self):
        self.client.force_login(membre("Alice"))
        self.assertNotContains(self.client.get(reverse("groupes:liste")), "Rejoindre ces promos")
        reponse = self.client.post(self.adresse, {"diplome": self.sio.pk, "debut": 2022})
        self.assertEqual(reponse.status_code, 403)


class AnniversairesDePromoTests(TestCase):
    def setUp(self):
        annee = timezone.localdate().year
        sio = Diplome.objects.get(nom="BTS SIO")
        self.alice = membre("Alice")
        self.dix_ans = groupe_de_promo(sio, annee - 10)
        self.trois_ans = groupe_de_promo(sio, annee - 3)
        for groupe in (self.dix_ans, self.trois_ans):
            Adhesion.objects.create(groupe=groupe, membre=self.alice)
        self.client.force_login(self.alice)

    def annoncer(self, *options):
        sortie = StringIO()
        call_command("annoncer_anniversaires_de_promo", *options, stdout=sortie)
        return sortie.getvalue()

    def test_le_groupe_affiche_le_bandeau_l_annee_de_ses_dix_ans(self):
        self.assertEqual((self.dix_ans.anniversaire, self.trois_ans.anniversaire), (10, None))
        page = self.client.get(self.dix_ans.get_absolute_url())
        self.assertContains(page, "fête ses 10 ans cette année")
        self.assertContains(page, reverse("evenements:proposer"))
        self.assertNotContains(self.client.get(self.trois_ans.get_absolute_url()), "fête ses")

    def test_les_membres_sont_prevenus_une_seule_fois(self):
        self.assertIn("1 groupe(s) à prévenir", self.annoncer("--essai"))
        self.assertFalse(Notification.objects.exists())
        self.assertIn("1 groupe(s) prévenu(s), 1 notification(s)", self.annoncer())
        notification = Notification.objects.get(destinataire=self.alice)
        self.assertIn("fête ses 10 ans", notification.texte)
        self.assertEqual(notification.lien, self.dix_ans.get_absolute_url())
        self.assertIn("0 groupe(s) prévenu(s)", self.annoncer())
        self.assertEqual(Notification.objects.count(), 1)
