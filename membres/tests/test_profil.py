from django.conf import settings
from django.shortcuts import resolve_url
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from membres.models import Experience, Membre
from referentiels.models import Secteur

PROFIL = reverse("membres:profil")


def creer(prenom="Lea", nom="Martin", **champs):
    champs.setdefault("statut_inscription", Membre.StatutInscription.VALIDEE)
    return Membre.objects.create_user(
        f"{prenom}.{nom}@exemple.test".lower(),
        "motdepasse-de-test",
        prenom=prenom,
        nom=nom,
        **champs,
    )


def parcours(*experiences, initiales=0):
    """Les données envoyées par le formulaire du parcours (jeu de formulaires « parcours »)."""
    donnees = {
        "parcours-TOTAL_FORMS": str(len(experiences)),
        "parcours-INITIAL_FORMS": str(initiales),
        "parcours-MIN_NUM_FORMS": "0",
        "parcours-MAX_NUM_FORMS": "20",
    }
    for i, experience in enumerate(experiences):
        for champ, valeur in experience.items():
            donnees[f"parcours-{i}-{champ}"] = valeur
    return donnees


COMPTABLE = {"intitule": "Comptable", "organisation": "Cabinet Exemple Audit", "debut": "2018"}


class AccesProfilTests(TestCase):
    def test_un_visiteur_est_renvoye_vers_la_connexion(self):
        reponse = self.client.get(PROFIL)

        connexion = resolve_url(settings.LOGIN_URL)
        self.assertRedirects(reponse, f"{connexion}?next={PROFIL}", fetch_redirect_response=False)

    def test_un_membre_en_attente_complete_deja_son_parcours(self):
        # Décision 0005, précisée le 1er décembre (#152).
        lea = creer(statut_inscription=Membre.StatutInscription.EN_ATTENTE)
        self.client.force_login(lea)

        self.assertEqual(self.client.get(PROFIL).status_code, 200)
        self.client.post(PROFIL, parcours(COMPTABLE))
        self.assertTrue(lea.experiences.exists())

    def test_un_membre_refuse_recoit_une_403(self):
        self.client.force_login(creer(statut_inscription=Membre.StatutInscription.REFUSEE))

        self.assertEqual(self.client.get(PROFIL).status_code, 403)

    def test_la_zone_membre_mene_au_profil(self):
        self.client.force_login(creer())

        reponse = self.client.get(reverse("membres:annuaire"))

        self.assertContains(reponse, f'<a href="{PROFIL}">Profil</a>', html=True)


class ParcoursTests(TestCase):
    def setUp(self):
        self.membre = creer()
        self.client.force_login(self.membre)

    def test_ajouter_une_experience(self):
        reponse = self.client.post(PROFIL, parcours(COMPTABLE), follow=True)

        self.assertRedirects(reponse, PROFIL)
        self.assertContains(reponse, "Votre profil est enregistré.")
        experience = self.membre.experiences.get()
        self.assertEqual(str(experience), "Comptable — Cabinet Exemple Audit")
        self.assertTrue(experience.poste_actuel)  # pas d'année de fin

    def test_modifier_puis_supprimer_une_experience(self):
        experience = Experience.objects.create(membre=self.membre, **COMPTABLE)
        modifiee = {"id": str(experience.pk), **COMPTABLE, "fin": "2022"}

        self.client.post(PROFIL, parcours(modifiee, initiales=1))
        experience.refresh_from_db()
        self.assertEqual(experience.fin, 2022)

        self.client.post(PROFIL, parcours({**modifiee, "DELETE": "on"}, initiales=1))
        self.assertFalse(self.membre.experiences.exists())

    def test_les_annees_sont_controlees(self):
        annee_prochaine = str(timezone.now().year + 1)
        for erreur in [
            {**COMPTABLE, "fin": "2010"},  # fin avant le début
            {**COMPTABLE, "debut": annee_prochaine},  # début dans le futur
            {**COMPTABLE, "debut": "1900"},  # trop ancien
        ]:
            with self.subTest(erreur=erreur):
                reponse = self.client.post(PROFIL, parcours(erreur))

                self.assertEqual(reponse.status_code, 200)  # formulaire réaffiché
                self.assertFalse(reponse.context["parcours"].is_valid())
                self.assertFalse(self.membre.experiences.exists())

    def test_on_ne_peut_pas_modifier_l_experience_d_un_autre(self):
        autre = creer("Hugo", "Lefevre")
        sienne = Experience.objects.create(membre=autre, **COMPTABLE)

        # On envoie l'identifiant de l'expérience d'Hugo comme si c'était la nôtre.
        self.client.post(PROFIL, parcours({"id": str(sienne.pk), **COMPTABLE, "fin": "2019"}))
        self.client.post(
            PROFIL, parcours({"id": str(sienne.pk), **COMPTABLE, "DELETE": "on"}, initiales=1)
        )

        # L'expérience d'Hugo n'a pas bougé : ni modifiée, ni supprimée, ni rattachée à Léa.
        sienne.refresh_from_db()
        self.assertEqual(sienne.membre, autre)
        self.assertIsNone(sienne.fin)


class ParcoursSurLaFicheTests(TestCase):
    def test_le_parcours_apparait_sur_la_fiche(self):
        lea = creer()
        Experience.objects.create(membre=lea, **COMPTABLE, secteur="Comptabilité", lieu="Lyon")
        Experience.objects.create(
            membre=lea, intitule="Assistante", organisation="Studio Factice", debut=2014, fin=2017
        )
        self.client.force_login(creer("Ines", "Lecteur"))

        reponse = self.client.get(reverse("membres:fiche", args=[lea.pk]))

        contenu = " ".join(
            reponse.content.decode().split()
        )  # espaces et retours à la ligne réduits
        self.assertIn(
            '<strong>Comptable</strong>, <a href="/entreprises/cabinet-exemple-audit/">'
            "Cabinet Exemple Audit</a>",
            contenu,
        )
        self.assertIn("(2018 – aujourd'hui)", contenu)
        self.assertIn("(2014 – 2017)", contenu)
        self.assertContains(reponse, "<small>Comptabilité · Lyon</small>", html=True)
        # Une seule étiquette « fiche-categorie » : la catégorie sous le nom, pas le parcours.
        self.assertContains(reponse, 'class="fiche-categorie"', count=1)
        # Le poste actuel avant les anciens.
        self.assertLess(contenu.index("Comptable"), contenu.index("Assistante"))

    def test_une_experience_sans_annee_de_debut(self):
        # Le poste actuel repris de Datalumni n'a pas d'année de début (#214).
        lea = creer()
        Experience.objects.create(membre=lea, intitule="Comptable", organisation="Exemple SA")
        Experience.objects.create(
            membre=lea, intitule="Assistante", organisation="Studio Factice", fin=2017
        )
        self.client.force_login(creer("Ines", "Lecteur"))

        reponse = self.client.get(reverse("membres:fiche", args=[lea.pk]))

        contenu = " ".join(reponse.content.decode().split())
        self.assertIn(
            '<strong>Comptable</strong>, <a href="/entreprises/exemple-sa/">Exemple SA</a> '
            "(aujourd'hui)",
            contenu,
        )
        self.assertIn(  # rien après le nom : ni années, ni « aujourd'hui »
            '<strong>Assistante</strong>, <a href="/entreprises/studio-factice/">'
            "Studio Factice</a> </li>",
            contenu,
        )
        self.assertNotIn("None", contenu)


class ParcoursSansAnneeTests(TestCase):
    """L'année de début, facultative en base pour le poste repris de Datalumni (#214)."""

    def setUp(self):
        self.membre = creer()
        self.client.force_login(self.membre)
        self.repris = Experience.objects.create(
            membre=self.membre, intitule="Comptable", organisation="Exemple SA"
        )

    def test_le_membre_importe_enregistre_son_profil_sans_inventer_d_annee(self):
        ligne_reprise = {
            "id": str(self.repris.pk),
            "intitule": "Comptable",
            "organisation": "Exemple SA",
        }

        reponse = self.client.post(PROFIL, parcours(ligne_reprise, initiales=1), follow=True)

        self.assertContains(reponse, "Votre profil est enregistré.")
        self.assertContains(reponse, "Reprise de Datalumni sans année")
        self.repris.refresh_from_db()
        self.assertIsNone(self.repris.debut)

    def test_l_annee_reste_obligatoire_pour_une_nouvelle_ligne(self):
        nouvelle = {"intitule": "Assistante", "organisation": "Studio Factice"}

        reponse = self.client.post(PROFIL, parcours(nouvelle))

        self.assertFalse(reponse.context["parcours"].is_valid())
        self.assertEqual(self.membre.experiences.count(), 1)

    def test_on_ne_peut_pas_effacer_l_annee_d_une_ligne_qui_en_a_une(self):
        experience = Experience.objects.create(membre=self.membre, **COMPTABLE)
        effacee = {"id": str(experience.pk), **COMPTABLE, "debut": ""}

        reponse = self.client.post(PROFIL, parcours(effacee, initiales=1))

        self.assertFalse(reponse.context["parcours"].is_valid())
        experience.refresh_from_db()
        self.assertEqual(experience.debut, 2018)


class SituationTests(TestCase):
    """Localisation, secteur et recherche d'opportunité : repris de Datalumni (#169)."""

    def setUp(self):
        self.ines = creer()
        self.client.force_login(self.ines)
        self.secteur = Secteur.objects.create(nom="Numérique")

    def envoyer(self, **situation):
        donnees = {f"situation-{cle}": valeur for cle, valeur in situation.items()}
        donnees.update(parcours())  # le parcours, vide, s'enregistre avec
        return self.client.post(PROFIL, donnees)

    def test_la_page_profil_propose_la_situation(self):
        page = self.client.get(PROFIL)
        self.assertContains(page, 'name="situation-localisation"')
        self.assertContains(page, 'name="situation-secteur"')
        self.assertContains(page, 'name="situation-recherche_opportunite"')
        self.assertNotContains(page, "visible_recruteurs")  # règle encore à décider

    def test_le_membre_enregistre_sa_situation(self):
        reponse = self.envoyer(
            localisation="Lyon", secteur=self.secteur.pk, recherche_opportunite="on"
        )
        self.assertRedirects(reponse, PROFIL)
        self.ines.refresh_from_db()
        self.assertEqual(
            (self.ines.localisation, self.ines.secteur, self.ines.recherche_opportunite),
            ("Lyon", self.secteur, True),
        )

    def test_la_fiche_montre_la_situation(self):
        self.envoyer(localisation="Lyon", secteur=self.secteur.pk, recherche_opportunite="on")
        fiche = self.client.get(reverse("membres:fiche", args=[self.ines.pk]))
        self.assertContains(fiche, "Lyon · Numérique")
        self.assertContains(fiche, "En recherche d'opportunité")

    def test_une_fiche_sans_situation_n_affiche_rien_de_vide(self):
        fiche = self.client.get(reverse("membres:fiche", args=[self.ines.pk]))
        self.assertNotContains(fiche, "En recherche d'opportunité")
        self.assertNotContains(fiche, " · </p>")

    def test_on_ne_change_pas_visible_recruteurs_par_le_profil(self):
        self.envoyer(localisation="Lyon", visible_recruteurs="on")
        self.ines.refresh_from_db()
        self.assertFalse(self.ines.visible_recruteurs)

    def test_un_parcours_invalide_n_enregistre_pas_la_situation(self):
        donnees = {"situation-localisation": "Lyon"}
        donnees.update(parcours({"intitule": "Développeur", "organisation": "", "debut": "2020"}))
        self.client.post(PROFIL, donnees)
        self.ines.refresh_from_db()
        self.assertEqual(self.ines.localisation, "")
