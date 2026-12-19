"""Le résumé de la semaine par e-mail. Membres et contenus inventés (règle 1)."""

from datetime import timedelta
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from blog.models import Article
from membres.models import Membre
from messagerie.models import Conversation, Message


def membre(prenom, **champs):
    champs.setdefault("statut_inscription", Membre.StatutInscription.VALIDEE)
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test", "motdepasse-factice", prenom=prenom, nom="Test", **champs
    )


def envoyer(*arguments):
    sortie = StringIO()
    call_command("envoyer_resume_hebdo", *arguments, stdout=sortie)
    return sortie.getvalue()


@override_settings(ADRESSE_DU_SITE="https://alumni.exemple.test")
class ResumeHebdoTests(TestCase):
    def setUp(self):
        self.alice = membre("Alice")
        self.article = Article.objects.create(
            titre="Soirée des anciens",
            slug="soiree-des-anciens",
            contenu="<p>Texte</p>",
            statut=Article.Statut.PUBLIE,
            publie_le=timezone.now() - timedelta(days=2),
        )

    def test_le_resume_part_avec_les_nouveautes_et_des_liens_complets(self):
        self.assertIn("1 résumé(s) envoyé(s)", envoyer())
        courriel = mail.outbox[0]
        self.assertEqual(courriel.to, [self.alice.email])
        self.assertIn("Bonjour Alice,", courriel.body)
        self.assertIn("- Soirée des anciens", courriel.body)
        self.assertIn(
            f"https://alumni.exemple.test{self.article.get_absolute_url()}", courriel.body
        )
        self.assertIn(reverse("membres:parametres") + "#e-mails", courriel.body)
        self.assertNotIn("POUR VOUS", courriel.body)

    def test_pas_deux_resumes_la_meme_semaine(self):
        envoyer()
        self.assertIn("0 résumé(s)", envoyer())
        self.assertEqual(len(mail.outbox), 1)
        Membre.objects.update(resume_envoye_le=timezone.now() - timedelta(days=7))
        envoyer()
        self.assertEqual(len(mail.outbox), 2)

    def test_seuls_les_membres_valides_actifs_et_abonnes_le_recoivent(self):
        membre("Refus", statut_inscription=Membre.StatutInscription.REFUSEE)
        membre("Jamais", compte_active=False)
        membre("Stop", resume_hebdo=False)
        envoyer()
        self.assertEqual([c.to for c in mail.outbox], [[self.alice.email]])

    def test_sans_nouveaute_rien_ne_part_sauf_a_qui_a_un_message_non_lu(self):
        self.article.delete()
        bruno = membre("Bruno")
        conversation = Conversation.objects.create()
        conversation.participants.add(self.alice, bruno)
        Message.objects.create(conversation=conversation, auteur=bruno, texte="Bonjour")
        envoyer()
        self.assertEqual([c.to for c in mail.outbox], [[self.alice.email]])
        self.assertIn("1 conversation non lue", mail.outbox[0].body)

    def test_le_maximum_etale_l_envoi_et_l_essai_n_envoie_rien(self):
        membre("Bruno")
        self.assertIn("2 résumé(s) à envoyer", envoyer("--essai"))
        self.assertEqual(len(mail.outbox), 0)
        envoyer("--maximum", "1")
        self.assertEqual(len(mail.outbox), 1)
        envoyer("--maximum", "1")
        self.assertEqual(
            {c.to[0] for c in mail.outbox}, {"alice@exemple.test", "bruno@exemple.test"}
        )

    def test_le_membre_arrete_le_resume_dans_ses_parametres(self):
        self.client.force_login(self.alice)
        page = self.client.get(reverse("membres:parametres"))
        self.assertContains(page, "Recevoir le résumé de la semaine par e-mail")
        self.client.post(reverse("membres:parametres"), {"visible_dans_annuaire": "on"})
        self.alice.refresh_from_db()
        self.assertFalse(self.alice.resume_hebdo)
