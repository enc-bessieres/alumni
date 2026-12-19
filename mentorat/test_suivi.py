"""
Le suivi du mentorat : e-mails, conversation ouverte à l'acceptation, retour d'expérience.
Membres et messages inventés (règle 1).
"""

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from messagerie.models import Conversation

from .models import Relation
from .test_relations import creer_membre, declarer_mentor, solliciter

MES_RELATIONS = reverse("mentorat:mes_relations")


class SuiviTests(TestCase):
    """Ines sollicite Bruno, mentor."""

    def setUp(self):
        self.ines = creer_membre("Ines")
        self.bruno = creer_membre("Bruno")
        declarer_mentor(self.bruno)

    def demande(self):
        return Relation.objects.create(
            mentor=self.bruno, mentore=self.ines, message="Je vise un poste en audit."
        )

    def repondre(self, relation, reponse):
        self.client.force_login(self.bruno)
        return self.client.post(
            reverse("mentorat:repondre", args=[relation.pk]), {"reponse": reponse}
        )

    def test_la_demande_part_aussi_par_e_mail_au_mentor(self):
        self.client.force_login(self.ines)
        self.client.post(solliciter(self.bruno), {"message": "Je vise un poste en audit."})
        self.assertEqual(len(mail.outbox), 1)
        courriel = mail.outbox[0]
        self.assertEqual(courriel.to, [self.bruno.email])
        self.assertIn("Ines Test vous demande de l'accompagner", courriel.subject)
        self.assertIn("Je vise un poste en audit.", courriel.body)
        self.assertIn(f"http://testserver{MES_RELATIONS}", courriel.body)

    def test_accepter_ouvre_la_conversation_avec_la_demande(self):
        relation = self.demande()
        reponse = self.repondre(relation, "accepter")
        conversation = Conversation.entre(self.bruno, self.ines)
        self.assertRedirects(reponse, conversation.get_absolute_url())
        message = conversation.messages.get()
        self.assertEqual((message.auteur, message.texte), (self.ines, relation.message))
        self.assertEqual(mail.outbox[0].to, [self.ines.email])
        self.assertIn(conversation.get_absolute_url(), mail.outbox[0].body)

    def test_accepter_garde_la_conversation_qui_existe(self):
        existante = Conversation.objects.create()
        existante.participants.add(self.bruno, self.ines)
        reponse = self.repondre(self.demande(), "accepter")
        self.assertRedirects(reponse, existante.get_absolute_url())
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertFalse(existante.messages.exists())

    def test_refuser_previent_sans_ouvrir_de_conversation(self):
        reponse = self.repondre(self.demande(), "refuser")
        self.assertRedirects(reponse, MES_RELATIONS)
        self.assertFalse(Conversation.objects.exists())
        self.assertIn("ne peut pas vous accompagner", mail.outbox[0].subject)

    def test_chacun_laisse_son_retour_une_fois_la_relation_terminee(self):
        relation = self.demande()
        relation.statut = Relation.Statut.TERMINEE
        relation.save()
        adresse = reverse("mentorat:retour", args=[relation.pk])
        self.client.force_login(self.ines)
        self.assertContains(self.client.get(MES_RELATIONS), adresse)
        self.client.post(adresse, {"retour": "Très utile pour mes entretiens."})
        relation.refresh_from_db()
        self.assertEqual(relation.retour_du_mentore, "Très utile pour mes entretiens.")
        self.assertEqual(relation.retour_du_mentor, "")
        page = self.client.get(MES_RELATIONS)
        self.assertContains(page, "Très utile pour mes entretiens.")
        self.assertNotContains(page, adresse)

    def test_pas_de_retour_sur_une_relation_en_cours_ni_sur_celle_des_autres(self):
        relation = self.demande()
        adresse = reverse("mentorat:retour", args=[relation.pk])
        self.client.force_login(self.ines)
        self.assertEqual(self.client.post(adresse, {"retour": "Trop tôt"}).status_code, 404)
        relation.statut = Relation.Statut.TERMINEE
        relation.save()
        self.client.force_login(creer_membre("Chloe"))
        self.assertEqual(self.client.post(adresse, {"retour": "Pas moi"}).status_code, 404)
