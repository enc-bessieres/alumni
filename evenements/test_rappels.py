from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from notifications.models import Notification

from .models import Evenement, Inscription


def evenement(titre, dans, **champs):
    return Evenement.objects.create(
        titre=titre,
        slug=slugify(titre),
        description="<p>Événement factice.</p>",
        date_debut=timezone.now() + dans,
        lieu="Paris",
        publie=True,
        **champs,
    )


class RappelsTests(TestCase):
    def setUp(self):
        self.alice = get_user_model().objects.create_user(
            "alice@exemple.test", "motdepasse-factice", prenom="Alice", nom="Test"
        )
        self.demain = evenement("Soirée réseau", timedelta(hours=20))
        Inscription.objects.create(evenement=self.demain, membre=self.alice)

    def rappeler(self, *options):
        sortie = StringIO()
        call_command("rappeler_evenements", *options, stdout=sortie)
        return sortie.getvalue()

    def test_l_inscrit_est_rappele_la_veille_par_e_mail_et_par_la_cloche(self):
        self.assertIn("1 rappel(s) envoyé(s)", self.rappeler())
        courrier = mail.outbox[0]
        self.assertEqual(courrier.to, ["alice@exemple.test"])
        self.assertIn("Rappel : Soirée réseau", courrier.subject)
        self.assertIn("Lieu : Paris", courrier.body)
        self.assertIn(reverse("evenements:detail", args=[self.demain.slug]), courrier.body)
        notification = Notification.objects.get(destinataire=self.alice)
        self.assertIn("Soirée réseau", notification.texte)

    def test_un_inscrit_n_est_rappele_qu_une_fois(self):
        self.rappeler()
        self.assertIn("0 rappel(s) envoyé(s)", self.rappeler())
        self.assertEqual(len(mail.outbox), 1)

    def test_seuls_les_evenements_publies_des_24_heures_sont_rappeles(self):
        for titre, dans, champs in [
            ("Dans une semaine", timedelta(days=7), {}),
            ("Déjà commencé", timedelta(hours=-1), {}),
            ("Pas publié", timedelta(hours=5), {"publie": False}),
        ]:
            autre = evenement(titre, dans)
            Evenement.objects.filter(pk=autre.pk).update(**champs)
            Inscription.objects.create(evenement=autre, membre=self.alice)
        self.rappeler()
        self.assertEqual([c.subject.split(",")[0] for c in mail.outbox], ["Rappel : Soirée réseau"])

    def test_l_essai_compte_sans_envoyer(self):
        self.assertIn("1 rappel(s) à envoyer", self.rappeler("--essai"))
        self.assertEqual(len(mail.outbox), 0)
        self.assertIsNone(Inscription.objects.get().rappel_envoye_le)
