from datetime import timedelta
from smtplib import SMTPException
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from referentiels.models import TypeDeContrat

from .models import Candidature, Offre


class CandidatureTests(TestCase):
    def setUp(self):
        self.auteur = self.creer_membre("auteur@example.org")
        self.candidat = self.creer_membre("candidat@example.org")
        self.contrat = TypeDeContrat.objects.create(nom="Contrat de candidature")
        self.offre = self.creer_offre("Offre ouverte")
        self.client.force_login(self.candidat)

    def creer_membre(self, email):
        Membre = get_user_model()
        return Membre.objects.create_user(
            email=email,
            password="mot-de-passe-de-test",
            prenom="Test",
            nom="Membre",
            categorie=Membre.Categorie.ALUMNI,
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )

    def creer_offre(self, titre, **champs):
        return Offre.objects.create(
            titre=titre,
            organisation="Entreprise de test",
            type_de_contrat=self.contrat,
            lieu="Paris",
            description="<p>Description</p>",
            email_contact="recrutement@example.org",
            **{"auteur": self.auteur, "statut": Offre.Statut.PUBLIEE, **champs},
        )

    def postuler(self, offre=None, message="Je suis très intéressée par ce poste."):
        url = reverse("offres:postuler", args=[(offre or self.offre).pk])
        return self.client.post(url, {"message": message})

    def test_un_visiteur_est_renvoye_vers_la_connexion(self):
        self.client.logout()
        for url in [
            reverse("offres:postuler", args=[self.offre.pk]),
            reverse("offres:mes_candidatures"),
        ]:
            self.assertEqual(self.client.get(url).status_code, 302)

    def test_la_page_de_l_offre_propose_de_postuler(self):
        reponse = self.client.get(reverse("offres:detail", args=[self.offre.pk]))
        self.assertContains(reponse, reverse("offres:postuler", args=[self.offre.pk]))

    def test_postuler_deux_fois_ne_cree_qu_une_candidature(self):
        self.assertRedirects(self.postuler(), reverse("offres:mes_candidatures"))
        self.assertRedirects(self.postuler(), reverse("offres:mes_candidatures"))
        self.assertEqual(Candidature.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_la_base_refuse_une_deuxieme_candidature(self):
        Candidature.objects.create(offre=self.offre, membre=self.candidat, message="A")
        with self.assertRaises(IntegrityError):
            Candidature.objects.create(offre=self.offre, membre=self.candidat, message="B")

    def test_on_ne_postule_pas_a_une_offre_expiree_pourvue_ou_en_attente(self):
        hier = timezone.localdate() - timedelta(days=1)
        fermees = [
            self.creer_offre("Expirée", date_limite=hier),
            self.creer_offre("Pourvue", statut=Offre.Statut.POURVUE),
            self.creer_offre("En attente", statut=Offre.Statut.EN_ATTENTE),
        ]
        for offre in fermees:
            self.assertEqual(self.postuler(offre).status_code, 404)
        self.assertFalse(Candidature.objects.exists())
        self.assertEqual(mail.outbox, [])

    def test_on_postule_encore_le_jour_de_la_date_limite(self):
        offre = self.creer_offre("Dernier jour", date_limite=timezone.localdate())
        self.postuler(offre)
        self.assertTrue(Candidature.objects.filter(offre=offre).exists())

    def test_l_email_part_vers_le_contact_avec_l_adresse_du_candidat_en_reponse(self):
        self.postuler()
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, ["recrutement@example.org"])
        self.assertEqual(email.reply_to, ["candidat@example.org"])
        self.assertIn("Je suis très intéressée par ce poste.", email.body)
        self.assertEqual(email.subject, "Candidature à votre offre « Offre ouverte »")

    def test_un_message_vide_n_envoie_rien(self):
        self.assertEqual(self.postuler(message="").status_code, 200)
        self.assertFalse(Candidature.objects.exists())
        self.assertEqual(mail.outbox, [])

    def test_si_l_email_echoue_la_candidature_n_est_pas_gardee(self):
        panne = patch(
            "offres.candidatures.EmailMessage.send", side_effect=SMTPException("en panne")
        )
        with panne, self.assertLogs("offres.vues_candidatures", level="ERROR"):
            self.assertContains(self.postuler(), "envoi a échoué")
        self.assertFalse(Candidature.objects.exists())

    def test_chacun_voit_ses_candidatures_et_celles_recues_sur_ses_offres(self):
        self.postuler()
        offre_voisine = self.creer_offre(
            "Offre du voisin", auteur=self.creer_membre("v@example.org")
        )
        Candidature.objects.create(offre=offre_voisine, membre=self.auteur, message="Secret")

        # Le candidat voit sa candidature envoyée, pas celle des autres.
        reponse = self.client.get(reverse("offres:mes_candidatures"))
        self.assertContains(reponse, "Offre ouverte")
        self.assertNotContains(reponse, "Offre du voisin")

        # L'auteur voit la candidature reçue sur son offre, avec le message.
        self.client.force_login(self.auteur)
        reponse = self.client.get(reverse("offres:mes_candidatures"))
        self.assertContains(reponse, "Je suis très intéressée par ce poste.")
        self.assertContains(reponse, "candidat@example.org")

        # Un autre membre ne voit aucune des deux.
        self.client.force_login(self.creer_membre("curieux@example.org"))
        reponse = self.client.get(reverse("offres:mes_candidatures"))
        self.assertNotContains(reponse, "Je suis très intéressée")
        self.assertNotContains(reponse, "Secret")
