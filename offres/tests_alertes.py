"""Les alertes d'offres. Membres et offres inventés (règle 1)."""

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import RequestFactory, TestCase
from django.urls import reverse

from notifications.models import Notification
from referentiels.models import TypeDeContrat

from .models import Alerte, Offre
from .validation import publier_offre

ALERTES = reverse("offres:alertes")


def membre(prenom, **champs):
    Membre = get_user_model()
    champs.setdefault("statut_inscription", Membre.StatutInscription.VALIDEE)
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test", "motdepasse-factice", prenom=prenom, nom="Test", **champs
    )


class AlertesTests(TestCase):
    def setUp(self):
        self.stage = TypeDeContrat.objects.create(nom="Stage factice")
        self.cdi = TypeDeContrat.objects.create(nom="CDI factice")
        self.alice, self.bruno, self.auteur = membre("Alice"), membre("Bruno"), membre("Chloe")
        self.client.force_login(self.alice)

    def offre(self, **champs):
        champs.setdefault("type_de_contrat", self.stage)
        return Offre.objects.create(
            titre="Développeur web",
            organisation="Exemple SA",
            lieu="Paris",
            description="<p>Texte</p>",
            email_contact="contact@exemple.test",
            auteur=self.auteur,
            **champs,
        )

    def publier(self, offre):
        requete = RequestFactory().get("/")
        requete.user = self.auteur
        return publier_offre(requete, offre)

    def test_un_membre_cree_puis_supprime_une_alerte(self):
        # Le lien de la liste préremplit le formulaire avec la recherche en cours.
        liste = self.client.get(reverse("offres:liste"), {"q": "developpeur"})
        self.assertContains(liste, f"{ALERTES}?q=developpeur")
        self.assertContains(self.client.get(ALERTES, {"q": "developpeur"}), 'value="developpeur"')
        self.client.post(ALERTES, {"q": "developpeur", "contrat": self.stage.pk, "lieu": ""})
        alerte = Alerte.objects.get()
        self.assertEqual(
            (alerte.membre, alerte.resume), (self.alice, "developpeur · Stage factice")
        )
        # Un autre membre ne peut pas la supprimer.
        self.client.force_login(self.bruno)
        supprimer = reverse("offres:supprimer_alerte", args=[alerte.pk])
        self.assertEqual(self.client.post(supprimer).status_code, 404)
        self.client.force_login(self.alice)
        self.client.post(supprimer)
        self.assertFalse(Alerte.objects.exists())

    def test_la_publication_previent_les_membres_dont_l_alerte_repond(self):
        Alerte.objects.create(membre=self.alice, q="developpeur", lieu="paris")
        Alerte.objects.create(membre=self.alice)  # toutes les offres : un seul message quand même
        Alerte.objects.create(membre=self.bruno, contrat=self.cdi)  # ne répond pas
        Alerte.objects.create(membre=self.auteur)  # l'auteur n'est pas prévenu de son offre
        offre = self.offre()
        mail.outbox.clear()
        self.publier(offre)
        alertes = [m for m in mail.outbox if m.subject.startswith("Nouvelle offre")]
        self.assertEqual([m.to for m in alertes], [[self.alice.email]])
        self.assertIn(reverse("offres:detail", args=[offre.pk]), alertes[0].body)
        self.assertEqual(Notification.objects.filter(destinataire=self.alice).count(), 1)
        self.assertFalse(Notification.objects.filter(destinataire=self.bruno).exists())

    def test_dix_alertes_au_plus(self):
        for _ in range(10):
            Alerte.objects.create(membre=self.alice)
        reponse = self.client.post(ALERTES, {"q": "une de trop"}, follow=True)
        self.assertEqual(Alerte.objects.count(), 10)
        self.assertContains(reponse, "Vous avez déjà 10 alertes.")
