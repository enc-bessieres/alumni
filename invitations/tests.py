from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.shortcuts import resolve_url
from django.test import TestCase
from django.urls import reverse

from .envoi import INVITATIONS_PAR_JOUR
from .models import Invitation

INVITER = reverse("invitations:invitations")
REPONSE = "elle reçoit votre invitation"


def membre(prenom, **champs):
    Membre = get_user_model()
    champs.setdefault("statut_inscription", Membre.StatutInscription.VALIDEE)
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test", "motdepasse-factice", prenom=prenom, nom="Test", **champs
    )


class InvitationTests(TestCase):
    def setUp(self):
        self.alice = membre("Alice")
        self.client.force_login(self.alice)

    def inviter(self, email, message=""):
        return self.client.post(INVITER, {"email": email, "message": message}, follow=True)

    def test_la_page_est_reservee_aux_membres_valides(self):
        self.client.logout()
        attendue = f"{resolve_url(settings.LOGIN_URL)}?next={INVITER}"
        self.assertRedirects(self.client.get(INVITER), attendue, fetch_redirect_response=False)
        self.client.force_login(
            membre("Enzo", statut_inscription=get_user_model().StatutInscription.EN_ATTENTE)
        )
        self.assertNotEqual(self.client.get(INVITER).status_code, 200)

    def test_l_invitation_part_au_nom_du_membre_avec_son_mot(self):
        reponse = self.inviter(" Camarade@Exemple.test ", "On se retrouve ?")
        self.assertContains(reponse, REPONSE)
        self.assertEqual(len(mail.outbox), 1)
        courrier = mail.outbox[0]
        self.assertEqual(courrier.to, ["camarade@exemple.test"])
        self.assertIn("Alice Test vous invite", courrier.subject)
        self.assertIn("« On se retrouve ? »", courrier.body)
        self.assertIn(settings.ADRESSE_DU_SITE + reverse("account_signup"), courrier.body)
        self.assertIn(settings.ADRESSE_DU_SITE + reverse("membres:connexion"), courrier.body)
        # L'invitation apparaît dans la liste du membre, et seulement dans la sienne.
        self.assertContains(reponse, "camarade@exemple.test")
        self.client.force_login(membre("Bruno"))
        self.assertNotContains(self.client.get(INVITER), "camarade@exemple.test")

    def test_une_adresse_ne_recoit_jamais_deux_invitations(self):
        self.inviter("camarade@exemple.test")
        self.client.force_login(membre("Bruno"))
        reponse = self.inviter("camarade@exemple.test")
        # La même réponse : Bruno n'apprend pas que l'adresse a déjà été invitée.
        self.assertContains(reponse, REPONSE)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(Invitation.objects.count(), 1)

    def test_un_membre_deja_inscrit_ne_recoit_rien_et_la_page_ne_le_dit_pas(self):
        membre("Chloe")
        reponse = self.inviter("CHLOE@exemple.test")
        self.assertContains(reponse, REPONSE)
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(Invitation.objects.exists())

    def test_un_compte_importe_jamais_active_est_invite_puis_marque_arrive(self):
        dormant = membre("Dan", compte_active=False)
        reponse = self.inviter(dormant.email)
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotContains(reponse, "A rejoint le réseau")
        dormant.compte_active = True
        dormant.save()
        self.assertContains(self.client.get(INVITER), "A rejoint le réseau")

    def test_le_nombre_d_invitations_par_jour_est_limite(self):
        for rang in range(INVITATIONS_PAR_JOUR):
            Invitation.objects.create(invitant=self.alice, email=f"invite{rang}@exemple.test")
        self.assertContains(self.client.get(INVITER), "toutes vos invitations du jour")
        reponse = self.inviter("un-de-trop@exemple.test")
        self.assertContains(reponse, "Revenez demain")
        self.assertEqual(len(mail.outbox), 0)

    def test_l_annuaire_propose_d_inviter(self):
        self.assertContains(self.client.get(reverse("membres:annuaire")), INVITER)
