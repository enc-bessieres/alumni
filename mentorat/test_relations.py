"""
Le mentorat : solliciter un mentor, qui accepte ou refuse.
Membres et messages inventés (règle 1).
"""

from django.test import TestCase
from django.urls import reverse

from membres.models import Membre

from .models import ProfilMentorat, Relation

MES_RELATIONS = reverse("mentorat:mes_relations")


def creer_membre(prenom, statut=Membre.StatutInscription.VALIDEE, visible=True):
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test",
        "motdepasse-de-test",
        prenom=prenom,
        nom="Test",
        categorie=Membre.Categorie.ALUMNI,
        statut_inscription=statut,
        visible_dans_annuaire=visible,
    )


def declarer_mentor(membre):
    return ProfilMentorat.objects.create(membre=membre, role=ProfilMentorat.Role.MENTOR)


def solliciter(membre):
    return reverse("mentorat:solliciter", args=[membre.pk])


class SolliciterTests(TestCase):
    """Ines cherche un mentor ; Bruno est mentor."""

    def setUp(self):
        self.ines = creer_membre("Ines")
        self.bruno = creer_membre("Bruno")
        declarer_mentor(self.bruno)
        self.client.force_login(self.ines)

    def test_la_liste_des_mentors_propose_de_solliciter(self):
        reponse = self.client.get(reverse("mentorat:liste"))

        self.assertContains(reponse, solliciter(self.bruno))

    def test_un_membre_sollicite_un_mentor(self):
        reponse = self.client.post(solliciter(self.bruno), {"message": "Bonjour Bruno"})

        self.assertRedirects(reponse, MES_RELATIONS)
        relation = Relation.objects.get()
        self.assertEqual((relation.mentor, relation.mentore), (self.bruno, self.ines))
        self.assertEqual(relation.statut, Relation.Statut.EN_ATTENTE)

    def test_un_membre_en_attente_ne_peut_pas_solliciter(self):
        self.client.force_login(creer_membre("Noe", Membre.StatutInscription.EN_ATTENTE))

        reponse = self.client.post(solliciter(self.bruno), {"message": "Bonjour"})

        self.assertEqual(reponse.status_code, 403)
        self.assertFalse(Relation.objects.exists())

    def test_on_ne_sollicite_ni_soi_meme_ni_un_non_mentor_ni_un_membre_masque(self):
        chloe = creer_membre("Chloe")
        masque = creer_membre("Masque", visible=False)
        declarer_mentor(masque)
        self.client.force_login(self.bruno)

        for membre in (self.bruno, chloe, masque):
            with self.subTest(membre=membre.prenom):
                reponse = self.client.post(solliciter(membre), {"message": "Bonjour"})
                self.assertEqual(reponse.status_code, 404)
        self.assertFalse(Relation.objects.exists())

    def test_pas_deux_demandes_en_cours_au_meme_mentor(self):
        self.client.post(solliciter(self.bruno), {"message": "Bonjour"})

        reponse = self.client.post(solliciter(self.bruno), {"message": "Encore moi"})

        self.assertRedirects(reponse, MES_RELATIONS)
        self.assertEqual(Relation.objects.count(), 1)


class RepondreTests(TestCase):
    """Bruno, mentor, répond à la demande d'Ines."""

    def setUp(self):
        self.ines = creer_membre("Ines")
        self.bruno = creer_membre("Bruno")
        declarer_mentor(self.bruno)
        self.relation = Relation.objects.create(
            mentor=self.bruno, mentore=self.ines, message="Pouvez-vous m'aider ?"
        )
        self.client.force_login(self.bruno)

    def repondre(self, reponse, relation=None):
        adresse = reverse("mentorat:repondre", args=[(relation or self.relation).pk])
        return self.client.post(adresse, {"reponse": reponse})

    def test_le_mentor_voit_la_demande_et_son_message(self):
        reponse = self.client.get(MES_RELATIONS)

        self.assertContains(reponse, "Pouvez-vous m&#x27;aider ?")
        self.assertContains(reponse, reverse("mentorat:repondre", args=[self.relation.pk]))

    def test_le_mentor_accepte(self):
        self.repondre("accepter")

        self.relation.refresh_from_db()
        self.assertEqual(self.relation.statut, Relation.Statut.ACCEPTEE)
        self.assertIsNotNone(self.relation.repondue_le)

    def test_le_mentor_refuse(self):
        self.repondre("refuser")

        self.relation.refresh_from_db()
        self.assertEqual(self.relation.statut, Relation.Statut.REFUSEE)

    def test_seul_le_mentor_repond_a_la_demande(self):
        self.client.force_login(self.ines)

        reponse = self.repondre("accepter")

        self.assertEqual(reponse.status_code, 404)
        self.relation.refresh_from_db()
        self.assertEqual(self.relation.statut, Relation.Statut.EN_ATTENTE)
