"""Les coups de main. Membres et demandes inventés (règle 1)."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.shortcuts import resolve_url
from django.test import TestCase
from django.urls import reverse

from messagerie.models import Conversation
from notifications.models import Notification

from .models import Aide, Demande, Sorte, nb_coups_de_main

LISTE = reverse("entraide:liste")


def membre(prenom):
    Membre = get_user_model()
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test",
        "motdepasse-factice",
        prenom=prenom,
        nom="Test",
        statut_inscription=Membre.StatutInscription.VALIDEE,
    )


class CoupsDeMainTests(TestCase):
    def setUp(self):
        self.alice, self.bruno = membre("Alice"), membre("Bruno")
        self.demande = Demande.objects.create(
            auteur=self.alice, sorte_id="cv", texte="Mon CV pour une alternance en compta"
        )
        self.aider = reverse("entraide:aider", args=[self.demande.pk])
        self.client.force_login(self.bruno)

    def test_un_visiteur_est_renvoye_vers_la_connexion(self):
        self.client.logout()
        connexion = resolve_url(settings.LOGIN_URL)
        self.assertRedirects(
            self.client.get(LISTE), f"{connexion}?next={LISTE}", fetch_redirect_response=False
        )

    def test_un_membre_publie_une_demande_qui_apparait_dans_la_liste_et_le_fil(self):
        reponse = self.client.post(LISTE, {"sorte": "entretien", "texte": "Entretien jeudi"})
        self.assertRedirects(reponse, LISTE)
        self.assertEqual(Demande.objects.get(sorte="entretien").auteur, self.bruno)
        page = self.client.get(LISTE)
        self.assertContains(page, "Entretien jeudi")
        self.assertContains(page, "Je peux aider")  # sur la demande d'Alice
        self.assertContains(page, f'href="{LISTE}" aria-current="page"')
        self.assertNotContains(page, "{#")
        self.assertNotContains(self.client.get(LISTE, {"sorte": "cv"}), "Entretien jeudi")
        self.assertContains(self.client.get(LISTE, {"vue": "miennes"}), "Entretien jeudi")
        self.assertContains(self.client.get(reverse("fil:fil")), "Mon CV pour une alternance")

    def test_je_peux_aider_ouvre_la_conversation_et_previent_le_demandeur(self):
        reponse = self.client.post(self.aider)
        conversation = Conversation.entre(self.alice, self.bruno)
        self.assertRedirects(reponse, conversation.get_absolute_url())
        self.assertIn("Mon CV pour une alternance", conversation.messages.get().texte)
        self.assertTrue(Notification.objects.filter(destinataire=self.alice).exists())
        self.assertEqual(mail.outbox[0].to, ["alice@exemple.test"])
        self.assertIn("Bruno Test propose de vous aider", mail.outbox[0].body)
        # Un deuxième clic ne recrée rien.
        self.client.post(self.aider)
        self.assertEqual((Aide.objects.count(), conversation.messages.count()), (1, 1))
        self.assertContains(self.client.get(LISTE), "Vous avez proposé votre aide")

    def test_on_n_aide_ni_sa_propre_demande_ni_une_demande_reglee_ou_retiree(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.post(self.aider).status_code, 404)
        self.client.force_login(self.bruno)
        for champ in ("reglee", "retire"):
            Demande.objects.filter(pk=self.demande.pk).update(reglee=False, retire=False)
            Demande.objects.filter(pk=self.demande.pk).update(**{champ: True})
            self.assertEqual(self.client.post(self.aider).status_code, 404, champ)
            self.assertNotContains(self.client.get(LISTE), "Mon CV pour une alternance")
        self.assertFalse(Aide.objects.exists())

    def test_l_auteur_regle_sa_demande_et_remercie_ce_qui_compte_sur_la_fiche(self):
        aide = Aide.objects.create(demande=self.demande, aidant=self.bruno)
        remercier = reverse("entraide:remercier", args=[aide.pk])
        regler = reverse("entraide:regler", args=[self.demande.pk])
        # Seul l'auteur de la demande règle et remercie.
        self.assertEqual(self.client.post(remercier).status_code, 404)
        self.assertEqual(self.client.post(regler).status_code, 404)
        self.client.force_login(self.alice)
        self.assertContains(self.client.get(LISTE, {"vue": "miennes"}), "Dire merci")
        self.client.post(regler)
        self.client.post(remercier)
        self.demande.refresh_from_db()
        self.assertTrue(self.demande.reglee)
        self.assertEqual(nb_coups_de_main(self.bruno), 1)
        self.assertTrue(
            Notification.objects.filter(
                destinataire=self.bruno, texte__contains="remercie"
            ).exists()
        )
        fiche = self.client.get(reverse("membres:fiche", args=[self.bruno.pk]))
        self.assertContains(fiche, "1 coup de main donné")
        self.assertEqual(self.client.post(remercier).status_code, 404)  # une seule fois


class SortesTests(TestCase):
    """Les sortes viennent du back-office ; la migration 0002 a chargé celles de départ."""

    def test_les_sortes_de_depart_sont_chargees(self):
        codes = set(Sorte.objects.values_list("code", flat=True))
        self.assertEqual(len(codes), 11)
        self.assertTrue({"cv", "lettre", "tenue", "linkedin", "autre"} <= codes)

    def test_une_sorte_ajoutee_dans_le_back_office_est_proposee(self):
        Membre = get_user_model()
        alice = Membre.objects.create_user(
            "alice@exemple.test",
            "motdepasse-factice",
            prenom="Alice",
            nom="Test",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        Sorte.objects.create(
            code="logement", nom="Trouver un logement", court="Logement", symbole="🏠"
        )
        Sorte.objects.get(code="tenue").delete()
        self.client.force_login(alice)
        reponse = self.client.get(reverse("entraide:liste"))
        self.assertContains(reponse, "Trouver un logement")
        self.assertContains(reponse, "?sorte=logement")
        self.assertNotContains(reponse, "Choisir une tenue adéquate")
