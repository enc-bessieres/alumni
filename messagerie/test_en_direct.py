from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from membres.models import Membre

from .models import Conversation, Lecture, Message


def membre(prenom):
    return get_user_model().objects.create_user(
        email=f"{prenom.lower()}@exemple.test",
        password="mot-de-passe-de-test",
        prenom=prenom,
        nom="Martin",
        statut_inscription=Membre.StatutInscription.VALIDEE,
    )


class MessagerieEnDirectTests(TestCase):
    """Les deux volets, l'envoi sans rechargement et l'accusé « Vu » (issue #143)."""

    def setUp(self):
        self.alice, self.bruno = membre("Alice"), membre("Bruno")
        self.conversation = Conversation.objects.create()
        self.conversation.participants.add(self.alice, self.bruno)
        self.premier = Message.objects.create(
            conversation=self.conversation, auteur=self.bruno, texte="Bonjour Alice"
        )
        self.adresse = self.conversation.get_absolute_url()
        self.client.force_login(self.alice)

    def test_la_conversation_ouverte_montre_aussi_la_liste(self):
        reponse = self.client.get(self.adresse)
        self.assertContains(reponse, 'id="conversations"')
        self.assertContains(reponse, 'class=" ouverte"')
        self.assertContains(reponse, 'aria-current="page"')

    def test_le_volet_se_redemande_seul(self):
        reponse = self.client.get(reverse("messagerie:liste"), {"volet": "1", "ouverte": "abc"})
        self.assertTemplateUsed(reponse, "messagerie/_conversations.html")
        self.assertTemplateNotUsed(reponse, "base.html")
        self.assertContains(reponse, 'hx-trigger="every 15s"')
        self.assertContains(reponse, "Non lue : ")
        self.assertContains(reponse, "Bonjour Alice")

    def test_un_envoi_en_direct_renvoie_la_bulle_sans_recharger_la_page(self):
        reponse = self.client.post(
            self.adresse,
            {"texte": "Bonjour Bruno", "apres": self.premier.pk},
            headers={"HX-Request": "true"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTemplateNotUsed(reponse, "base.html")
        nouveau = Message.objects.get(texte="Bonjour Bruno")
        self.assertContains(reponse, f'id="message-{nouveau.pk}"')
        self.assertNotContains(reponse, "Bonjour Alice")
        self.assertContains(reponse, f"?apres={nouveau.pk}")

    def test_un_envoi_en_direct_vide_ne_change_rien(self):
        reponse = self.client.post(self.adresse, {"texte": " "}, headers={"HX-Request": "true"})
        self.assertEqual(reponse.status_code, 422)
        self.assertEqual(Message.objects.count(), 1)

    def test_sans_htmx_l_envoi_recharge_la_page(self):
        reponse = self.client.post(self.adresse, {"texte": "Bonjour Bruno"})
        self.assertRedirects(reponse, self.adresse)

    def test_vu_apparait_quand_l_autre_a_lu_mon_dernier_message(self):
        mien = Message.objects.create(
            conversation=self.conversation, auteur=self.alice, texte="Tu es là ?"
        )
        nouveaux = reverse("messagerie:nouveaux", args=[self.conversation.pk])
        attente = {"apres": mien.pk, "vu": "0"}
        self.assertNotContains(self.client.get(self.adresse), "fil-suite--vu")
        self.assertEqual(self.client.get(nouveaux, attente).status_code, 204)

        Lecture.objects.create(
            conversation=self.conversation,
            membre=self.bruno,
            lue_le=timezone.now() + timedelta(seconds=1),
        )

        reponse = self.client.get(nouveaux, attente)
        self.assertContains(reponse, "fil-suite--vu")
        self.assertContains(reponse, ">Vu</li>")
        # Une fois « Vu » affiché, il n'y a plus rien à changer.
        self.assertEqual(self.client.get(nouveaux, attente | {"vu": "1"}).status_code, 204)

    def test_pas_de_vu_sur_un_message_recu(self):
        Lecture.objects.create(
            conversation=self.conversation, membre=self.bruno, lue_le=timezone.now()
        )
        self.assertNotContains(self.client.get(self.adresse), "fil-suite--vu")
