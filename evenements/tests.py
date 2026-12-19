import uuid
from datetime import datetime as dt_datetime
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.shortcuts import resolve_url
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from membres.models import Membre

from .models import Evenement, Inscription


class EvenementModelTests(TestCase):
    def test_creation_et_str_evenement(self):
        maintenant = timezone.now()
        organisateur = get_user_model().objects.create_user(
            email="organisateur@exemple.test",
            password="motdepasse-test-123",
        )
        identifiant_legacy = uuid.uuid4()
        evenement = Evenement.objects.create(
            titre="Soirée réseau Alumni",
            slug="soiree-reseau-alumni",
            description="<p>Rencontre annuelle des anciens élèves.</p>",
            date_debut=maintenant + timedelta(days=7),
            lieu="Paris",
            places=50,
            organisateur=organisateur,
            publie=True,
            legacy_id=identifiant_legacy,
        )
        self.assertEqual(str(evenement), "Soirée réseau Alumni")
        self.assertEqual(evenement.slug, "soiree-reseau-alumni")
        self.assertEqual(evenement.places, 50)
        self.assertEqual(evenement.organisateur, organisateur)
        self.assertEqual(evenement.legacy_id, identifiant_legacy)
        self.assertTrue(evenement.publie)
        self.assertIsNotNone(evenement.cree_le)

    def test_ordre_par_defaut_date_debut_decroissante(self):
        maintenant = timezone.now()
        ancien = Evenement.objects.create(
            titre="Événement passé",
            slug="evenement-passe",
            date_debut=maintenant - timedelta(days=5),
        )
        recent = Evenement.objects.create(
            titre="Événement à venir",
            slug="evenement-a-venir",
            date_debut=maintenant + timedelta(days=5),
        )
        self.assertEqual(list(Evenement.objects.all()), [recent, ancien])

    def test_date_fin_avant_date_debut_refusee(self):
        debut = timezone.now().replace(hour=16, minute=0, second=0, microsecond=0)
        fin = debut.replace(hour=12, minute=0)
        evenement = Evenement(
            titre="Atelier du matin",
            slug="atelier-du-matin",
            date_debut=debut,
            date_fin=fin,
        )
        with self.assertRaises(ValidationError):
            evenement.full_clean()


class EvenementDroitsTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.groupe_admin = Group.objects.get(name="Administrateur")
        self.url_ajout = reverse("admin:evenements_evenement_add")

    def test_membre_groupe_administrateur_peut_ajouter(self):
        admin_user = self.user_model.objects.create_user(
            email="admin_evenement@exemple.test",
            password="motdepasse-test-123",
            is_staff=True,
        )
        admin_user.groups.add(self.groupe_admin)
        self.client.force_login(admin_user)

        reponse = self.client.post(
            self.url_ajout,
            {
                "titre": "Forum des métiers",
                "slug": "forum-des-metiers",
                "description": "",
                "date_debut_0": "2026-12-10",
                "date_debut_1": "14:00:00",
                "date_fin_0": "2026-12-10",
                "date_fin_1": "17:00:00",
                "lieu": "ENC Bessières",
                "places": "100",
                "organisateur": "",
                "publie": "on",
            },
        )
        if reponse.status_code == 200:
            self.fail(f"Formulaire refusé : {reponse.context_data['adminform'].form.errors}")
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(Evenement.objects.count(), 1)

    def test_membre_sans_groupe_ne_peut_pas_ajouter(self):
        membre_simple = self.user_model.objects.create_user(
            email="membre_simple@exemple.test",
            password="motdepasse-test-123",
            is_staff=True,
        )
        self.client.force_login(membre_simple)

        reponse = self.client.post(
            self.url_ajout,
            {
                "titre": "Événement non autorisé",
                "slug": "evenement-non-autorise",
                "description": "",
                "date_debut_0": "2026-12-10",
                "date_debut_1": "14:00:00",
                "date_fin_0": "2026-12-10",
                "date_fin_1": "17:00:00",
                "lieu": "Paris",
            },
        )
        self.assertEqual(reponse.status_code, 403)
        self.assertEqual(Evenement.objects.count(), 0)

    def test_admin_slug_prerempli_depuis_titre(self):
        from django.contrib import admin

        evenement_admin = admin.site._registry[Evenement]
        self.assertEqual(evenement_admin.prepopulated_fields, {"slug": ["titre"]})
        self.assertIn("legacy_id", evenement_admin.readonly_fields)


class EvenementVuesTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.membre_valide = self.user_model.objects.create_user(
            email="membre.valide@exemple.test",
            password="motdepasse-test-123",
            prenom="Camille",
            nom="Durand",
            statut_inscription=self.user_model.StatutInscription.VALIDEE,
        )
        self.url_liste = reverse("evenements:liste")

    def test_visiteur_non_connecte_est_redirige_vers_la_connexion(self):
        maintenant = timezone.now()
        evenement = Evenement.objects.create(
            titre="Conférence Alumni",
            slug="conference-alumni",
            date_debut=maintenant + timedelta(days=3),
            publie=True,
        )
        url_detail = reverse("evenements:detail", args=[evenement.slug])

        for url in (self.url_liste, url_detail):
            with self.subTest(url=url):
                reponse = self.client.get(url)
                self.assertEqual(reponse.status_code, 302)
                self.assertIn("/connexion/", reponse["Location"])

    def test_membre_non_valide_recoit_403(self):
        maintenant = timezone.now()
        evenement = Evenement.objects.create(
            titre="Atelier privé",
            slug="atelier-prive",
            date_debut=maintenant + timedelta(days=2),
            publie=True,
        )
        url_detail = reverse("evenements:detail", args=[evenement.slug])

        for idx, statut in enumerate(
            (
                self.user_model.StatutInscription.EN_ATTENTE,
                self.user_model.StatutInscription.REFUSEE,
            )
        ):
            membre = self.user_model.objects.create_user(
                email=f"membre.{idx}@exemple.test",
                password="motdepasse-test-123",
                prenom="Test",
                nom="Membre",
                statut_inscription=statut,
            )
            self.client.force_login(membre)
            for url in (self.url_liste, url_detail):
                with self.subTest(statut=statut, url=url):
                    reponse = self.client.get(url)
                    self.assertEqual(reponse.status_code, 403)

    def test_evenement_non_publie_absent_de_la_liste_et_404_au_detail(self):
        self.client.force_login(self.membre_valide)
        maintenant = timezone.now()
        brouillon = Evenement.objects.create(
            titre="Brouillon secret",
            slug="brouillon-secret",
            date_debut=maintenant + timedelta(days=4),
            publie=False,
        )

        reponse_liste = self.client.get(self.url_liste)
        self.assertEqual(reponse_liste.status_code, 200)
        self.assertNotContains(reponse_liste, "Brouillon secret")

        reponse_detail = self.client.get(reverse("evenements:detail", args=[brouillon.slug]))
        self.assertEqual(reponse_detail.status_code, 404)

    def test_ordre_a_venir_puis_passes_et_format_date_francais(self):
        self.client.force_login(self.membre_valide)
        maintenant = timezone.now()

        proche = Evenement.objects.create(
            titre="Événement proche",
            slug="evenement-proche",
            date_debut=maintenant + timedelta(days=2),
            lieu="Paris",
            publie=True,
        )
        lointain = Evenement.objects.create(
            titre="Événement lointain",
            date_debut=maintenant + timedelta(days=10),
            slug="evenement-lointain",
            lieu="Paris",
            publie=True,
        )
        passe_recent = Evenement.objects.create(
            titre="Événement passé récent",
            slug="evenement-passe-recent",
            date_debut=maintenant - timedelta(days=2),
            lieu="Paris",
            publie=True,
        )
        passe_ancien = Evenement.objects.create(
            titre="Événement passé ancien",
            slug="evenement-passe-ancien",
            date_debut=maintenant - timedelta(days=10),
            lieu="Paris",
            publie=True,
        )

        reponse = self.client.get(self.url_liste)
        self.assertEqual(reponse.status_code, 200)

        a_venir = list(reponse.context["evenements_a_venir"])
        passes = list(reponse.context["evenements_passes"])
        self.assertEqual(a_venir, [proche, lointain])
        self.assertEqual(passes, [passe_recent, passe_ancien])

        contenu = reponse.content.decode("utf-8")
        self.assertLess(contenu.index("Événement proche"), contenu.index("Événement lointain"))
        self.assertLess(
            contenu.index("Événement lointain"), contenu.index("Événement passé récent")
        )
        self.assertLess(
            contenu.index("Événement passé récent"), contenu.index("Événement passé ancien")
        )

        date_cible = timezone.make_aware(
            timezone.datetime(2026, 12, 3, 18, 30),
            timezone.get_current_timezone(),
        )
        evenement_date = Evenement.objects.create(
            titre="Rencontre du 3 décembre",
            slug="rencontre-du-3-decembre",
            date_debut=date_cible,
            lieu="Paris",
            description="<p>Détails de la rencontre.</p>",
            organisateur=self.membre_valide,
            publie=True,
        )
        reponse_detail = self.client.get(reverse("evenements:detail", args=[evenement_date.slug]))
        self.assertEqual(reponse_detail.status_code, 200)
        self.assertContains(reponse_detail, "jeudi 3 décembre 2026 à 18 h 30")
        self.assertContains(reponse_detail, "Rencontre du 3 décembre")
        self.assertContains(reponse_detail, "Détails de la rencontre.")
        self.assertContains(reponse_detail, "Camille Durand")

    def test_aucun_evenement_a_venir_affiche_le_message_attendu(self):
        self.client.force_login(self.membre_valide)
        maintenant = timezone.now()
        Evenement.objects.create(
            titre="Ancien événement",
            slug="ancien-evenement",
            date_debut=maintenant - timedelta(days=3),
            publie=True,
        )

        reponse = self.client.get(self.url_liste)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucun événement à venir.")

    def test_le_menu_mene_a_la_liste_des_evenements(self):
        self.client.force_login(self.membre_valide)
        reponse = self.client.get(reverse("accueil:index"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, f'href="{self.url_liste}"')


class EvenementInscriptionTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.membre_valide = self.user_model.objects.create_user(
            email="membre.inscrit@exemple.test",
            password="motdepasse-test-123",
            prenom="Sonia",
            nom="Martin",
            statut_inscription=self.user_model.StatutInscription.VALIDEE,
        )
        self.autre_membre = self.user_model.objects.create_user(
            email="autre.membre@exemple.test",
            password="motdepasse-test-123",
            prenom="Lucas",
            nom="Bernard",
            statut_inscription=self.user_model.StatutInscription.VALIDEE,
        )
        self.evenement = Evenement.objects.create(
            titre="Afterwork Alumni",
            slug="afterwork-alumni",
            date_debut=timezone.now() + timedelta(days=5),
            lieu="Paris",
            places=2,
            publie=True,
        )
        self.url_detail = reverse("evenements:detail", args=[self.evenement.slug])
        self.url_inscription = reverse("evenements:inscription", args=[self.evenement.slug])

    def test_visiteur_anonyme_ou_non_valide_ne_peut_pas_sinscrire(self):
        reponse_anonyme = self.client.post(self.url_inscription)
        self.assertEqual(reponse_anonyme.status_code, 302)
        # L'adresse de connexion vient des réglages : elle a changé avec #135 (/connexion/).
        self.assertIn(resolve_url(settings.LOGIN_URL), reponse_anonyme["Location"])

        membre_attente = self.user_model.objects.create_user(
            email="attente@exemple.test",
            password="motdepasse-test-123",
            statut_inscription=self.user_model.StatutInscription.EN_ATTENTE,
        )
        self.client.force_login(membre_attente)
        reponse_attente = self.client.post(self.url_inscription)
        self.assertEqual(reponse_attente.status_code, 403)
        self.assertEqual(Inscription.objects.count(), 0)

    def test_requete_get_redirige_sans_inscrire(self):
        self.client.force_login(self.membre_valide)
        reponse = self.client.get(self.url_inscription)
        self.assertRedirects(reponse, self.url_detail)
        self.assertEqual(Inscription.objects.count(), 0)

    def test_inscription_et_desinscription_classique(self):
        self.client.force_login(self.membre_valide)

        reponse_detail = self.client.get(self.url_detail)
        self.assertContains(reponse_detail, "0 inscrit")
        self.assertContains(reponse_detail, "2 places restantes")
        self.assertContains(reponse_detail, "Je m'inscris")
        reponse_post = self.client.post(self.url_inscription)
        self.assertRedirects(reponse_post, self.url_detail)
        self.assertTrue(
            Inscription.objects.filter(evenement=self.evenement, membre=self.membre_valide).exists()
        )

        reponse_detail_inscrit = self.client.get(self.url_detail)
        self.assertContains(reponse_detail_inscrit, "1 inscrit")
        self.assertContains(reponse_detail_inscrit, "1 place restante")
        self.assertContains(reponse_detail_inscrit, "Je me désinscris")

        reponse_desinscription = self.client.post(self.url_inscription)
        self.assertRedirects(reponse_desinscription, self.url_detail)
        self.assertEqual(Inscription.objects.count(), 0)

    def test_inscription_et_desinscription_via_htmx(self):
        self.client.force_login(self.membre_valide)

        reponse_htmx = self.client.post(
            self.url_inscription,
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(reponse_htmx.status_code, 200)
        self.assertTemplateUsed(reponse_htmx, "evenements/_bloc_inscription.html")
        self.assertContains(reponse_htmx, "Je me désinscris")
        self.assertContains(reponse_htmx, "1 inscrit")
        self.assertContains(reponse_htmx, "1 place restante")

    def test_refus_si_evenement_complet(self):
        self.evenement.places = 1
        self.evenement.save(update_fields=["places"])
        Inscription.objects.create(evenement=self.evenement, membre=self.autre_membre)

        self.client.force_login(self.membre_valide)
        reponse_detail = self.client.get(self.url_detail)
        self.assertContains(reponse_detail, "Cet événement est complet.")
        self.assertNotContains(reponse_detail, "Je m'inscris")

        reponse_htmx = self.client.post(
            self.url_inscription,
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(reponse_htmx.status_code, 200)
        self.assertContains(reponse_htmx, "Cet événement est complet.")
        self.assertEqual(Inscription.objects.count(), 1)

    def test_refus_si_evenement_deja_commence(self):
        self.evenement.date_debut = timezone.now() - timedelta(hours=1)
        self.evenement.save(update_fields=["date_debut"])

        self.client.force_login(self.membre_valide)
        reponse_detail = self.client.get(self.url_detail)
        self.assertContains(
            reponse_detail, "Cet événement a déjà commencé, les inscriptions sont closes."
        )

        reponse_htmx = self.client.post(
            self.url_inscription,
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(reponse_htmx.status_code, 200)
        self.assertContains(
            reponse_htmx, "Cet événement a déjà commencé, les inscriptions sont closes."
        )
        self.assertEqual(Inscription.objects.count(), 0)

    def test_inscription_en_double_ne_cree_qu_une_inscription(self):
        self.client.force_login(self.membre_valide)
        self.client.post(self.url_inscription)
        self.assertEqual(
            Inscription.objects.filter(
                evenement=self.evenement,
                membre=self.membre_valide,
            ).count(),
            1,
        )
        with self.assertRaises(IntegrityError):
            Inscription.objects.create(
                evenement=self.evenement,
                membre=self.membre_valide,
            )


class AgendaIcsTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.membre = self.user_model.objects.create_user(
            email="membre_ics@exemple.test",
            password="motdepasse-test-123",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        self.client.force_login(self.membre)
        fuseau_paris = ZoneInfo("Europe/Paris")
        self.evenement = Evenement.objects.create(
            titre="Conférence d'hiver",
            slug="conference-hiver",
            date_debut=dt_datetime(2026, 12, 10, 18, 30, 0, tzinfo=fuseau_paris),
            date_fin=dt_datetime(2026, 12, 10, 20, 0, 0, tzinfo=fuseau_paris),
            lieu="Amphi A, 80 rue de la Roquette",
            publie=True,
        )

    def test_la_page_propose_google_agenda_et_outlook(self):
        reponse = self.client.get(reverse("evenements:detail", args=[self.evenement.slug]))
        google = reponse.context["agenda"]["google"]
        self.assertTrue(google.startswith("https://calendar.google.com/calendar/render?"))
        # 18 h 30 à Paris en décembre, c'est 17 h 30 en temps universel.
        self.assertIn("dates=20261210T173000Z%2F20261210T190000Z", google)
        self.assertIn("text=Conf%C3%A9rence+d%27hiver", google)
        self.assertIn("startdt=2026-12-10T17%3A30%3A00Z", reponse.context["agenda"]["outlook"])
        self.assertContains(reponse, "Google Agenda")
        self.assertContains(reponse, "Apple ou autre (fichier)")

    def test_telechargement_ics_type_mime_et_crlf(self):
        reponse = self.client.get(
            reverse("evenements:agenda_ics", kwargs={"slug": self.evenement.slug})
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse["Content-Type"].startswith("text/calendar"))
        contenu = reponse.content.decode("utf-8")
        self.assertIn("\r\n", contenu)
        self.assertIn("BEGIN:VCALENDAR\r\n", contenu)
        self.assertIn("END:VCALENDAR\r\n", contenu)

    def test_heure_paris_decembre_convertie_en_utc(self):
        reponse = self.client.get(
            reverse("evenements:agenda_ics", kwargs={"slug": self.evenement.slug})
        )
        contenu = reponse.content.decode("utf-8")
        self.assertIn("DTSTART:20261210T173000Z", contenu)
        for ligne in contenu.split("\r\n"):
            if ligne.startswith("DTSTART:"):
                self.assertTrue(ligne.endswith("173000Z"))

    def test_lieu_avec_virgule_est_echappe(self):
        reponse = self.client.get(
            reverse("evenements:agenda_ics", kwargs={"slug": self.evenement.slug})
        )
        contenu = reponse.content.decode("utf-8")
        self.assertIn("LOCATION:Amphi A\\, 80 rue de la Roquette", contenu)


class ListeParticipantsEvenementTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        maintenant = timezone.now()
        self.organisateur = user_model.objects.create_user(
            email="orga.secret@exemple.test",
            password="motdepasse-test-123",
            prenom="Claire",
            nom="Organisatrice",
            statut_inscription="validee",
            is_active=True,
        )
        self.membre_ordinaire = user_model.objects.create_user(
            email="membre.ordinaire@exemple.test",
            password="motdepasse-test-123",
            prenom="Camille",
            nom="Membre",
            statut_inscription="validee",
            is_active=True,
        )
        self.inscrit_visible = user_model.objects.create_user(
            email="visible.prive@exemple.test",
            password="motdepasse-test-123",
            prenom="Alice",
            nom="Martin",
            statut_inscription="validee",
            is_active=True,
        )
        self.inscrit_masque = user_model.objects.create_user(
            email="masque.prive@exemple.test",
            password="motdepasse-test-123",
            prenom="Benoit",
            nom="Durand",
            statut_inscription="validee",
            is_active=True,
        )
        self.admin_membre = user_model.objects.create_user(
            email="admin.prive@exemple.test",
            password="motdepasse-test-123",
            prenom="Diane",
            nom="Admin",
            statut_inscription="validee",
            is_active=True,
            is_staff=True,
        )
        self.admin_membre.groups.add(Group.objects.get(name="Administrateur"))

        self.evenement = Evenement.objects.create(
            titre="Atelier Alumni",
            slug="atelier-alumni",
            date_debut=maintenant + timedelta(days=3),
            organisateur=self.organisateur,
            publie=True,
        )
        Inscription.objects.create(
            evenement=self.evenement,
            membre=self.inscrit_visible,
            visible_dans_liste=True,
        )
        Inscription.objects.create(
            evenement=self.evenement,
            membre=self.inscrit_masque,
            visible_dans_liste=False,
        )
        self.url_detail = reverse("evenements:detail", kwargs={"slug": self.evenement.slug})

    def test_membre_ordinaire_voit_uniquement_les_inscrits_visibles_sans_email(self):
        self.client.force_login(self.membre_ordinaire)
        reponse = self.client.get(self.url_detail)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "2 inscrits")
        self.assertContains(reponse, "Alice")
        self.assertContains(reponse, "Martin")
        self.assertNotContains(reponse, "Benoit")
        self.assertNotContains(reponse, "Durand")
        self.assertNotContains(reponse, self.inscrit_visible.email)
        self.assertNotContains(reponse, self.inscrit_masque.email)
        self.assertNotContains(reponse, self.organisateur.email)

    def test_organisateur_voit_tous_les_inscrits(self):
        self.client.force_login(self.organisateur)
        reponse = self.client.get(self.url_detail)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Alice")
        self.assertContains(reponse, "Martin")
        self.assertContains(reponse, "Benoit")
        self.assertContains(reponse, "Durand")

    def test_administrateur_avec_permission_voit_tous_les_inscrits(self):
        self.assertTrue(self.admin_membre.has_perm("evenements.voir_les_inscrits"))
        self.client.force_login(self.admin_membre)
        reponse = self.client.get(self.url_detail)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Alice")
        self.assertContains(reponse, "Martin")
        self.assertContains(reponse, "Benoit")
        self.assertContains(reponse, "Durand")

    def test_inscriptions_visibles_sur_la_fiche_evenement_dans_admin(self):
        self.client.force_login(self.admin_membre)
        url_admin = reverse("admin:evenements_evenement_change", args=[self.evenement.pk])
        reponse = self.client.get(url_admin)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Alice")
        self.assertContains(reponse, "Benoit")


class EvenementPropositionsTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.membre = self.user_model.objects.create_user(
            email="organisateur.propose@exemple.test",
            password="motdepasse-test-123",
            prenom="Sidouane",
            nom="Test",
            statut_inscription=self.user_model.StatutInscription.VALIDEE,
        )
        self.autre_membre = self.user_model.objects.create_user(
            email="autre.membre@exemple.test",
            password="motdepasse-test-123",
            prenom="Alex",
            nom="Martin",
            statut_inscription=self.user_model.StatutInscription.VALIDEE,
        )

    def test_evenement_propose_non_publie_absent_de_la_liste(self):
        self.client.force_login(self.membre)
        debut = timezone.now() + timedelta(days=5)
        reponse = self.client.post(
            reverse("evenements:proposer"),
            {
                "titre": "Atelier Python Alumni",
                "description": "Session pratique",
                "date_debut": debut.strftime("%Y-%m-%dT%H:%M"),
                "date_fin": "",
                "lieu": "Paris",
                "places": "20",
            },
        )
        self.assertRedirects(reponse, reverse("evenements:mes_propositions"))
        evenement = Evenement.objects.get(titre="Atelier Python Alumni")
        self.assertFalse(evenement.publie)
        self.assertEqual(evenement.organisateur, self.membre)

        reponse_liste = self.client.get(reverse("evenements:liste"))
        self.assertNotContains(reponse_liste, "Atelier Python Alumni")

    def test_membre_voit_uniquement_ses_propositions_dans_mes_propositions(self):
        maintenant = timezone.now()
        evenement_membre = Evenement.objects.create(
            titre="Rencontre promo SLAM",
            slug="rencontre-promo-slam",
            date_debut=maintenant + timedelta(days=4),
            organisateur=self.membre,
            publie=False,
        )
        evenement_autre = Evenement.objects.create(
            titre="Hackathon secret autre membre",
            slug="hackathon-secret-autre-membre",
            date_debut=maintenant + timedelta(days=6),
            organisateur=self.autre_membre,
            publie=False,
        )

        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("evenements:mes_propositions"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, evenement_membre.titre)
        self.assertContains(reponse, "En attente de publication")
        self.assertNotContains(reponse, evenement_autre.titre)

    def test_action_admin_publier_envoie_email_a_organisateur(self):
        maintenant = timezone.now()
        evenement = Evenement.objects.create(
            titre="Conférence cybersécurité",
            slug="conference-cybersecurite",
            date_debut=maintenant + timedelta(days=8),
            organisateur=self.membre,
            publie=False,
        )
        admin_user = self.user_model.objects.create_user(
            email="admin.publier@exemple.test",
            password="motdepasse-test-123",
            is_staff=True,
        )
        admin_user.groups.add(Group.objects.get(name="Administrateur"))
        self.client.force_login(admin_user)

        reponse = self.client.post(
            reverse("admin:evenements_evenement_changelist"),
            {
                "action": "publier",
                "_selected_action": [str(evenement.pk)],
            },
        )
        self.assertEqual(reponse.status_code, 302)
        evenement.refresh_from_db()
        self.assertTrue(evenement.publie)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.membre.email])
        self.assertIn(evenement.titre, mail.outbox[0].subject)
