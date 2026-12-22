from smtplib import SMTPException
from unittest.mock import patch

from django.contrib.auth.models import Group
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from membres.models import Membre
from referentiels.models import Diplome, Formation

from .envoi import envoyer_un_lot, membres_joignables, preparer
from .models import Envoi

NOUVEAU = reverse("envois:nouveau")


def membre(prenom, **champs):
    champs.setdefault("statut_inscription", Membre.StatutInscription.VALIDEE)
    champs.setdefault("categorie", Membre.Categorie.ALUMNI)
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test", "motdepasse-factice", prenom=prenom, nom="Test", **champs
    )


class EnvoiGroupeTests(TestCase):
    def setUp(self):
        self.admin = membre("Admin", categorie=Membre.Categorie.ADMINISTRATIF)
        self.admin.groups.add(Group.objects.get(name="Administrateur"))
        self.alice = membre("Alice")
        self.bob = membre("Bob")
        sio = Diplome.objects.get(nom="BTS SIO")
        Formation.objects.create(membre=self.alice, diplome=sio, promo=2021)
        self.donnees = {"objet": "Afterwork", "message": "Rendez-vous jeudi.", "action": "apercu"}
        self.client.force_login(self.admin)

    def envoi(self, filtres=None):
        envoi = Envoi.objects.create(auteur=self.admin, objet="Afterwork", message="Jeudi.")
        preparer(envoi, filtres or {})
        return envoi

    def test_la_page_est_reservee_a_qui_a_la_permission(self):
        self.client.force_login(self.alice)
        for adresse in (reverse("envois:liste"), NOUVEAU):
            self.assertEqual(self.client.get(adresse).status_code, 403)
        self.assertEqual(
            self.client.post(NOUVEAU, self.donnees | {"action": "envoyer"}).status_code, 403
        )
        self.assertFalse(Envoi.objects.exists())

    def test_on_n_ecrit_qu_aux_membres_joignables(self):
        membre("Dormant", compte_active=False)  # importé, jamais ouvert
        membre("Attente", statut_inscription=Membre.StatutInscription.EN_ATTENTE)
        membre("Refus", messages_de_l_ecole=False)
        membre("Discret", visible_dans_annuaire=False)  # hors annuaire, mais membre : il reçoit
        prenoms = set(membres_joignables({}).values_list("prenom", flat=True))
        self.assertEqual(prenoms, {"Admin", "Alice", "Bob", "Discret"})

    def test_l_apercu_compte_sans_rien_envoyer(self):
        sio = Diplome.objects.get(nom="BTS SIO")
        reponse = self.client.post(NOUVEAU, self.donnees | {"diplome": sio.pk, "promo": 2021})
        self.assertContains(reponse, "1 destinataire")
        self.assertContains(reponse, "BTS SIO · promo 2021")
        self.assertContains(reponse, "Bonjour Admin,")
        self.assertFalse(Envoi.objects.exists())
        self.assertEqual(mail.outbox, [])

    def test_envoyer_prepare_la_liste_puis_chacun_recoit_son_e_mail(self):
        sio = Diplome.objects.get(nom="BTS SIO")
        reponse = self.client.post(NOUVEAU, self.donnees | {"diplome": sio.pk, "action": "envoyer"})
        envoi = Envoi.objects.get()
        self.assertRedirects(reponse, f"{envoi.get_absolute_url()}?lancer=1")
        self.assertEqual(mail.outbox, [])  # rien ne part avant la page d'avancement

        reponse = self.client.post(reverse("envois:lot", args=[envoi.pk]))
        self.assertContains(reponse, "L'envoi est terminé")
        self.assertEqual([m.to for m in mail.outbox], [["alice@exemple.test"]])
        self.assertIn("Bonjour Alice,", mail.outbox[0].body)
        self.assertIn("Rendez-vous jeudi.", mail.outbox[0].body)
        self.assertIn("/parametres/#e-mails", mail.outbox[0].body)

    def test_un_e_mail_ne_part_jamais_deux_fois(self):
        envoi = self.envoi()
        envoyer_un_lot(envoi)
        envoyer_un_lot(envoi)
        self.assertEqual(len(mail.outbox), 3)

    @override_settings(ENVOIS_PAR_JOUR=2)
    def test_la_limite_du_jour_arrete_l_envoi(self):
        envoi = self.envoi()
        reponse = self.client.post(reverse("envois:lot", args=[envoi.pk]))
        self.assertEqual(len(mail.outbox), 2)
        self.assertContains(reponse, "La limite d'e-mails du jour est atteinte")
        self.assertNotContains(reponse, "hx-post")  # la page ne redemande plus rien
        self.client.post(reverse("envois:lot", args=[envoi.pk]))
        self.assertEqual(len(mail.outbox), 2)

    def test_une_panne_garde_ce_qui_est_parti(self):
        envoi = self.envoi()
        vrai_envoi = mail.EmailMessage.send
        compteur = {"n": 0}

        def panne_au_deuxieme(message, *args, **kwargs):
            compteur["n"] += 1
            if compteur["n"] == 2:
                raise SMTPException("refus")
            return vrai_envoi(message, *args, **kwargs)

        with patch("envois.envoi.EmailMessage.send", panne_au_deuxieme):
            reponse = self.client.post(reverse("envois:lot", args=[envoi.pk]))
        self.assertContains(reponse, "Le service d'envoi a refusé la suite")
        self.assertEqual(envoi.destinataires.exclude(envoye_le=None).count(), 1)
        envoyer_un_lot(envoi)
        self.assertEqual(len(mail.outbox), 3)  # la reprise n'écrit pas deux fois au premier

    def test_un_membre_refuse_les_messages_dans_ses_parametres(self):
        self.client.force_login(self.bob)
        self.client.post(reverse("membres:parametres"), {"visible_dans_annuaire": "on"})
        self.bob.refresh_from_db()
        self.assertFalse(self.bob.messages_de_l_ecole)
