from django.test import TestCase
from django.urls import reverse

from referentiels.models import TypeDeContrat

from .models import Offre
from .tests_alertes import membre

ENREGISTREES = reverse("offres:enregistrees")


class OffresEnregistreesTests(TestCase):
    def setUp(self):
        self.alice, self.bruno = membre("Alice"), membre("Bruno")
        self.offre = Offre.objects.create(
            titre="Développeur web",
            organisation="Exemple SA",
            lieu="Paris",
            description="<p>Texte</p>",
            email_contact="contact@exemple.test",
            type_de_contrat=TypeDeContrat.objects.create(nom="Stage factice"),
            statut=Offre.Statut.PUBLIEE,
        )
        self.enregistrer = reverse("offres:enregistrer", args=[self.offre.pk])
        self.detail = reverse("offres:detail", args=[self.offre.pk])
        self.client.force_login(self.alice)

    def test_le_bouton_enregistre_puis_retire(self):
        self.assertContains(self.client.get(self.detail), "☆ Enregistrer cette offre")
        self.assertRedirects(self.client.post(self.enregistrer), self.detail)
        self.assertContains(self.client.get(self.detail), "★ Enregistrée")
        self.assertContains(self.client.get(ENREGISTREES), "Développeur web")
        self.assertContains(self.client.get(reverse("offres:liste")), "★ Enregistrée")
        self.client.post(self.enregistrer)
        self.assertFalse(self.alice.offres_enregistrees.exists())

    def test_seulement_en_post_et_chacun_sa_liste(self):
        self.assertEqual(self.client.get(self.enregistrer).status_code, 405)
        self.client.post(self.enregistrer)
        self.client.force_login(self.bruno)
        self.assertNotContains(self.client.get(ENREGISTREES), "Développeur web")
        self.assertContains(self.client.get(self.detail), "☆ Enregistrer cette offre")

    def test_une_offre_pas_publiee_ne_s_enregistre_pas(self):
        Offre.objects.filter(pk=self.offre.pk).update(statut=Offre.Statut.EN_ATTENTE)
        self.assertEqual(self.client.post(self.enregistrer).status_code, 404)
        self.assertFalse(self.alice.offres_enregistrees.exists())

    def test_une_offre_pourvue_reste_listee_et_se_retire(self):
        self.client.post(self.enregistrer)
        Offre.objects.filter(pk=self.offre.pk).update(statut=Offre.Statut.POURVUE)
        page = self.client.get(ENREGISTREES)
        self.assertContains(page, "Pourvue")
        # Plus de lien vers une page qui n'existe plus.
        self.assertNotContains(page, f'href="{self.detail}"')
        retour = self.client.post(self.enregistrer, {"retour": "liste"})
        self.assertRedirects(retour, ENREGISTREES)
        self.assertFalse(self.alice.offres_enregistrees.exists())
