"""
Le retour d'expérience en fin de relation de mentorat. Membres inventés (règle 1).
"""

from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .models import Relation, RetourExperience
from .test_relations import MES_RELATIONS, creer_membre, declarer_mentor


class RetourExperienceTests(TestCase):
    """Bruno a accompagné Ines ; la relation est terminée."""

    def setUp(self):
        self.bruno = creer_membre("Bruno")
        self.ines = creer_membre("Ines")
        declarer_mentor(self.bruno)
        self.relation = Relation.objects.create(
            mentor=self.bruno, mentore=self.ines, message="Bonjour", statut="terminee"
        )
        self.adresse = reverse("mentorat:retour", args=[self.relation.pk])

    def test_mes_relations_propose_le_retour_d_une_relation_terminee(self):
        self.client.force_login(self.ines)

        reponse = self.client.get(MES_RELATIONS)

        self.assertContains(reponse, self.adresse)

    def test_le_mentor_et_le_mentore_laissent_chacun_un_retour(self):
        for membre in (self.ines, self.bruno):
            with self.subTest(membre=membre.prenom):
                self.client.force_login(membre)

                reponse = self.client.post(self.adresse, {"texte": "Très utile, merci."})

                self.assertRedirects(reponse, MES_RELATIONS)
        self.assertEqual(RetourExperience.objects.filter(relation=self.relation).count(), 2)

    def test_un_seul_retour_par_membre_et_le_formulaire_disparait(self):
        self.client.force_login(self.ines)
        self.client.post(self.adresse, {"texte": "Premier retour"})

        self.client.post(self.adresse, {"texte": "Second retour"})
        reponse = self.client.get(MES_RELATIONS)

        self.assertEqual(RetourExperience.objects.get().texte, "Premier retour")
        self.assertNotContains(reponse, self.adresse)
        self.assertContains(reponse, "votre retour d'expérience a été transmis")

    def test_pas_de_retour_sur_une_relation_en_cours_ni_par_un_autre_membre(self):
        Relation.objects.filter(pk=self.relation.pk).update(statut="acceptee")
        self.client.force_login(self.ines)
        en_cours = self.client.post(self.adresse, {"texte": "Trop tôt"})

        Relation.objects.filter(pk=self.relation.pk).update(statut="terminee")
        self.client.force_login(creer_membre("Chloe"))
        autre = self.client.post(self.adresse, {"texte": "Je n'y étais pas"})

        self.assertEqual((en_cours.status_code, autre.status_code), (404, 404))
        self.assertFalse(RetourExperience.objects.exists())

    def test_l_administrateur_lit_les_retours_sur_la_relation(self):
        RetourExperience.objects.create(relation=self.relation, auteur=self.ines, texte="Merci")
        admin = creer_membre("Admin")
        admin.is_staff = True
        admin.save()
        admin.groups.add(Group.objects.get(name="Administrateur"))
        self.client.force_login(admin)

        reponse = self.client.get(
            reverse("admin:mentorat_relation_change", args=[self.relation.pk])
        )

        self.assertContains(reponse, "Merci")
