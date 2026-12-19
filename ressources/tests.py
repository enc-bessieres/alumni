"""Les ressources (#74). Membres et ressources inventés (règle 1)."""

import tempfile

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.shortcuts import resolve_url
from django.test import TestCase, override_settings
from django.urls import reverse

from .exemples import creer_exemples
from .models import Categorie, Ressource

LISTE = reverse("ressources:liste")
PROPOSER = reverse("ressources:proposer")


def membre(prenom="Alice"):
    Membre = get_user_model()
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test",
        "motdepasse-factice",
        prenom=prenom,
        nom="Test",
        statut_inscription=Membre.StatutInscription.VALIDEE,
    )


class RessourcesTests(TestCase):
    def setUp(self):
        self.emploi = Categorie.objects.create(nom="Emploi")
        self.etudes = Categorie.objects.create(nom="Études")
        self.guide = Ressource.objects.create(
            titre="Guide du CV",
            categorie=self.emploi,
            lien="https://exemple.test/cv",
            description="Pour réussir sa candidature.",
            publiee=True,
        )
        self.master = Ressource.objects.create(
            titre="Choisir son master",
            categorie=self.etudes,
            lien="https://www.youtube.com/watch?v=abcdefghijk",
            publiee=True,
            a_la_une=True,
        )
        self.brouillon = Ressource.objects.create(
            titre="Pas encore prête", categorie=self.emploi, lien="https://exemple.test/x"
        )
        self.alice = membre()
        self.client.force_login(self.alice)

    def titres(self, **parametres):
        return [r.titre for r in self.client.get(LISTE, parametres).context["ressources"]]

    def test_un_visiteur_est_renvoye_vers_la_connexion(self):
        self.client.logout()
        connexion = resolve_url(settings.LOGIN_URL)
        for adresse in (LISTE, PROPOSER, reverse("ressources:ouvrir", args=[self.guide.pk])):
            self.assertRedirects(
                self.client.get(adresse),
                f"{connexion}?next={adresse}",
                fetch_redirect_response=False,
            )

    def test_une_ressource_non_publiee_n_apparait_pas(self):
        self.assertEqual(self.titres(), ["Choisir son master", "Guide du CV"])
        ouvrir = reverse("ressources:ouvrir", args=[self.brouillon.pk])
        self.assertEqual(self.client.get(ouvrir).status_code, 404)

    def test_le_filtre_par_categorie_et_la_recherche(self):
        self.assertEqual(self.titres(categorie=self.emploi.pk), ["Guide du CV"])
        self.assertEqual(self.titres(q="candidature"), ["Guide du CV"])
        self.assertEqual(self.titres(q="master", categorie=self.emploi.pk), [])
        self.assertEqual(len(self.titres(categorie="abc")), 2)

    def test_la_page_montre_les_cartes_les_pastilles_et_la_une(self):
        reponse = self.client.get(LISTE)
        self.assertContains(reponse, "ressource--video ressource--une")
        self.assertContains(reponse, "ressource--site")
        self.assertContains(reponse, "Emploi <span>1</span>")
        self.assertContains(reponse, "Site web · exemple.test")
        self.assertNotContains(reponse, "{#")
        # Avec un filtre, plus de mise en avant ; HTMX ne reçoit que la liste.
        partiel = self.client.get(
            LISTE, {"categorie": self.etudes.pk}, headers={"HX-Request": "true"}
        )
        self.assertTemplateNotUsed(partiel, "base.html")
        self.assertNotContains(partiel, "ressource--une")

    def test_ouvrir_compte_la_consultation_et_mene_au_lien(self):
        ouvrir = reverse("ressources:ouvrir", args=[self.guide.pk])
        reponse = self.client.get(ouvrir)
        self.assertRedirects(reponse, "https://exemple.test/cv", fetch_redirect_response=False)
        self.client.get(ouvrir)
        self.guide.refresh_from_db()
        self.assertEqual(self.guide.consultations, 2)
        self.assertContains(self.client.get(LISTE), "2 consultations")

    def test_un_membre_propose_un_lien_qui_attend_la_validation(self):
        reponse = self.client.post(
            PROPOSER,
            {"titre": "Simulateur", "categorie": self.emploi.pk, "lien": "https://exemple.test/s"},
        )
        self.assertRedirects(reponse, LISTE)
        proposee = Ressource.objects.get(titre="Simulateur")
        self.assertEqual((proposee.publiee, proposee.proposee_par), (False, self.alice))
        self.assertNotIn("Simulateur", self.titres())
        sans_lien = self.client.post(PROPOSER, {"titre": "Vide", "categorie": self.emploi.pk})
        self.assertEqual(sans_lien.status_code, 200)
        self.assertFalse(Ressource.objects.filter(titre="Vide").exists())

    def test_un_document_est_envoye_par_la_vue_et_seulement_a_un_membre(self):
        with tempfile.TemporaryDirectory() as dossier, override_settings(MEDIA_ROOT=dossier):
            pdf = Ressource.objects.create(
                titre="Plaquette",
                categorie=self.emploi,
                fichier=SimpleUploadedFile("plaquette.pdf", b"%PDF-1.4 factice"),
                publiee=True,
            )
            ouvrir = reverse("ressources:ouvrir", args=[pdf.pk])
            reponse = self.client.get(ouvrir)
            # Le document lui-même, pas une redirection vers /media/ : l'adresse reste privée.
            self.assertEqual(reponse.status_code, 200)
            self.assertEqual(b"".join(reponse.streaming_content), b"%PDF-1.4 factice")
            self.client.logout()
            self.assertEqual(self.client.get(ouvrir).status_code, 302)

    def test_une_ressource_est_un_lien_ou_un_document_et_connait_sa_sorte(self):
        self.assertEqual((self.guide.sorte, self.master.sorte), ("site", "video"))
        pdf = Ressource(
            titre="Plaquette",
            categorie=self.emploi,
            fichier=SimpleUploadedFile("plaquette.pdf", b"%PDF-1.4"),
        )
        pdf.full_clean()
        self.assertEqual((pdf.sorte, pdf.source, pdf.action), ("pdf", "PDF", "Télécharger"))
        with self.assertRaises(ValidationError):
            Ressource(titre="Rien", categorie=self.emploi).full_clean()
        with self.assertRaises(ValidationError):
            Ressource(
                titre="Programme",
                categorie=self.emploi,
                fichier=SimpleUploadedFile("programme.exe", b"MZ"),
            ).full_clean()

    def test_le_menu_mene_a_la_page_et_les_exemples_se_rejouent(self):
        self.assertContains(self.client.get(LISTE), f'href="{LISTE}" aria-current="page"')
        self.assertEqual(creer_exemples(), creer_exemples())
        self.assertEqual(Ressource.objects.filter(titre__endswith="(exemple)").count(), 5)
