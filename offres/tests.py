from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from referentiels.models import TypeDeContrat

from .models import Offre


class OffreModeleTests(TestCase):
    def test_une_offre_sans_statut_est_en_attente(self):
        contrat = TypeDeContrat.objects.create(nom="Contrat de test")
        offre = Offre.objects.create(
            titre="Développeuse web",
            organisation="Entreprise de test",
            type_de_contrat=contrat,
            lieu="Paris",
            description="<p>Description de test</p>",
            email_contact="contact@example.org",
        )
        self.assertEqual(offre.statut, Offre.Statut.EN_ATTENTE)


class OffreAdminTests(TestCase):
    def creer_membre(self, email):
        Membre = get_user_model()
        return Membre.objects.create_user(
            email=email,
            password="mot-de-passe-de-test",
            prenom="Test",
            nom="Membre",
            categorie=Membre.Categorie.ADMINISTRATIF,
            statut_inscription=Membre.StatutInscription.VALIDEE,
            is_staff=True,
        )

    def test_un_administrateur_peut_ajouter_une_offre(self):
        membre = self.creer_membre("admin@example.org")
        membre.groups.add(Group.objects.get(name="Administrateur"))
        self.client.force_login(membre)
        reponse = self.client.get(reverse("admin:offres_offre_add"))
        self.assertEqual(reponse.status_code, 200)

    def test_un_membre_sans_groupe_ne_peut_pas_ajouter_une_offre(self):
        membre = self.creer_membre("simple@example.org")
        self.client.force_login(membre)
        reponse = self.client.get(reverse("admin:offres_offre_add"))
        self.assertEqual(reponse.status_code, 403)


class OffreVuesTests(TestCase):
    def setUp(self):
        Membre = get_user_model()
        self.membre = Membre.objects.create_user(
            email="membre@example.org",
            password="mot-de-passe-de-test",
            prenom="Test",
            nom="Membre",
            categorie=Membre.Categorie.ALUMNI,
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        contrat = TypeDeContrat.objects.create(nom="Contrat de test")
        champs = dict(
            organisation="Entreprise de test",
            type_de_contrat=contrat,
            lieu="Paris",
            description="<p>Description</p>",
            email_contact="contact@example.org",
        )
        self.publiee = Offre.objects.create(
            titre="Offre publiée", statut=Offre.Statut.PUBLIEE, **champs
        )
        self.en_attente = Offre.objects.create(titre="Offre en attente", **champs)

    def test_un_visiteur_est_renvoye_vers_la_connexion(self):
        reponse = self.client.get(reverse("offres:liste"))
        self.assertEqual(reponse.status_code, 302)

    def test_la_liste_montre_seulement_les_offres_publiees(self):
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("offres:liste"))
        self.assertContains(reponse, "Offre publiée")
        self.assertNotContains(reponse, "Offre en attente")

    def test_la_page_d_une_offre_publiee_s_affiche(self):
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("offres:detail", args=[self.publiee.pk]))
        self.assertEqual(reponse.status_code, 200)

    def test_une_offre_en_attente_renvoie_404(self):
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("offres:detail", args=[self.en_attente.pk]))
        self.assertEqual(reponse.status_code, 404)

    def test_une_offre_dont_la_date_limite_est_passee_disparait(self):
        Offre.objects.filter(pk=self.publiee.pk).update(
            date_limite=timezone.localdate() - timedelta(days=1)
        )
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("offres:liste"))
        self.assertNotContains(reponse, "Offre publiée")
        reponse = self.client.get(reverse("offres:detail", args=[self.publiee.pk]))
        self.assertEqual(reponse.status_code, 404)


class OffreFiltresTests(TestCase):
    def setUp(self):
        Membre = get_user_model()
        self.membre = Membre.objects.create_user(
            email="filtres@example.org",
            password="mot-de-passe-de-test",
            prenom="Test",
            nom="Filtres",
            categorie=Membre.Categorie.ALUMNI,
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        self.cdi = TypeDeContrat.objects.create(nom="CDI de test")
        self.alternance = TypeDeContrat.objects.create(nom="Alternance de test")
        self.client.force_login(self.membre)

    def creer(self, titre, contrat, lieu, **champs):
        return Offre.objects.create(
            titre=titre,
            organisation=champs.pop("organisation", "Entreprise de test"),
            type_de_contrat=contrat,
            lieu=lieu,
            description="<p>Description</p>",
            email_contact="contact@example.org",
            statut=champs.pop("statut", Offre.Statut.PUBLIEE),
            **champs,
        )

    def liste(self, **parametres):
        return self.client.get(reverse("offres:liste"), parametres)

    def test_developpeur_trouve_developpeur_web(self):
        self.creer("Développeur web", self.cdi, "Paris")
        self.creer("Comptable", self.cdi, "Paris")
        reponse = self.liste(q="developpeur")
        self.assertContains(reponse, "Développeur web")
        self.assertNotContains(reponse, "Comptable")

    def test_le_mot_cle_cherche_aussi_dans_l_organisation(self):
        self.creer("Poste A", self.cdi, "Paris", organisation="Atelier Numérique")
        self.creer("Poste B", self.cdi, "Paris", organisation="Autre société")
        reponse = self.liste(q="atelier numerique")
        self.assertContains(reponse, "Poste A")
        self.assertNotContains(reponse, "Poste B")

    def test_type_de_contrat_et_lieu_se_combinent(self):
        self.creer("Alternance à Paris", self.alternance, "Paris")
        self.creer("Alternance à Lyon", self.alternance, "Lyon")
        self.creer("CDI à Paris", self.cdi, "Paris")
        reponse = self.liste(contrat=self.alternance.pk, lieu="paris")
        self.assertContains(reponse, "Alternance à Paris")
        self.assertNotContains(reponse, "Alternance à Lyon")
        self.assertNotContains(reponse, "CDI à Paris")

    def test_une_valeur_invalide_ne_provoque_pas_d_erreur(self):
        self.creer("Offre visible", self.cdi, "Paris")
        reponse = self.liste(contrat="abc", q="x" * 300, page="zzz")
        self.assertEqual(reponse.status_code, 200)

    def test_une_offre_non_publiee_n_apparait_jamais(self):
        self.creer("Développeur caché", self.cdi, "Paris", statut=Offre.Statut.EN_ATTENTE)
        reponse = self.liste(q="developpeur")
        self.assertNotContains(reponse, "Développeur caché")

    def test_htmx_renvoie_seulement_la_liste(self):
        self.creer("Offre HTMX", self.cdi, "Paris")
        reponse = self.client.get(reverse("offres:liste"), headers={"HX-Request": "true"})
        self.assertContains(reponse, "Offre HTMX")
        self.assertNotContains(reponse, "<h1>")


class OffreDepotTests(TestCase):
    def setUp(self):
        self.auteur = self.creer_membre("auteur@example.org")
        self.autre = self.creer_membre("autre@example.org")
        self.contrat = TypeDeContrat.objects.create(nom="Contrat de dépôt")
        self.client.force_login(self.auteur)

    def creer_membre(self, email, statut="VALIDEE"):
        Membre = get_user_model()
        return Membre.objects.create_user(
            email=email,
            password="mot-de-passe-de-test",
            prenom="Test",
            nom="Membre",
            categorie=Membre.Categorie.ALUMNI,
            statut_inscription=Membre.StatutInscription[statut],
        )

    def saisie(self, **champs):
        """Ce que le membre remplit dans le formulaire."""
        return {
            "titre": "Offre saisie",
            "organisation": "Entreprise de test",
            "type_de_contrat": self.contrat.pk,
            "lieu": "Paris",
            "description": "<p>Description</p>",
            "experience": Offre.Experience.DEBUTANT,
            "email_contact": "contact@example.org",
            **champs,
        }

    def creer_offre(self, statut, auteur=None, titre="Offre existante"):
        return Offre.objects.create(
            titre=titre,
            organisation="Entreprise de test",
            type_de_contrat=self.contrat,
            lieu="Paris",
            description="<p>Description</p>",
            email_contact="contact@example.org",
            auteur=auteur or self.auteur,
            statut=statut,
        )

    def test_un_visiteur_est_renvoye_vers_la_connexion(self):
        self.client.logout()
        for nom in ["deposer", "mes_offres"]:
            self.assertEqual(self.client.get(reverse(f"offres:{nom}")).status_code, 302)

    def test_un_membre_non_valide_ne_peut_pas_deposer(self):
        self.client.force_login(self.creer_membre("attente@example.org", "EN_ATTENTE"))
        reponse = self.client.post(reverse("offres:deposer"), self.saisie())
        self.assertEqual(reponse.status_code, 403)
        self.assertFalse(Offre.objects.exists())

    def test_le_formulaire_s_affiche(self):
        self.assertContains(self.client.get(reverse("offres:deposer")), "Déposer une offre")

    def test_un_formulaire_incomplet_n_enregistre_rien(self):
        for saisie in [{}, self.saisie(titre="")]:
            reponse = self.client.post(reverse("offres:deposer"), saisie)
            self.assertEqual(reponse.status_code, 200)
        self.assertFalse(Offre.objects.exists())

    def test_le_statut_et_l_auteur_envoyes_a_la_main_sont_ignores(self):
        saisie = self.saisie(statut=Offre.Statut.PUBLIEE, auteur=self.autre.pk)
        reponse = self.client.post(reverse("offres:deposer"), saisie)
        self.assertRedirects(reponse, reverse("offres:mes_offres"))
        offre = Offre.objects.get()
        self.assertEqual(offre.statut, Offre.Statut.EN_ATTENTE)
        self.assertEqual(offre.auteur, self.auteur)

    def test_une_offre_deposee_n_apparait_pas_dans_la_liste_publique(self):
        self.client.post(reverse("offres:deposer"), self.saisie())
        self.assertContains(self.client.get(reverse("offres:mes_offres")), "Offre saisie")
        self.assertNotContains(self.client.get(reverse("offres:liste")), "Offre saisie")

    def test_mes_offres_montre_seulement_les_miennes_avec_leur_statut(self):
        self.creer_offre(Offre.Statut.REFUSEE, titre="Offre de moi")
        self.creer_offre(Offre.Statut.PUBLIEE, titre="Offre de mon voisin", auteur=self.autre)
        reponse = self.client.get(reverse("offres:mes_offres"))
        self.assertContains(reponse, "Offre de moi")
        self.assertContains(reponse, "Refusée")
        self.assertNotContains(reponse, "Offre de mon voisin")

    def test_l_offre_en_attente_d_un_autre_est_introuvable(self):
        offre = self.creer_offre(Offre.Statut.EN_ATTENTE, auteur=self.autre)
        url = reverse("offres:modifier", args=[offre.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, self.saisie()).status_code, 404)
        detail = reverse("offres:detail", args=[offre.pk])
        self.assertEqual(self.client.get(detail).status_code, 404)
        offre.refresh_from_db()
        self.assertEqual(offre.titre, "Offre existante")

    def test_l_auteur_modifie_son_offre_en_attente(self):
        offre = self.creer_offre(Offre.Statut.EN_ATTENTE)
        url = reverse("offres:modifier", args=[offre.pk])
        self.assertContains(self.client.get(url), "Offre existante")
        self.client.post(url, self.saisie(statut=Offre.Statut.PUBLIEE))
        offre.refresh_from_db()
        self.assertEqual(offre.titre, "Offre saisie")
        self.assertEqual(offre.statut, Offre.Statut.EN_ATTENTE)

    def test_une_offre_deja_relue_ne_se_modifie_plus(self):
        for statut in [Offre.Statut.PUBLIEE, Offre.Statut.REFUSEE, Offre.Statut.POURVUE]:
            with self.subTest(statut=statut):
                offre = self.creer_offre(statut)
                url = reverse("offres:modifier", args=[offre.pk])
                self.assertEqual(self.client.post(url, self.saisie()).status_code, 403)
                offre.refresh_from_db()
                self.assertEqual(offre.titre, "Offre existante")
                self.assertEqual(offre.statut, statut)

    def test_l_auteur_marque_son_offre_publiee_comme_pourvue(self):
        offre = self.creer_offre(Offre.Statut.PUBLIEE)
        url = reverse("offres:marquer_pourvue", args=[offre.pk])
        self.assertContains(self.client.get(reverse("offres:mes_offres")), url)
        self.assertEqual(self.client.get(url).status_code, 405)  # un simple lien ne suffit pas
        self.client.post(url)
        offre.refresh_from_db()
        self.assertEqual(offre.statut, Offre.Statut.POURVUE)
        self.assertNotContains(self.client.get(reverse("offres:liste")), "Offre existante")

    def test_on_ne_marque_pourvue_ni_l_offre_d_un_autre_ni_une_offre_en_attente(self):
        cas = [
            (self.creer_offre(Offre.Statut.PUBLIEE, auteur=self.autre), 404),
            (self.creer_offre(Offre.Statut.EN_ATTENTE), 403),
        ]
        for offre, code in cas:
            reponse = self.client.post(reverse("offres:marquer_pourvue", args=[offre.pk]))
            self.assertEqual(reponse.status_code, code)
            offre.refresh_from_db()
            self.assertNotEqual(offre.statut, Offre.Statut.POURVUE)

    def test_une_date_limite_passee_est_refusee(self):
        hier = timezone.localdate() - timedelta(days=1)
        reponse = self.client.post(reverse("offres:deposer"), self.saisie(date_limite=hier))
        self.assertContains(reponse, "La date limite est déjà passée.")
        self.assertFalse(Offre.objects.exists())
