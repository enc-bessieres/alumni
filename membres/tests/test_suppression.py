"""Supprimer son compte (#176). Membres et contenus inventés (règle 1)."""

import uuid

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from blog.models import Article
from datalumni.export_factice import COLONNES
from datalumni.importation import importer
from fil.models import Post
from membres.models import CompteSupprime, Membre
from messagerie.models import Conversation, Message

SUPPRIMER = reverse("membres:supprimer_mon_compte")
MOT_DE_PASSE = "motdepasse-de-test"


def membre(prenom, **champs):
    champs.setdefault("statut_inscription", Membre.StatutInscription.VALIDEE)
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test", MOT_DE_PASSE, prenom=prenom, nom="Test", **champs
    )


class SuppressionTests(TestCase):
    def setUp(self):
        self.lea = membre("Lea")
        self.client.force_login(self.lea)

    def test_la_page_explique_et_demande_le_mot_de_passe(self):
        reponse = self.client.get(SUPPRIMER)
        self.assertContains(reponse, "Ce qui est supprimé")
        self.assertContains(reponse, "Ce qui reste, sans votre nom")
        self.assertContains(reponse, "Votre mot de passe")
        self.assertContains(self.client.get(reverse("membres:parametres")), SUPPRIMER)

    def test_un_mauvais_mot_de_passe_ne_supprime_rien(self):
        reponse = self.client.post(SUPPRIMER, {"preuve": "pas-le-bon"})
        self.assertContains(reponse, "Ce n&#x27;est pas votre mot de passe.")
        self.assertTrue(Membre.objects.filter(pk=self.lea.pk).exists())

    def test_le_compte_disparait_le_membre_est_deconnecte_et_prevenu(self):
        reponse = self.client.post(SUPPRIMER, {"preuve": MOT_DE_PASSE})
        self.assertRedirects(reponse, reverse("accueil:index"))
        self.assertFalse(Membre.objects.filter(email="lea@exemple.test").exists())
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertFalse(self.client.login(email="lea@exemple.test", password=MOT_DE_PASSE))
        self.assertEqual(mail.outbox[0].to, ["lea@exemple.test"])
        self.assertIn("supprimé", mail.outbox[0].subject)

    def test_les_contenus_gardes_n_affichent_plus_son_nom(self):
        bruno = membre("Bruno")
        article = Article.objects.create(
            titre="Mon stage",
            slug="mon-stage",
            contenu="<p>Texte</p>",
            auteur=self.lea,
            statut=Article.Statut.PUBLIE,
        )
        Post.objects.create(auteur=self.lea, texte="Un post")
        conversation = Conversation.objects.create()
        conversation.participants.add(self.lea, bruno)
        Message.objects.create(conversation=conversation, auteur=self.lea, texte="Bonjour Bruno")
        self.client.post(SUPPRIMER, {"preuve": MOT_DE_PASSE})
        self.assertFalse(Post.objects.exists())
        self.client.force_login(bruno)
        page = self.client.get(article.get_absolute_url())
        self.assertContains(page, "Par l'ENC Bessières")
        fil = self.client.get(conversation.get_absolute_url())
        self.assertContains(fil, "Bonjour Bruno")
        self.assertContains(fil, "Compte supprimé")
        self.assertNotContains(fil, "Lea Test")

    def test_sans_mot_de_passe_on_confirme_par_son_adresse(self):
        self.lea.set_unusable_password()
        self.lea.save()
        self.client.force_login(self.lea)
        self.assertContains(self.client.get(SUPPRIMER), "Votre adresse e-mail")
        self.client.post(SUPPRIMER, {"preuve": "autre@exemple.test"})
        self.assertTrue(Membre.objects.filter(pk=self.lea.pk).exists())
        self.client.post(SUPPRIMER, {"preuve": " LEA@exemple.test "})
        self.assertFalse(Membre.objects.filter(pk=self.lea.pk).exists())

    def test_un_compte_du_back_office_ne_se_supprime_pas_d_ici(self):
        self.lea.is_staff = True
        self.lea.save()
        self.assertRedirects(
            self.client.post(SUPPRIMER, {"preuve": MOT_DE_PASSE}), reverse("membres:parametres")
        )
        self.assertTrue(Membre.objects.filter(pk=self.lea.pk).exists())

    def test_un_compte_importe_supprime_n_est_pas_recree_par_l_import(self):
        identifiant = uuid.uuid4()
        Membre.objects.filter(pk=self.lea.pk).update(legacy_id=identifiant)
        self.client.post(SUPPRIMER, {"preuve": MOT_DE_PASSE})
        self.assertTrue(CompteSupprime.objects.filter(legacy_id=identifiant).exists())
        ligne = dict.fromkeys(COLONNES, "")
        ligne.update(
            user_id=str(identifiant), email="lea@exemple.test", first_name="Lea", last_name="Test"
        )
        importer([ligne])
        self.assertFalse(Membre.objects.filter(legacy_id=identifiant).exists())
        # Sans la liste, la même ligne recrée bien le compte : le test ne passe pas par hasard.
        CompteSupprime.objects.all().delete()
        importer([ligne])
        self.assertTrue(Membre.objects.filter(legacy_id=identifiant).exists())
