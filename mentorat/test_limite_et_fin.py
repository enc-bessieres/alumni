"""
Le mentorat (suite) : le nombre maximum de mentorés est respecté, et une relation acceptée
peut prendre fin. Membres inventés (règle 1).
"""

from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .models import ProfilMentorat, Relation
from .test_relations import MES_RELATIONS, creer_membre, declarer_mentor, solliciter


class LimiteDesMentoresTests(TestCase):
    """Bruno, mentor, accompagne un seul membre à la fois ; Ines puis Chloé le sollicitent."""

    def setUp(self):
        self.bruno = creer_membre("Bruno")
        self.ines = creer_membre("Ines")
        self.chloe = creer_membre("Chloe")
        declarer_mentor(self.bruno)  # nb_max_mentores = 1 par défaut
        self.premiere = Relation.objects.create(
            mentor=self.bruno, mentore=self.ines, message="Bonjour", statut="acceptee"
        )
        self.seconde = Relation.objects.create(
            mentor=self.bruno, mentore=self.chloe, message="Bonjour"
        )
        self.client.force_login(self.bruno)

    def accepter(self, relation):
        adresse = reverse("mentorat:repondre", args=[relation.pk])
        return self.client.post(adresse, {"reponse": "accepter"})

    def test_un_mentor_complet_ne_peut_pas_accepter(self):
        self.accepter(self.seconde)

        self.seconde.refresh_from_db()
        self.assertEqual(self.seconde.statut, Relation.Statut.EN_ATTENTE)

    def test_un_mentor_complet_peut_encore_refuser(self):
        adresse = reverse("mentorat:repondre", args=[self.seconde.pk])
        self.client.post(adresse, {"reponse": "refuser"})

        self.seconde.refresh_from_db()
        self.assertEqual(self.seconde.statut, Relation.Statut.REFUSEE)

    def test_en_augmentant_sa_limite_le_mentor_peut_accepter(self):
        ProfilMentorat.objects.filter(membre=self.bruno).update(nb_max_mentores=2)

        self.accepter(self.seconde)

        self.seconde.refresh_from_db()
        self.assertEqual(self.seconde.statut, Relation.Statut.ACCEPTEE)

    def test_un_ancien_mentor_ne_peut_plus_accepter(self):
        ProfilMentorat.objects.filter(membre=self.bruno).delete()
        self.premiere.delete()

        self.accepter(self.seconde)

        self.seconde.refresh_from_db()
        self.assertEqual(self.seconde.statut, Relation.Statut.EN_ATTENTE)

    def test_un_mentor_complet_n_est_plus_sollicite(self):
        noe = creer_membre("Noe")
        self.client.force_login(noe)

        liste = self.client.get(reverse("mentorat:liste"))
        envoi = self.client.post(solliciter(self.bruno), {"message": "Bonjour"})

        self.assertContains(liste, "Complet")
        self.assertNotContains(liste, solliciter(self.bruno))
        self.assertRedirects(envoi, reverse("mentorat:liste"))
        self.assertFalse(Relation.objects.filter(mentore=noe).exists())


class FinDeRelationTests(TestCase):
    """Ines est accompagnée par Bruno ; l'un ou l'autre met fin à la relation."""

    def setUp(self):
        self.bruno = creer_membre("Bruno")
        self.ines = creer_membre("Ines")
        declarer_mentor(self.bruno)
        self.relation = Relation.objects.create(
            mentor=self.bruno, mentore=self.ines, message="Bonjour", statut="acceptee"
        )
        self.adresse = reverse("mentorat:terminer", args=[self.relation.pk])

    def test_le_mentore_comme_le_mentor_peuvent_terminer(self):
        for membre in (self.ines, self.bruno):
            with self.subTest(membre=membre.prenom):
                Relation.objects.filter(pk=self.relation.pk).update(statut="acceptee")
                self.client.force_login(membre)

                reponse = self.client.post(self.adresse)

                self.assertRedirects(reponse, MES_RELATIONS)
                self.relation.refresh_from_db()
                self.assertEqual(self.relation.statut, Relation.Statut.TERMINEE)
                self.assertIsNotNone(self.relation.terminee_le)

    def test_un_autre_membre_ne_peut_pas_terminer(self):
        self.client.force_login(creer_membre("Chloe"))

        reponse = self.client.post(self.adresse)

        self.assertEqual(reponse.status_code, 404)
        self.relation.refresh_from_db()
        self.assertEqual(self.relation.statut, Relation.Statut.ACCEPTEE)

    def test_la_fin_libere_une_place_et_permet_une_nouvelle_demande(self):
        self.client.force_login(self.ines)
        self.client.post(self.adresse)

        reponse = self.client.post(solliciter(self.bruno), {"message": "De nouveau"})

        self.assertRedirects(reponse, MES_RELATIONS)
        self.assertEqual(Relation.objects.filter(statut=Relation.Statut.EN_ATTENTE).count(), 1)

    def test_mes_relations_propose_de_terminer(self):
        self.client.force_login(self.ines)

        reponse = self.client.get(MES_RELATIONS)

        self.assertContains(reponse, self.adresse)


class RelationsDansLeBackOfficeTests(TestCase):
    def test_l_administrateur_consulte_les_relations(self):
        administratrice = creer_membre("Admin")
        administratrice.is_staff = True
        administratrice.save()
        administratrice.groups.add(Group.objects.get(name="Administrateur"))
        self.client.force_login(administratrice)

        reponse = self.client.get(reverse("admin:mentorat_relation_changelist"))

        self.assertEqual(reponse.status_code, 200)
