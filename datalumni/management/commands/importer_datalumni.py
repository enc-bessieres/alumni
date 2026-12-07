"""
Importe l'annuaire de Datalumni (directory.csv) : un compte par ligne.

    python manage.py importer_datalumni exports/datalumni-factice-directory.csv
    python manage.py importer_datalumni exports/directory.csv --rapport exports/rapport.txt

Rejouable : un membre est retrouvé par son identifiant Datalumni, jamais créé deux fois.
Après le résumé, le bilan donne les contrôles de la bascule (#158). Avec --rapport, la liste
des cas à vérifier va dans un fichier, et le terminal ne garde que leurs titres.
"""

import time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from datalumni.importation import FormatInattendu, bilan, importer, lire_csv


class Command(BaseCommand):
    help = "Importe l'annuaire de Datalumni (directory.csv) : un compte par ligne."

    def add_arguments(self, parser):
        parser.add_argument("fichier", help="le directory.csv de Datalumni, ou l'export factice")
        parser.add_argument(
            "--rapport", help="fichier où écrire la liste des cas à vérifier (sinon : le terminal)"
        )

    def handle(self, *args, fichier, rapport=None, **options):
        chemin = Path(fichier)
        if not chemin.exists():
            raise CommandError(f"Fichier introuvable : {chemin}")
        # Vérifié avant l'import : on n'importe pas 6138 comptes pour échouer à la fin.
        if rapport and not Path(rapport).parent.is_dir():
            raise CommandError(f"Dossier introuvable pour le rapport : {Path(rapport).parent}")
        try:
            lignes = lire_csv(chemin)
        except FormatInattendu as erreur:
            raise CommandError(f"Ce n'est pas un directory.csv de Datalumni : {erreur}") from None

        debut = time.monotonic()
        resume = importer(lignes)
        duree = time.monotonic() - debut

        self.stdout.write(
            self.style.SUCCESS(
                f"{resume.crees} membres créés, {resume.mis_a_jour} mis à jour, "
                f"{len(resume.ignores)} ignorés, en {duree:.0f} s."
            )
        )
        self.stdout.write(f"{resume.formations} formations (diplôme, site et promo).")
        if resume.deja_venus:
            self.stdout.write(
                f"{resume.deja_venus} déjà venus sur le nouveau site : non modifiés par l'import."
            )
        self.afficher_bilan()

        lignes_du_rapport = self.rapport(resume)
        if rapport:
            Path(rapport).write_text("".join(f"{x}\n" for x in lignes_du_rapport), "utf-8")
            # Dans le terminal : les titres et leur nombre, sans les identifiants.
            for ligne in lignes_du_rapport:
                if not ligne.startswith("  "):
                    self.stdout.write(ligne)
            self.stdout.write(f"Rapport complet : {rapport}")
        else:
            for ligne in lignes_du_rapport:
                self.stdout.write(ligne)

    def afficher_bilan(self):
        b = bilan()
        self.stdout.write("Bilan des comptes importés :")
        self.stdout.write(f"  {b.comptes} comptes, dont {b.actives} activés chez Datalumni")
        self.stdout.write(f"  {b.dans_l_annuaire} dans l'annuaire")
        self.stdout.write(
            f"  {b.mots_de_passe} mots de passe définis, {b.adresses_verifiees} adresses vérifiées"
        )
        self.stdout.write(
            f"  {b.formations} formations, dont {b.sans_site} sans site "
            f"et {b.sans_promo} sans promo"
        )
        self.stdout.write(f"  {b.sans_categorie} sans catégorie")

    def rapport(self, resume):
        """
        Les cas à traiter à la main, regroupés par cause. Seulement les identifiants Datalumni :
        sur le vrai export, noms et e-mails sont des données personnelles, ils n'ont rien à
        faire dans un terminal. Un identifiant se recherche dans l'administration des membres.
        """
        lignes = []
        ignores = {}
        for identifiant, raison in resume.ignores:
            ignores.setdefault(raison, []).append(identifiant)
        for raison, identifiants in ignores.items():
            lignes += self.section(f"Ignorés : {raison}", [[i] for i in identifiants])
        for raison, identifiants in resume.a_verifier.items():
            lignes += self.section(f"Importés, à vérifier : {raison}", [[i] for i in identifiants])
        lignes += self.section(
            "Homonymes (même prénom et même nom) : à vérifier, ne jamais fusionner sans preuve",
            resume.homonymes,
        )
        return lignes

    def section(self, titre, groupes):
        if not groupes:
            return []
        return [f"{titre} ({len(groupes)}) :"] + ["  " + ", ".join(g) for g in groupes]
