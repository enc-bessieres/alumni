"""
Notifications dans le site : la liste, l'ouverture, « tout marquer comme lu », la pastille,
et le premier usage, le mentorat. Membres inventés (règle 1).
"""

from django.test import TestCase
from django.urls import reverse

from membres.models import Membre
from mentorat.models import ProfilMentorat, Relation

from .models import Notification, notifier

LISTE = reverse("notifications:liste")
MES_RELATIONS = reverse("mentorat:mes_relations")


def creer_membre(prenom):
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test",
        "motdepasse-de-test",
        prenom=prenom,
        nom="Test",
        categorie=Membre.Categorie.ALUMNI,
        statut_inscription=Membre.StatutInscription.VALIDEE,
    )


def ouvrir(notification):
    return reverse("notifications:ouvrir", args=[notification.pk])


class NotificationsTests(TestCase):
    def setUp(self):
        self.ines = creer_membre("Ines")
        self.bruno = creer_membre("Bruno")
        self.client.force_login(self.ines)

    def test_la_liste_montre_seulement_mes_notifications(self):
        notifier(self.ines, "Pour Ines", "/mentorat/")
        notifier(self.bruno, "Pour Bruno", "/mentorat/")

        reponse = self.client.get(LISTE)

        self.assertContains(reponse, "Pour Ines")
        self.assertNotContains(reponse, "Pour Bruno")

    def test_une_notification_non_lue_est_annoncee(self):
        notifier(self.ines, "Pour Ines", "/mentorat/")

        self.assertContains(self.client.get(LISTE), "Non lue : </span>Pour Ines")

    def test_ouvrir_marque_lue_et_mene_a_la_page(self):
        notification = notifier(self.ines, "Pour Ines", MES_RELATIONS)

        reponse = self.client.post(ouvrir(notification))

        self.assertRedirects(reponse, MES_RELATIONS)
        notification.refresh_from_db()
        self.assertTrue(notification.lue)

    def test_ouvrir_demande_un_post(self):
        notification = notifier(self.ines, "Pour Ines", MES_RELATIONS)

        self.assertEqual(self.client.get(ouvrir(notification)).status_code, 405)
        notification.refresh_from_db()
        self.assertFalse(notification.lue)

    def test_on_ne_peut_pas_ouvrir_la_notification_d_un_autre(self):
        notification = notifier(self.bruno, "Pour Bruno", MES_RELATIONS)

        self.assertEqual(self.client.post(ouvrir(notification)).status_code, 404)
        notification.refresh_from_db()
        self.assertFalse(notification.lue)

    def test_un_lien_vers_un_autre_site_n_est_pas_suivi(self):
        notification = notifier(self.ines, "Piège", "https://exemple.test/ailleurs")

        self.assertRedirects(self.client.post(ouvrir(notification)), LISTE)

    def test_tout_marquer_comme_lu(self):
        notifier(self.ines, "Une", "/mentorat/")
        notifier(self.ines, "Deux", "/mentorat/")
        autre = notifier(self.bruno, "Pour Bruno", "/mentorat/")

        self.assertRedirects(self.client.post(reverse("notifications:tout_lire")), LISTE)

        self.assertFalse(Notification.objects.filter(destinataire=self.ines, lue_le=None))
        autre.refresh_from_db()
        self.assertFalse(autre.lue)

    def test_un_visiteur_est_renvoye_a_la_connexion(self):
        self.client.logout()

        reponse = self.client.get(LISTE)

        self.assertEqual(reponse.status_code, 302)
        self.assertIn(reverse("membres:connexion"), reponse["Location"])

    def test_le_menu_du_compte_compte_les_non_lues(self):
        notifier(self.ines, "Une", "/mentorat/")
        notifier(self.ines, "Deux", "/mentorat/")

        reponse = self.client.get(LISTE)

        self.assertContains(reponse, f'href="{LISTE}"')
        self.assertContains(reponse, '2<span class="visuellement-cache"> non lues</span>')


class NotificationsDuMentoratTests(TestCase):
    """Ines demande à Bruno, mentor, de l'accompagner."""

    def setUp(self):
        self.ines = creer_membre("Ines")
        self.bruno = creer_membre("Bruno")
        ProfilMentorat.objects.create(membre=self.bruno, role=ProfilMentorat.Role.MENTOR)

    def test_le_mentor_est_prevenu_d_une_demande(self):
        self.client.force_login(self.ines)

        self.client.post(
            reverse("mentorat:solliciter", args=[self.bruno.pk]), {"message": "Bonjour"}
        )

        notification = Notification.objects.get()
        self.assertEqual(notification.destinataire, self.bruno)
        self.assertEqual(notification.texte, "Ines Test vous demande de l'accompagner.")
        self.assertEqual(notification.lien, MES_RELATIONS)

    def test_le_mentore_est_prevenu_de_la_reponse(self):
        for reponse, texte in [("accepter", "a accepté"), ("refuser", "a refusé")]:
            with self.subTest(reponse=reponse):
                Notification.objects.all().delete()
                Relation.objects.all().delete()
                relation = Relation.objects.create(
                    mentor=self.bruno, mentore=self.ines, message="Bonjour"
                )
                self.client.force_login(self.bruno)

                self.client.post(
                    reverse("mentorat:repondre", args=[relation.pk]), {"reponse": reponse}
                )

                notification = Notification.objects.get()
                self.assertEqual(notification.destinataire, self.ines)
                self.assertIn(texte, notification.texte)

    def test_l_autre_est_prevenu_de_la_fin_de_la_relation(self):
        relation = Relation.objects.create(
            mentor=self.bruno,
            mentore=self.ines,
            message="Bonjour",
            statut=Relation.Statut.ACCEPTEE,
        )
        self.client.force_login(self.ines)

        self.client.post(reverse("mentorat:terminer", args=[relation.pk]))

        notification = Notification.objects.get()
        self.assertEqual(notification.destinataire, self.bruno)
        self.assertEqual(notification.texte, "Ines Test a mis fin à votre relation de mentorat.")
