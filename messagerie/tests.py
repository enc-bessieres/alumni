"""
La messagerie privée. Membres et messages inventés (règle 1).
"""

import tempfile
from datetime import timedelta
from io import BytesIO

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.shortcuts import resolve_url
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from membres.models import Membre

from .models import NB_MAX_NOUVELLES_CONVERSATIONS, Conversation, Lecture, Message

LISTE = reverse("messagerie:liste")


def creer_membre(prenom, visible=True, statut=Membre.StatutInscription.VALIDEE):
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test",
        "motdepasse-de-test",
        prenom=prenom,
        nom="Test",
        categorie=Membre.Categorie.ALUMNI,
        statut_inscription=statut,
        visible_dans_annuaire=visible,
    )


def conversation_entre(*membres, textes=("Bonjour",)):
    conversation = Conversation.objects.create()
    conversation.participants.add(*membres)
    for texte in textes:
        Message.objects.create(conversation=conversation, auteur=membres[0], texte=texte)
    return conversation


class MessagerieTests(TestCase):
    def setUp(self):
        self.ines = creer_membre("Ines")
        self.bruno = creer_membre("Bruno")
        self.chloe = creer_membre("Chloe")
        self.client.force_login(self.ines)

    def test_un_visiteur_non_connecte_est_renvoye_vers_la_connexion(self):
        self.client.logout()

        reponse = self.client.get(LISTE)

        connexion = resolve_url(settings.LOGIN_URL)
        self.assertRedirects(reponse, f"{connexion}?next={LISTE}", fetch_redirect_response=False)

    def test_un_membre_pas_encore_valide_n_y_a_pas_acces(self):
        self.client.force_login(creer_membre("Noe", statut=Membre.StatutInscription.EN_ATTENTE))

        reponse = self.client.get(LISTE)

        self.assertEqual(reponse.status_code, 403)

    def test_la_liste_ne_montre_que_ses_conversations(self):
        conversation_entre(self.ines, self.bruno, textes=["Salut Bruno"])
        conversation_entre(self.bruno, self.chloe, textes=["Message privé"])

        reponse = self.client.get(LISTE)

        self.assertContains(reponse, "Salut Bruno")
        self.assertNotContains(reponse, "Message privé")

    def test_la_conversation_d_un_autre_donne_une_404(self):
        autre = conversation_entre(self.bruno, self.chloe)

        reponse = self.client.get(autre.get_absolute_url())

        self.assertEqual(reponse.status_code, 404)

    def test_on_repond_dans_une_conversation(self):
        conversation = conversation_entre(self.ines, self.bruno)

        reponse = self.client.post(conversation.get_absolute_url(), {"texte": "Merci !"})

        self.assertRedirects(reponse, conversation.get_absolute_url())
        dernier = conversation.messages.last()
        self.assertEqual((dernier.auteur, dernier.texte), (self.ines, "Merci !"))

    def test_on_ne_peut_pas_ecrire_dans_la_conversation_d_un_autre(self):
        autre = conversation_entre(self.bruno, self.chloe)

        self.client.post(autre.get_absolute_url(), {"texte": "Intrus"})

        self.assertFalse(Message.objects.filter(texte="Intrus").exists())

    def test_ecrire_a_un_membre_cree_la_conversation(self):
        adresse = reverse("messagerie:ecrire", args=[self.bruno.pk])

        reponse = self.client.post(adresse, {"texte": "Bonjour Bruno"})

        conversation = Conversation.entre(self.ines, self.bruno)
        self.assertRedirects(reponse, conversation.get_absolute_url())
        self.assertEqual(conversation.messages.get().texte, "Bonjour Bruno")

    def test_ecrire_a_un_membre_reprend_la_conversation_existante(self):
        existante = conversation_entre(self.ines, self.bruno)

        reponse = self.client.get(reverse("messagerie:ecrire", args=[self.bruno.pk]))

        self.assertRedirects(reponse, existante.get_absolute_url())
        self.assertEqual(Conversation.objects.count(), 1)

    def test_on_n_ecrit_qu_aux_membres_de_l_annuaire(self):
        cache = creer_membre("Camille", visible=False)
        for destinataire in (cache, self.ines):  # absent de l'annuaire, puis soi-même
            with self.subTest(destinataire=destinataire.prenom):
                adresse = reverse("messagerie:ecrire", args=[destinataire.pk])

                reponse = self.client.post(adresse, {"texte": "Bonjour"})

                self.assertEqual(reponse.status_code, 404)
        self.assertFalse(Conversation.objects.exists())

    def test_un_message_vide_n_est_pas_envoye(self):
        conversation = conversation_entre(self.ines, self.bruno)

        reponse = self.client.post(conversation.get_absolute_url(), {"texte": "   "})

        self.assertEqual(reponse.status_code, 200)  # le formulaire est réaffiché
        self.assertEqual(conversation.messages.count(), 1)


def pastille(nombre):
    """La pastille de l'en-tête, avec son texte pour les lecteurs d'écran."""
    s = "s" if nombre > 1 else ""
    texte = f'<span class="visuellement-cache"> conversation{s} non lue{s}</span>'
    return f'<span class="pastille">{nombre}{texte}</span>'


class NonLusTests(TestCase):
    """Ines est connectée ; Bruno et Chloé lui écrivent."""

    def setUp(self):
        self.ines = creer_membre("Ines")
        self.bruno = creer_membre("Bruno")
        self.chloe = creer_membre("Chloe")
        self.client.force_login(self.ines)

    def test_un_message_recu_allume_la_pastille_et_met_la_conversation_en_gras(self):
        conversation_entre(self.bruno, self.ines)

        reponse = self.client.get(LISTE)

        self.assertContains(reponse, pastille(1))
        self.assertContains(reponse, '<li class="non-lue">', count=1)

    def test_ouvrir_la_conversation_la_marque_comme_lue(self):
        conversation = conversation_entre(self.bruno, self.ines)

        self.client.get(conversation.get_absolute_url())
        reponse = self.client.get(LISTE)

        self.assertNotContains(reponse, "non lue")
        self.assertNotContains(reponse, 'class="pastille"')

    def test_ses_propres_messages_ne_sont_pas_non_lus(self):
        conversation_entre(self.ines, self.bruno)

        reponse = self.client.get(LISTE)

        self.assertNotContains(reponse, 'class="pastille"')

    def test_un_nouveau_message_apres_la_lecture_est_non_lu(self):
        conversation = conversation_entre(self.bruno, self.ines)
        avant = timezone.now() - timedelta(minutes=1)
        Lecture.objects.create(conversation=conversation, membre=self.ines, lue_le=avant)
        conversation.messages.update(envoye_le=avant - timedelta(minutes=1))
        Message.objects.create(conversation=conversation, auteur=self.bruno, texte="Tu es là ?")

        reponse = self.client.get(LISTE)

        self.assertContains(reponse, pastille(1))

    def test_la_pastille_compte_les_conversations_pas_les_messages(self):
        conversation_entre(self.bruno, self.ines, textes=["Un", "Deux", "Trois"])
        conversation_entre(self.chloe, self.ines)

        reponse = self.client.get(LISTE)

        self.assertContains(reponse, pastille(2))

    def test_la_lecture_d_un_membre_ne_compte_pas_pour_l_autre(self):
        conversation = conversation_entre(self.bruno, self.ines)
        Message.objects.create(conversation=conversation, auteur=self.ines, texte="Réponse")
        self.client.force_login(self.bruno)
        self.client.get(conversation.get_absolute_url())

        self.client.force_login(self.ines)
        reponse = self.client.get(LISTE)

        self.assertContains(reponse, pastille(1))


class LimiteDeNouvellesConversationsTests(TestCase):
    """Ines a déjà ouvert le maximum de conversations : elle ne peut plus qu'y répondre."""

    def setUp(self):
        self.ines = creer_membre("Ines")
        self.bruno = creer_membre("Bruno")
        self.client.force_login(self.ines)
        self.ouvertes = [
            conversation_entre(self.ines, creer_membre(f"Membre{n}"))
            for n in range(NB_MAX_NOUVELLES_CONVERSATIONS)
        ]

    def ecrire_a_bruno(self):
        adresse = reverse("messagerie:ecrire", args=[self.bruno.pk])
        return self.client.post(adresse, {"texte": "Bonjour Bruno"})

    def test_au_dela_du_maximum_on_ne_peut_plus_ouvrir_de_conversation(self):
        reponse = self.ecrire_a_bruno()

        self.assertContains(reponse, "réessayez demain")
        self.assertIsNone(Conversation.entre(self.ines, self.bruno))

    def test_les_conversations_ouvertes_il_y_a_plus_de_24_heures_ne_comptent_plus(self):
        Message.objects.update(envoye_le=timezone.now() - timedelta(hours=25))

        reponse = self.ecrire_a_bruno()

        self.assertRedirects(reponse, Conversation.entre(self.ines, self.bruno).get_absolute_url())

    def test_une_conversation_deja_ouverte_recoit_le_message_meme_au_maximum(self):
        # Bruno a écrit le premier, entre l'affichage du formulaire et l'envoi d'Ines.
        existante = conversation_entre(self.bruno, self.ines)

        reponse = self.ecrire_a_bruno()

        self.assertRedirects(reponse, existante.get_absolute_url())
        self.assertEqual(existante.messages.last().texte, "Bonjour Bruno")
        self.assertEqual(Conversation.entre(self.ines, self.bruno), existante)


class BoutonEcrireTests(TestCase):
    def setUp(self):
        self.ines = creer_membre("Ines")
        self.bruno = creer_membre("Bruno")
        self.client.force_login(self.ines)

    def test_la_fiche_d_un_membre_propose_de_lui_ecrire(self):
        reponse = self.client.get(reverse("membres:fiche", args=[self.bruno.pk]))

        self.assertContains(reponse, reverse("messagerie:ecrire", args=[self.bruno.pk]))

    def test_sa_propre_fiche_ne_propose_pas_de_s_ecrire(self):
        reponse = self.client.get(reverse("membres:fiche", args=[self.ines.pk]))

        self.assertNotContains(reponse, reverse("messagerie:ecrire", args=[self.ines.pk]))


class InterfaceDeDiscussionTests(TestCase):
    def setUp(self):
        self.ines = creer_membre("Ines")
        self.bruno = creer_membre("Bruno")
        self.chloe = creer_membre("Chloe")
        self.client.force_login(self.ines)
        self.avec_bruno = conversation_entre(self.bruno, self.ines, textes=["Salut Ines"])
        conversation_entre(self.chloe, self.ines, textes=["Bonjour de Chloe"])

    def test_la_conversation_garde_la_liste_des_autres_a_cote(self):
        reponse = self.client.get(self.avec_bruno.get_absolute_url())

        self.assertContains(reponse, "Bonjour de Chloe")
        adresse = self.avec_bruno.get_absolute_url()
        self.assertContains(reponse, f'href="{adresse}" aria-current="page"')

    def test_le_fil_separe_les_jours(self):
        reponse = self.client.get(self.avec_bruno.get_absolute_url())

        self.assertContains(reponse, "Aujourd'hui")
        self.assertContains(reponse, 'class="bulle"')

    def test_htmx_ne_recoit_que_le_fil_et_la_conversation_reste_lue(self):
        Message.objects.create(conversation=self.avec_bruno, auteur=self.bruno, texte="Tu es là ?")

        adresse = self.avec_bruno.get_absolute_url()
        reponse = self.client.get(adresse, headers={"HX-Request": "true"})

        self.assertContains(reponse, "Tu es là ?")
        self.assertNotContains(reponse, "<header")
        self.assertEqual(reponse.headers["Vary"].count("HX-Request"), 1)
        lecture = Lecture.objects.get(conversation=self.avec_bruno, membre=self.ines)
        self.assertGreater(lecture.lue_le, self.avec_bruno.messages.last().envoye_le)

    def test_sans_conversation_ouverte_la_page_mene_a_l_annuaire(self):
        reponse = self.client.get(reverse("messagerie:liste"))

        self.assertContains(reponse, "Vos messages")
        self.assertContains(reponse, f'href="{reverse("membres:annuaire")}">Trouver un membre</a>')

    def test_la_conversation_mene_au_profil_de_l_interlocuteur(self):
        reponse = self.client.get(self.avec_bruno.get_absolute_url())

        fiche = reverse("membres:fiche", args=[self.bruno.pk])
        self.assertContains(reponse, f'href="{fiche}">Voir le profil</a>')


def image_de_test():
    tampon = BytesIO()
    Image.new("RGB", (40, 30), "white").save(tampon, format="PNG")
    return SimpleUploadedFile("photo.png", tampon.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class ImagesTests(TestCase):
    def setUp(self):
        self.ines = creer_membre("Ines")
        self.bruno = creer_membre("Bruno")
        self.client.force_login(self.ines)
        self.conversation = conversation_entre(self.bruno, self.ines)

    def test_on_envoie_une_image_sans_texte(self):
        adresse = self.conversation.get_absolute_url()

        self.client.post(adresse, {"texte": "", "image": image_de_test()})

        message = self.conversation.messages.last()
        self.assertTrue(message.image.name.startswith("messagerie/"))
        image = reverse("messagerie:image", args=[message.pk])
        self.assertContains(self.client.get(adresse), image)

    def test_un_message_sans_texte_ni_image_est_refuse(self):
        reponse = self.client.post(self.conversation.get_absolute_url(), {"texte": "  "})

        self.assertContains(reponse, "Écrivez un message ou joignez une image.")
        self.assertEqual(self.conversation.messages.count(), 1)

    def test_seuls_les_participants_voient_l_image(self):
        self.client.post(self.conversation.get_absolute_url(), {"image": image_de_test()})
        adresse = reverse("messagerie:image", args=[self.conversation.messages.last().pk])

        self.assertEqual(self.client.get(adresse).status_code, 200)
        self.client.force_login(creer_membre("Chloe"))
        self.assertEqual(self.client.get(adresse).status_code, 404)
