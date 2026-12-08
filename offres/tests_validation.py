from smtplib import SMTPException
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from referentiels.models import TypeDeContrat

from .models import Offre


class OffreValidationTests(TestCase):
    def setUp(self):
        self.auteur = self.creer_membre("auteur@example.org")
        self.validateur = self.creer_membre("validateur@example.org", is_staff=True)
        self.donner(self.validateur, "view_offre", "change_offre", "valider_offre")
        self.contrat = TypeDeContrat.objects.create(nom="Contrat de validation")
        self.offre = self.creer_offre("L'offre à valider")
        self.client.force_login(self.validateur)
        self.url = reverse("admin:offres_offre_changelist")

    def creer_membre(self, email, **champs):
        Membre = get_user_model()
        return Membre.objects.create_user(
            email=email,
            password="mot-de-passe-de-test",
            prenom="Test",
            nom="Membre",
            categorie=Membre.Categorie.ALUMNI,
            statut_inscription=Membre.StatutInscription.VALIDEE,
            **champs,
        )

    def donner(self, membre, *codes):
        membre.user_permissions.set(
            Permission.objects.filter(content_type__app_label="offres", codename__in=codes)
        )

    def creer_offre(self, titre, **champs):
        return Offre.objects.create(
            titre=titre,
            organisation="Entreprise de test",
            type_de_contrat=self.contrat,
            lieu="Paris",
            description="<p>Description</p>",
            email_contact="contact@example.org",
            **{"auteur": self.auteur, **champs},
        )

    def lancer(self, action, *offres):
        choisies = [offre.pk for offre in offres or [self.offre]]
        donnees = {"action": action, "_selected_action": choisies}
        return self.client.post(self.url, donnees, follow=True)

    def verifier_statut(self, statut):
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.statut, statut)

    def test_avec_la_permission_les_actions_sont_proposees(self):
        reponse = self.client.get(self.url)
        self.assertContains(reponse, 'value="publier"')
        self.assertContains(reponse, 'value="refuser"')

    def test_sans_la_permission_les_actions_ne_sont_ni_proposees_ni_possibles(self):
        simple = self.creer_membre("simple@example.org", is_staff=True)
        self.donner(simple, "view_offre", "change_offre")
        self.client.force_login(simple)
        reponse = self.client.get(self.url)
        for action in ["publier", "refuser"]:
            self.assertNotContains(reponse, f'value="{action}"')
            self.lancer(action)  # requête envoyée à la main
        self.verifier_statut(Offre.Statut.EN_ATTENTE)
        self.assertEqual(mail.outbox, [])

    def test_le_statut_ne_se_change_pas_dans_la_fiche(self):
        reponse = self.client.get(reverse("admin:offres_offre_change", args=[self.offre.pk]))
        self.assertNotIn("statut", reponse.context["adminform"].form.fields)

    def test_publier_fait_apparaitre_l_offre_dans_la_liste_publique(self):
        self.offre.titre = "Offre visible"
        self.offre.save()
        self.assertNotContains(self.client.get(reverse("offres:liste")), "Offre visible")
        self.lancer("publier")
        self.assertContains(self.client.get(reverse("offres:liste")), "Offre visible")

    def test_publier_envoie_un_seul_email_a_l_auteur(self):
        self.lancer("publier")
        self.lancer("publier")  # déjà publiée : ignorée
        self.verifier_statut(Offre.Statut.PUBLIEE)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["auteur@example.org"])
        # L'apostrophe du titre ne devient pas « &#x27; ».
        self.assertEqual(mail.outbox[0].subject, "Votre offre « L'offre à valider » est publiée")
        self.assertIn(reverse("offres:detail", args=[self.offre.pk]), mail.outbox[0].body)

    def test_refuser_envoie_un_seul_email_a_l_auteur(self):
        self.lancer("refuser")
        self.lancer("refuser")
        self.verifier_statut(Offre.Statut.REFUSEE)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["auteur@example.org"])
        self.assertIn("n'a pas été retenue", mail.outbox[0].body)

    def test_une_offre_pourvue_ne_change_plus(self):
        Offre.objects.update(statut=Offre.Statut.POURVUE)
        self.lancer("publier")
        self.lancer("refuser")
        self.verifier_statut(Offre.Statut.POURVUE)
        self.assertEqual(mail.outbox, [])

    def test_chaque_auteur_recoit_son_email(self):
        autre = self.creer_membre("autre@example.org")
        self.lancer("publier", self.offre, self.creer_offre("Deuxième offre", auteur=autre))
        destinataires = sorted(message.to[0] for message in mail.outbox)
        self.assertEqual(destinataires, ["auteur@example.org", "autre@example.org"])

    def test_une_offre_sans_auteur_est_publiee_sans_email(self):
        Offre.objects.update(auteur=None)
        self.assertContains(self.lancer("publier"), "non prévenu")
        self.verifier_statut(Offre.Statut.PUBLIEE)
        self.assertEqual(mail.outbox, [])

    def test_un_email_en_panne_n_annule_pas_la_decision(self):
        panne = patch("offres.validation.send_mail", side_effect=SMTPException("en panne"))
        with panne, self.assertLogs("offres.validation", level="ERROR"):
            self.assertContains(self.lancer("publier"), "non prévenu")
        self.verifier_statut(Offre.Statut.PUBLIEE)

    def test_les_offres_en_attente_sont_affichees_en_premier(self):
        # Plus récente que l'offre en attente, mais déjà publiée : elle passe après.
        publiee = self.creer_offre("Plus récente", statut=Offre.Statut.PUBLIEE)
        reponse = self.client.get(self.url)
        self.assertEqual(list(reponse.context["cl"].result_list), [self.offre, publiee])
