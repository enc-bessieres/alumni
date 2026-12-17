"""Import de l'annuaire Datalumni au format CSV réel (issue #84)."""

import tempfile
import uuid
from io import StringIO
from pathlib import Path

from allauth.account.models import EmailAddress
from django.core.management import CommandError, call_command
from django.test import TestCase
from django.urls import reverse

from datalumni.export_factice import COLONNES, ecrire_export_factice, generer_export_factice
from datalumni.importation import Bilan, FormatInattendu, bilan, importer, lire_csv
from membres.models import Experience, Membre
from membres.views import membres_de_l_annuaire
from mentorat.models import ProfilMentorat
from referentiels.models import Diplome, Formation, Secteur


def ligne(**modifications):
    """Une ligne de directory.csv, au format de docs/migration/export-reel.md."""
    return (
        dict.fromkeys(COLONNES, "")
        | {
            "user_id": str(uuid.uuid4()),
            "first_name": "Inès",
            "last_name": "MARTIN",
            "email": "ines.martin.1@exemple.test",
            "civility": "Mme.",
            "account_status": "True",
            "category": "Alumni",
            "visibility_directory": "True",
            "import_date": "2025-04-14",  # une date seule, comme dans le vrai fichier
            "last_login": "2026-02-03T18:30:05+00:00",
        }
        | modifications
    )


class ImportTests(TestCase):
    def test_cree_le_membre_et_convertit_les_champs(self):
        donnees = ligne()

        resume = importer([donnees])

        self.assertEqual((resume.crees, resume.mis_a_jour, resume.ignores), (1, 0, []))
        membre = Membre.objects.get()
        self.assertEqual(str(membre.legacy_id), donnees["user_id"])
        self.assertEqual((membre.prenom, membre.nom), ("Inès", "MARTIN"))  # gardé tel quel
        self.assertEqual(membre.civilite, Membre.Civilite.MADAME)
        self.assertEqual(membre.categorie, Membre.Categorie.ALUMNI)
        self.assertEqual(membre.statut_inscription, Membre.StatutInscription.VALIDEE)
        self.assertTrue(membre.visible_dans_annuaire)
        self.assertEqual(membre.cree_le.isoformat(), "2025-04-14T00:00:00+00:00")
        self.assertFalse(membre.has_usable_password())  # Datalumni ne donne pas les mots de passe
        adresse = EmailAddress.objects.get(user=membre)
        self.assertEqual(
            (adresse.email, adresse.primary, adresse.verified), (membre.email, True, False)
        )

    def test_un_compte_jamais_active_chez_datalumni_reste_hors_de_l_annuaire(self):
        active = ligne()
        jamais = ligne(account_status="False", email="jamais@exemple.test", first_name="Hugo")

        importer([active, jamais])

        self.assertTrue(Membre.objects.get(legacy_id=active["user_id"]).compte_active)
        self.assertFalse(Membre.objects.get(legacy_id=jamais["user_id"]).compte_active)
        self.assertEqual([m.prenom for m in membres_de_l_annuaire()], ["Inès"])

    def test_relancer_met_compte_active_a_jour_tant_que_le_membre_n_est_pas_venu(self):
        donnees = ligne(account_status="False")
        importer([donnees])
        donnees["account_status"] = "True"  # activé chez Datalumni entre deux exports

        importer([donnees])

        self.assertTrue(Membre.objects.get().compte_active)

    def test_relancer_met_a_jour_un_compte_pas_encore_venu_sans_doublon(self):
        donnees = ligne()
        importer([donnees])
        donnees["last_name"] = "MARTIN-DURAND"

        resume = importer([donnees])

        self.assertEqual((resume.crees, resume.mis_a_jour, resume.deja_venus), (0, 1, 0))
        self.assertEqual(Membre.objects.get().nom, "MARTIN-DURAND")
        self.assertEqual(EmailAddress.objects.count(), 1)

    def test_une_relance_ne_touche_pas_un_compte_deja_venu_sur_le_site(self):
        # Le test d'Alex sur #102 : le membre a suivi le lien (#85), puis fait ses choix ici.
        lignes = generer_export_factice()[:20]
        importer(lignes)
        membre = Membre.objects.get(legacy_id=lignes[0]["user_id"])
        membre.visible_dans_annuaire = False  # retiré de l'annuaire (règle 5)
        membre.email = "nouvelle.adresse@exemple.test"
        membre.set_password("Un-mot-de-passe-2026")
        membre.save()
        EmailAddress.objects.filter(user=membre).update(email=membre.email, verified=True)

        resume = importer(lignes)

        self.assertEqual((resume.crees, resume.mis_a_jour, resume.deja_venus), (0, 19, 1))
        membre.refresh_from_db()
        self.assertFalse(membre.visible_dans_annuaire)
        self.assertEqual(membre.email, "nouvelle.adresse@exemple.test")
        self.assertTrue(membre.check_password("Un-mot-de-passe-2026"))
        adresse = EmailAddress.objects.get(user=membre)
        self.assertEqual((adresse.email, adresse.verified), (membre.email, True))

    def test_les_cinq_civilites_de_datalumni(self):
        civilites = ["Mme.", "Madame", "M.", "Monsieur", "Non renseigné"]
        lignes = [ligne(civility=c, email=f"{i}@exemple.test") for i, c in enumerate(civilites)]

        importer(lignes)

        obtenues = [Membre.objects.get(email=f"{i}@exemple.test").civilite for i in range(5)]
        self.assertEqual(obtenues, ["madame", "madame", "monsieur", "monsieur", ""])

    def test_deux_categories_la_premiere_est_gardee_et_signalee(self):
        donnees = ligne(category="Enseignant / Équipe administrative")

        resume = importer([donnees])

        self.assertEqual(Membre.objects.get().categorie, Membre.Categorie.ENSEIGNANT)
        self.assertEqual(
            resume.a_verifier,
            {"plusieurs catégories : la première est gardée": [donnees["user_id"]]},
        )

    def test_sans_categorie_ou_sans_nom_le_compte_est_importe_et_signale(self):
        sans_categorie = ligne(category="")
        sans_nom = ligne(first_name="", last_name="", email="sans.nom@exemple.test")

        resume = importer([sans_categorie, sans_nom])

        self.assertEqual(resume.crees, 2)
        self.assertEqual(resume.a_verifier["sans catégorie"], [sans_categorie["user_id"]])
        self.assertEqual(resume.a_verifier["sans prénom ou sans nom"], [sans_nom["user_id"]])

    def test_une_categorie_inconnue_est_ignoree(self):
        resume = importer([ligne(category="Parent d'élève")])

        self.assertEqual(Membre.objects.count(), 0)
        self.assertIn("catégorie inconnue", resume.ignores[0][1])

    def test_une_adresse_deja_utilisee_sur_le_site_n_est_pas_touchee(self):
        inscrit = Membre.objects.create_user(
            "ines.martin.1@exemple.test", "nouveau-mot-de-passe", prenom="Inès", nom="Martin"
        )

        resume = importer([ligne(email="INES.MARTIN.1@exemple.test")])

        self.assertEqual(Membre.objects.count(), 1)
        self.assertEqual(resume.ignores[0][1], "adresse e-mail déjà utilisée par un autre compte")
        inscrit.refresh_from_db()
        self.assertIsNone(inscrit.legacy_id)
        self.assertTrue(inscrit.check_password("nouveau-mot-de-passe"))

    def test_deux_lignes_avec_la_meme_adresse_la_seconde_est_ignoree(self):
        premiere, seconde = ligne(), ligne()

        resume = importer([premiere, seconde])

        self.assertEqual(Membre.objects.get().legacy_id, uuid.UUID(premiere["user_id"]))
        self.assertEqual(resume.ignores[0][0], seconde["user_id"])

    def test_les_homonymes_sont_signales_et_pas_fusionnes(self):
        une = ligne()
        autre = ligne(first_name="Ines", last_name="Martin ", email="autre@exemple.test")
        differente = ligne(first_name="Hugo", email="hugo@exemple.test")

        resume = importer([une, autre, differente])

        self.assertEqual(resume.homonymes, [[une["user_id"], autre["user_id"]]])
        self.assertEqual(Membre.objects.count(), 3)

    def test_tout_ou_rien(self):
        abimee = ligne(email="autre@exemple.test")
        del abimee["category"]  # un fichier abîmé : l'erreur doit tout annuler

        with self.assertRaises(KeyError):
            importer([ligne(), abimee])

        self.assertEqual(Membre.objects.count(), 0)

    def test_l_export_factice_complet(self):
        # Un seul import des 6138 lignes : il est lent en local. La relance est vérifiée plus haut.
        lignes = generer_export_factice()

        resume = importer(lignes)

        self.assertEqual((resume.crees, resume.ignores), (6138, []))
        self.assertEqual(len(resume.a_verifier["sans catégorie"]), 5)
        self.assertEqual(
            len(resume.a_verifier["plusieurs catégories : la première est gardée"]), 12
        )
        self.assertEqual(len(resume.a_verifier["sans prénom ou sans nom"]), 4)
        self.assertEqual(len(resume.homonymes), 128)
        # Chaque diplôme cité devient une formation : les 20 noms sont ceux du référentiel.
        diplomes = sum(len(ligne_["degree"].split(" / ")) for ligne_ in lignes if ligne_["degree"])
        self.assertEqual((resume.formations, Formation.objects.count()), (diplomes, diplomes))
        self.assertNotIn("diplôme inconnu", " ".join(resume.a_verifier))
        self.assertEqual(
            len(resume.a_verifier["plusieurs diplômes : l'année va au dernier cité"]), 121
        )
        self.assertEqual(len(resume.a_verifier["deux sites : site laissé vide"]), 52)
        self.assertFalse(Membre.objects.filter(password__startswith="pbkdf2").exists())
        # 1233 comptes activés chez Datalumni : les seuls de l'annuaire juste après l'import.
        self.assertEqual(Membre.objects.filter(compte_active=True).count(), 1233)
        # Les volumes de docs/migration/export-reel.md, colonne par colonne.
        self.assertEqual(Membre.objects.exclude(localisation="").count(), 663)
        self.assertEqual(Membre.objects.exclude(secteur=None).count(), 340)
        self.assertEqual(Membre.objects.filter(recherche_opportunite=True).count(), 283)
        self.assertEqual(Membre.objects.filter(visible_recruteurs=True).count(), 642)
        roles = [ProfilMentorat.objects.filter(role=r).count() for r in ProfilMentorat.Role]
        self.assertEqual(roles, [166, 103, 13])  # mentor, mentoré, les deux
        self.assertEqual(Experience.objects.filter(debut=None, fin=None).count(), 357)


class SituationEtMentoratTests(TestCase):
    """location, business_sector, job_search, visibility_recruiters et mentoring_role."""

    def test_la_situation_du_membre_est_reprise(self):
        donnees = ligne(
            location="Montreuil",
            business_sector="CONSEIL / AUDIT",  # un seul secteur, retrouvé malgré les majuscules
            job_search="True",
            visibility_recruiters="True",
        )

        resume = importer([donnees])

        membre = Membre.objects.get()
        self.assertEqual(
            (membre.localisation, membre.secteur.nom), ("Montreuil", "Conseil / Audit")
        )
        self.assertTrue(membre.recherche_opportunite)
        self.assertTrue(membre.visible_recruteurs)
        self.assertEqual(dict(resume.a_verifier), {})

    def test_une_case_vide_veut_dire_non(self):
        importer([ligne()])

        membre = Membre.objects.get()
        self.assertEqual((membre.localisation, membre.secteur), ("", None))
        self.assertFalse(membre.recherche_opportunite)
        self.assertFalse(membre.visible_recruteurs)
        self.assertFalse(ProfilMentorat.objects.exists())

    def test_un_secteur_ou_un_role_inconnu_est_signale_et_pas_cree(self):
        donnees = ligne(business_sector="Astrologie", mentoring_role="coach")

        resume = importer([donnees])

        self.assertIsNone(Membre.objects.get().secteur)
        self.assertEqual(Secteur.objects.count(), 26)
        self.assertFalse(ProfilMentorat.objects.exists())
        self.assertEqual(
            resume.a_verifier,
            {
                "secteur inconnu : Astrologie": [donnees["user_id"]],
                "rôle de mentorat inconnu : coach": [donnees["user_id"]],
            },
        )

    def test_une_localisation_trop_longue_est_coupee_et_signalee(self):
        donnees = ligne(location="x" * 101)

        resume = importer([donnees])

        self.assertEqual(Membre.objects.get().localisation, "x" * 100)
        self.assertEqual(
            resume.a_verifier, {"localisation coupée à 100 caractères": [donnees["user_id"]]}
        )

    def test_les_trois_roles_de_mentorat(self):
        roles = ["mentor", "mentee", "mentor / mentee"]

        importer([ligne(mentoring_role=r, email=f"{i}@exemple.test") for i, r in enumerate(roles)])

        obtenus = [ProfilMentorat.objects.get(membre__email=f"{i}@exemple.test") for i in range(3)]
        self.assertEqual([p.role for p in obtenus], ["mentor", "mentore", "mentor_et_mentore"])

    def test_relancer_met_la_situation_et_le_role_a_jour_sans_doublon(self):
        donnees = ligne(mentoring_role="mentee", location="Paris", job_search="True")
        importer([donnees])

        donnees |= {"mentoring_role": "mentor", "location": "Lyon", "job_search": "False"}
        importer([donnees])

        self.assertEqual(ProfilMentorat.objects.get().role, "mentor")
        membre = Membre.objects.get()
        self.assertEqual((membre.localisation, membre.recherche_opportunite), ("Lyon", False))

    def test_une_relance_ne_touche_pas_la_situation_d_un_membre_deja_venu(self):
        donnees = ligne(mentoring_role="mentor", location="Paris")
        importer([donnees])
        membre = Membre.objects.get()
        membre.set_password("Un-mot-de-passe-2026")
        membre.localisation = "Nantes"
        membre.save()
        membre.profil_mentorat.delete()  # il ne veut plus être mentor

        importer([donnees])

        membre.refresh_from_db()
        self.assertEqual(membre.localisation, "Nantes")
        self.assertFalse(ProfilMentorat.objects.exists())


class PosteActuelTests(TestCase):
    """current_position et current_company : le poste actuel, sans année de début (#214)."""

    def test_le_poste_actuel_est_repris_sans_annee(self):
        resume = importer([ligne(current_position="Comptable", current_company="Exemple SA")])

        poste = Experience.objects.get()
        self.assertEqual(
            (poste.membre, poste.intitule, poste.organisation),
            (Membre.objects.get(), "Comptable", "Exemple SA"),
        )
        self.assertEqual((poste.debut, poste.fin), (None, None))
        self.assertTrue(poste.poste_actuel)
        self.assertEqual(dict(resume.a_verifier), {})

    def test_sans_poste_ni_entreprise_rien_n_est_cree(self):
        importer([ligne()])

        self.assertFalse(Experience.objects.exists())

    def test_un_poste_sans_entreprise_ou_l_inverse_est_signale_et_pas_cree(self):
        sans_entreprise = ligne(current_position="Comptable", email="a@exemple.test")
        sans_poste = ligne(current_company="Exemple SA", email="b@exemple.test")

        resume = importer([sans_entreprise, sans_poste])

        self.assertFalse(Experience.objects.exists())
        self.assertEqual(
            resume.a_verifier,
            {
                "poste actuel sans intitulé ou sans entreprise : non repris": [
                    sans_entreprise["user_id"],
                    sans_poste["user_id"],
                ]
            },
        )

    def test_un_poste_trop_long_est_coupe_et_signale(self):
        donnees = ligne(current_position="x" * 151, current_company="Exemple SA")

        resume = importer([donnees])

        self.assertEqual(Experience.objects.get().intitule, "x" * 150)
        self.assertEqual(
            resume.a_verifier, {"poste actuel coupé à 150 caractères": [donnees["user_id"]]}
        )

    def test_relancer_met_le_poste_a_jour_sans_doublon(self):
        donnees = ligne(current_position="Comptable", current_company="Exemple SA")
        importer([donnees])

        donnees |= {"current_position": "Directrice financière"}
        importer([donnees])
        importer([donnees | {"current_position": "", "current_company": ""}])

        poste = Experience.objects.get()  # gardé quand les colonnes sont vidées
        self.assertEqual(poste.intitule, "Directrice financière")

    def test_une_relance_ne_touche_pas_le_parcours_d_un_membre_deja_venu(self):
        donnees = ligne(current_position="Comptable", current_company="Exemple SA")
        importer([donnees])
        membre = Membre.objects.get()
        membre.set_password("Un-mot-de-passe-2026")
        membre.save()
        poste = Experience.objects.get()
        poste.debut = 2019  # il a complété son poste sur le nouveau site
        poste.save()

        importer([donnees | {"current_position": "Directrice financière"}])

        poste.refresh_from_db()
        self.assertEqual((poste.intitule, poste.debut), ("Comptable", 2019))
        self.assertEqual(Experience.objects.count(), 1)


class FormationsImporteesTests(TestCase):
    """Les colonnes degree, campus et promotion_year deviennent des formations (#84, PR C)."""

    def formations(self):
        return sorted(
            (f.diplome.nom, f.site.nom if f.site else None, f.promo)
            for f in Formation.objects.select_related("diplome", "site")
        )

    def test_un_diplome_un_site_une_promo(self):
        resume = importer([ligne(degree="BTS SIO", campus="ENC Bessières", promotion_year="2017")])

        self.assertEqual(self.formations(), [("BTS SIO", "ENC Bessières", 2017)])
        self.assertEqual((resume.formations, dict(resume.a_verifier)), (1, {}))

    def test_plusieurs_diplomes_l_annee_va_au_dernier_cite(self):
        donnees = ligne(degree="BTS CG / DCG", campus="ENC Bessières", promotion_year="2019")

        resume = importer([donnees])

        attendu = [("BTS CG", "ENC Bessières", None), ("DCG", "ENC Bessières", 2019)]
        self.assertEqual(self.formations(), attendu)
        raison = "plusieurs diplômes : l'année va au dernier cité"
        self.assertEqual(resume.a_verifier[raison], [donnees["user_id"]])

    def test_deux_sites_ou_aucun_le_site_reste_vide(self):
        deux = ligne(degree="BTS SIO", campus="ENC Bessières / ENC Bessières Apprentissage")
        aucun = ligne(degree="DCG", campus="", email="autre@exemple.test")

        resume = importer([deux, aucun])

        self.assertEqual(self.formations(), [("BTS SIO", None, None), ("DCG", None, None)])
        self.assertEqual(resume.a_verifier["deux sites : site laissé vide"], [deux["user_id"]])

    def test_un_diplome_inconnu_est_signale_et_pas_cree(self):
        donnees = ligne(degree="BTS SIO / LICENCE PRO", promotion_year="2020")

        resume = importer([donnees])

        self.assertEqual(self.formations(), [("BTS SIO", None, None)])
        self.assertEqual(resume.a_verifier["diplôme inconnu : LICENCE PRO"], [donnees["user_id"]])
        self.assertEqual(Diplome.objects.count(), 20)  # rien n'est créé en silence

    def test_le_nom_du_diplome_est_retrouve_sans_tenir_compte_des_majuscules(self):
        importer([ligne(degree="bts sio", campus="enc bessières", promotion_year="2017")])

        self.assertEqual(self.formations(), [("BTS SIO", "ENC Bessières", 2017)])

    def test_une_promo_sans_diplome_ou_hors_bornes_est_signalee(self):
        sans_diplome = ligne(promotion_year="2017")
        hors_bornes = ligne(degree="DCG", promotion_year="1890", email="autre@exemple.test")

        resume = importer([sans_diplome, hors_bornes])

        self.assertEqual(self.formations(), [("DCG", None, None)])
        self.assertEqual(resume.a_verifier["promo sans diplôme"], [sans_diplome["user_id"]])
        self.assertEqual(
            resume.a_verifier["promo hors de 1950-2100 : 1890"], [hors_bornes["user_id"]]
        )

    def test_un_diplome_cite_deux_fois_ne_compte_qu_une_fois(self):
        importer([ligne(degree="DCG / DCG", promotion_year="2020")])

        self.assertEqual(self.formations(), [("DCG", None, 2020)])

    def test_relancer_met_la_promo_a_jour_sans_doublon(self):
        donnees = ligne(degree="BTS SIO", campus="ENC Bessières", promotion_year="2017")
        importer([donnees])
        donnees["promotion_year"] = "2018"

        importer([donnees])

        self.assertEqual(self.formations(), [("BTS SIO", "ENC Bessières", 2018)])


class LectureEtCommandeTests(TestCase):
    def ecrire(self, dossier, lignes):
        chemin = Path(dossier) / "directory.csv"
        ecrire_export_factice(lignes, chemin)
        return chemin

    def test_lit_le_csv_avec_bom_et_refuse_un_autre_format(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = self.ecrire(dossier, [ligne()])
            self.assertEqual(lire_csv(chemin)[0]["first_name"], "Inès")

            autre = Path(dossier) / "autre.csv"
            autre.write_text("nom,prenom\nMartin,Inès\n", encoding="utf-8")
            with self.assertRaises(FormatInattendu):
                lire_csv(autre)

    def test_la_commande_affiche_le_rapport_sans_donnee_personnelle(self):
        sans_email, deux = (
            ligne(email=""),
            ligne(category="Alumni / Recruteur", email="b@exemple.test"),
        )
        with tempfile.TemporaryDirectory() as dossier:
            chemin = self.ecrire(dossier, [ligne(), sans_email, deux])
            sortie = StringIO()
            call_command("importer_datalumni", str(chemin), stdout=sortie)

        texte = sortie.getvalue()
        self.assertIn("2 membres créés, 0 mis à jour, 1 ignorés", texte)
        self.assertIn(
            f"pas d'adresse e-mail (elle est obligatoire) (1) :\n  {sans_email['user_id']}",
            texte,
        )
        self.assertIn(
            f"plusieurs catégories : la première est gardée (1) :\n  {deux['user_id']}", texte
        )
        self.assertNotIn("MARTIN", texte)  # ni nom ni e-mail dans le terminal
        self.assertNotIn("exemple.test", texte)

    def test_la_commande_compte_a_part_les_comptes_deja_venus(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = self.ecrire(dossier, [ligne()])
            call_command("importer_datalumni", str(chemin), stdout=StringIO())
            membre = Membre.objects.get()
            membre.set_password("Un-mot-de-passe-2026")
            membre.save()
            sortie = StringIO()
            call_command("importer_datalumni", str(chemin), stdout=sortie)

        self.assertIn("0 membres créés, 0 mis à jour, 0 ignorés", sortie.getvalue())
        self.assertIn("1 déjà venus sur le nouveau site : non modifiés", sortie.getvalue())

    def test_la_commande_refuse_un_fichier_introuvable_ou_d_un_autre_format(self):
        with self.assertRaises(CommandError):
            call_command("importer_datalumni", "exports/n-existe-pas.csv")
        with tempfile.TemporaryDirectory() as dossier:
            autre = Path(dossier) / "autre.csv"
            autre.write_text("nom\nMartin\n", encoding="utf-8")
            with self.assertRaises(CommandError):
                call_command("importer_datalumni", str(autre))

    def test_un_identifiant_du_rapport_se_retrouve_dans_l_administration(self):
        donnees = ligne()
        importer([donnees])
        self.client.force_login(Membre.objects.create_superuser("admin@exemple.test", "x"))

        trouve = self.client.get(
            reverse("admin:membres_membre_changelist"), {"q": donnees["user_id"]}
        )

        self.assertEqual([m.email for m in trouve.context["cl"].result_list], [donnees["email"]])


def ecrire(dossier, lignes):
    chemin = Path(dossier) / "directory.csv"
    ecrire_export_factice(lignes, chemin)
    return chemin


class BilanTests(TestCase):
    """Le bilan de fin d'import et l'option --rapport (#158)."""

    def test_le_bilan_ne_compte_que_les_comptes_importes(self):
        importer(
            [
                ligne(degree="BTS SIO", campus="ENC Bessières", promotion_year="2017"),
                ligne(account_status="False", email="jamais@exemple.test", degree="DCG"),
                ligne(category="", email="sans.categorie@exemple.test"),
            ]
        )
        venu = Membre.objects.get(email="ines.martin.1@exemple.test")
        venu.set_password("Un-mot-de-passe-2026")
        venu.save()
        EmailAddress.objects.filter(user=venu).update(verified=True)
        # Inscrit sur le nouveau site, pas chez Datalumni : hors du bilan.
        Membre.objects.create_superuser("admin@exemple.test", "x")

        self.assertEqual(
            bilan(),
            Bilan(
                comptes=3,
                actives=2,
                dans_l_annuaire=2,
                mots_de_passe=1,
                adresses_verifiees=1,
                formations=2,
                sans_site=1,
                sans_promo=1,
                sans_categorie=1,
            ),
        )

    def test_la_commande_affiche_le_bilan_sans_donnee_personnelle(self):
        with tempfile.TemporaryDirectory() as dossier:
            jamais = ligne(account_status="False", email="b@exemple.test")
            chemin = ecrire(dossier, [ligne(), jamais])
            sortie = StringIO()
            call_command("importer_datalumni", str(chemin), stdout=sortie)

        texte = sortie.getvalue()
        self.assertIn(
            "Bilan des comptes importés :\n"
            "  2 comptes, dont 1 activés\n"
            "  1 dans l'annuaire\n"
            "  0 mots de passe définis, 0 adresses vérifiées\n"
            "  0 formations, dont 0 sans site et 0 sans promo\n"
            "  0 sans catégorie\n",
            texte,
        )
        self.assertNotIn("exemple.test", texte)

    def test_le_rapport_va_dans_le_fichier_et_le_terminal_garde_les_titres(self):
        sans_email = ligne(email="")
        titre = "Ignorés : pas d'adresse e-mail (elle est obligatoire) (1) :"
        with tempfile.TemporaryDirectory() as dossier:
            chemin = ecrire(dossier, [ligne(), sans_email])
            fichier = Path(dossier) / "rapport.txt"
            sortie = StringIO()
            call_command("importer_datalumni", str(chemin), rapport=str(fichier), stdout=sortie)
            contenu = fichier.read_text(encoding="utf-8")

        self.assertIn(f"{titre}\n  {sans_email['user_id']}\n", contenu)
        self.assertIn(titre, sortie.getvalue())
        self.assertNotIn(sans_email["user_id"], sortie.getvalue())
        self.assertIn(f"Rapport complet : {fichier}", sortie.getvalue())

    def test_un_dossier_de_rapport_introuvable_est_refuse_avant_l_import(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = ecrire(dossier, [ligne()])
            absent = Path(dossier) / "absent" / "rapport.txt"
            with self.assertRaises(CommandError):
                call_command("importer_datalumni", str(chemin), rapport=str(absent))

        self.assertFalse(Membre.objects.exists())
