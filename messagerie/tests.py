"""
La messagerie privée. Membres et messages inventés (règle 1).
"""

from datetime import timedelta

from django.conf import settings
from django.shortcuts import resolve_url
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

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


class FilDeDiscussionTests(TestCase):
    def setUp(self):
        self.ines = creer_membre("Ines")
        self.bruno = creer_membre("Bruno")
        self.client.force_login(self.ines)

    def test_le_fil_separe_les_jours_et_distingue_les_messages_envoyes(self):
        conversation = conversation_entre(self.bruno, self.ines, textes=["Salut Ines"])
        Message.objects.create(conversation=conversation, auteur=self.ines, texte="Salut !")

        reponse = self.client.get(conversation.get_absolute_url())

        self.assertContains(reponse, "Aujourd'hui", count=1)
        self.assertContains(reponse, 'class="bulle"', count=1)
        self.assertContains(reponse, 'class="bulle bulle--envoyee"', count=1)

    def test_la_zone_de_saisie_suit_la_conversation(self):
        reponse = self.client.get(reverse("messagerie:ecrire", args=[self.bruno.pk]))

        self.assertContains(reponse, 'class="composer"')
        self.assertContains(reponse, "Votre premier message ouvrira la conversation.")


class MessagesEnDirectTests(TestCase):
    """Les messages arrivent en direct dans la conversation ouverte (#210)."""

    def setUp(self):
        self.ines = creer_membre("Ines")
        self.bruno = creer_membre("Bruno")
        self.conversation = conversation_entre(self.bruno, self.ines, textes=["Salut Ines"])
        self.premier = self.conversation.messages.get()
        self.client.force_login(self.ines)

    def nouveaux(self, apres=None, conversation=None):
        adresse = reverse("messagerie:nouveaux", args=[(conversation or self.conversation).pk])
        return self.client.get(adresse, {} if apres is None else {"apres": apres})

    def test_la_conversation_demande_les_messages_suivants_toutes_les_5_secondes(self):
        reponse = self.client.get(self.conversation.get_absolute_url())

        adresse = reverse("messagerie:nouveaux", args=[self.conversation.pk])
        self.assertContains(reponse, f'hx-get="{adresse}?apres={self.premier.pk}"')
        self.assertContains(reponse, 'hx-trigger="every 5s"')

    def test_seuls_les_messages_posterieurs_arrivent(self):
        Message.objects.create(
            conversation=self.conversation, auteur=self.bruno, texte="Tu es là ?"
        )

        reponse = self.nouveaux(apres=self.premier.pk)

        self.assertContains(reponse, "Tu es là ?")
        self.assertNotContains(reponse, "Salut Ines")
        self.assertNotContains(reponse, "fil-jour")  # même jour que le message précédent
        dernier = self.conversation.messages.last()
        self.assertContains(reponse, f"?apres={dernier.pk}")

    def test_sans_nouveau_message_la_reponse_est_vide(self):
        reponse = self.nouveaux(apres=self.premier.pk)

        self.assertEqual(reponse.status_code, 204)
        self.assertEqual(reponse.content, b"")

    def test_sans_apres_valide_tout_le_fil_revient(self):
        for apres in (None, "abc"):
            with self.subTest(apres=apres):
                reponse = self.nouveaux(apres=apres)

                self.assertContains(reponse, "Salut Ines")
                self.assertContains(reponse, "Aujourd'hui")

    def test_seuls_les_participants_recoivent_les_messages(self):
        self.client.force_login(creer_membre("Chloe"))
        self.assertEqual(self.nouveaux(apres=0).status_code, 404)

        self.client.logout()
        reponse = self.nouveaux(apres=0)
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(reponse.url.startswith(resolve_url(settings.LOGIN_URL)))

    def test_recevoir_un_message_c_est_le_lire(self):
        Lecture.objects.create(
            conversation=self.conversation,
            membre=self.ines,
            lue_le=timezone.now() - timedelta(minutes=5),
        )
        Message.objects.create(conversation=self.conversation, auteur=self.bruno, texte="Nouveau")

        self.nouveaux(apres=self.premier.pk)
        reponse = self.client.get(reverse("messagerie:pastille"))

        self.assertNotContains(reponse, 'class="pastille"')

    def test_ses_propres_messages_ne_reviennent_pas_en_double(self):
        envoi = self.client.post(self.conversation.get_absolute_url(), {"texte": "Me voilà"})
        page = self.client.get(envoi.url)
        dernier = self.conversation.messages.last()

        self.assertContains(page, f"?apres={dernier.pk}")
        self.assertEqual(self.nouveaux(apres=dernier.pk).status_code, 204)

    def test_la_pastille_de_l_en_tete_se_met_a_jour_toutes_les_30_secondes(self):
        accueil = self.client.get(reverse("accueil:index"))
        pastille_seule = self.client.get(reverse("messagerie:pastille"))

        self.assertContains(accueil, 'hx-trigger="every 30s"')
        self.assertContains(pastille_seule, pastille(1), html=False)
        self.assertContains(pastille_seule, 'id="pastille-non-lues"')
