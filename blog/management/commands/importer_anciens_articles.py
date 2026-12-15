"""
Reprend les articles de l'ancien site, décrits à la main dans un fichier JSON.

    python manage.py importer_anciens_articles anciens-articles.json

Rejouable : un article est retrouvé par son adresse, jamais créé deux fois.
"""

import json
from datetime import date, datetime, time
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_slug
from django.db import transaction
from django.utils import timezone

from blog.models import Article
from images.outils import TAILLE_MAX, nettoyer_image
from texte_riche.champs import nettoyer

CHAMPS_OBLIGATOIRES = ("adresse", "titre", "contenu", "publie_le")

# Champ du fichier : (champ de l'article, nom dans le message). La longueur maximale est
# lue dans le modèle, pour suivre le modèle si elle change.

LONGUEURS = {
    "adresse": ("slug", "l'adresse"),
    "titre": ("titre", "le titre"),
    "resume": ("resume", "le résumé"),
    "texte_alternatif": ("texte_alternatif", "le texte alternatif"),
}


def date_de_publication(texte):
    """« 2024-05-12 » devient le 12 mai 2024 à midi, heure de Paris."""
    return timezone.make_aware(datetime.combine(date.fromisoformat(texte), time(12)))


class Command(BaseCommand):
    help = "Reprend les articles de l'ancien site, décrits à la main dans un fichier JSON."

    def add_arguments(self, parser):
        parser.add_argument("fichier", help="le fichier JSON des anciens articles")

    def handle(self, *args, fichier, **options):
        chemin = Path(fichier)
        if not chemin.exists():
            raise CommandError(f"Fichier introuvable : {chemin}")
        try:
            anciens = json.loads(chemin.read_text(encoding="utf-8"))
        except json.JSONDecodeError as erreur:
            raise CommandError(f"Ce n'est pas un fichier JSON valide : {erreur}") from None
        if not isinstance(anciens, list):
            raise CommandError("Le fichier doit contenir une liste d'articles : [{...}, {...}].")

        # D'abord tout vérifier, puis tout écrire d'un coup : un fichier avec une erreur
        # ne laisse jamais la moitié des articles dans la base.
        adresses = set()
        for numero, ancien in enumerate(anciens, start=1):
            self.verifier(numero, ancien, chemin.parent)
            if ancien["adresse"] in adresses:
                raise CommandError(
                    f"Article n° {numero} : l'adresse {ancien['adresse']} est déjà utilisée "
                    "par un autre article du fichier."
                )
            adresses.add(ancien["adresse"])
        crees = mis_a_jour = 0
        with transaction.atomic():
            for ancien in anciens:
                if self.reprendre(ancien, chemin.parent):
                    crees += 1
                else:
                    mis_a_jour += 1

        self.stdout.write(self.style.SUCCESS(f"{crees} articles créés, {mis_a_jour} mis à jour."))

    def reprendre(self, ancien, dossier):
        """Crée l'article, ou le met à jour s'il existe déjà. Renvoie True s'il est nouveau."""
        article, cree = Article.objects.update_or_create(
            slug=ancien["adresse"],
            defaults={
                "titre": ancien["titre"],
                "resume": ancien.get("resume") or "",
                "contenu": nettoyer(ancien["contenu"]),
                "statut": Article.Statut.PUBLIE,
                "publie_le": date_de_publication(ancien["publie_le"]),
                "texte_alternatif": ancien.get("texte_alternatif") or "",
            },
        )
        if ancien.get("image") and not article.image:
            with open(dossier / ancien["image"], "rb") as image:
                article.image = nettoyer_image(File(image, name=Path(ancien["image"]).name))
                article.save()
        return cree

    def verifier(self, numero, ancien, dossier):
        """Arrête tout avant d'écrire un article incomplet."""
        if not isinstance(ancien, dict):
            raise CommandError(f"Article n° {numero} : un article s'écrit entre accolades {{...}}.")
        manquants = [champ for champ in CHAMPS_OBLIGATOIRES if not ancien.get(champ)]
        if manquants:
            raise CommandError(f"Article n° {numero} : il manque {', '.join(manquants)}.")
        try:
            date.fromisoformat(ancien["publie_le"])
        except ValueError:
            raise CommandError(f"Article n° {numero} : la date doit s'écrire AAAA-MM-JJ.") from None
        if ancien.get("image"):
            image = dossier / ancien["image"]
            if not image.exists():
                raise CommandError(f"Article n° {numero} : image introuvable ({image.name}).")
            if image.stat().st_size > TAILLE_MAX:
                raise CommandError(f"Article n° {numero} : l'image dépasse 5 Mo.")
            if not ancien.get("texte_alternatif"):
                raise CommandError(f"Article n° {numero} : décrivez l'image (texte_alternatif).")

        for champ, (champ_article, nom) in LONGUEURS.items():
            longueur = Article._meta.get_field(champ_article).max_length
            if len(ancien.get(champ) or "") > longueur:
                raise CommandError(f"Article n° {numero} : {nom} dépasse {longueur} caractères.")
        try:
            validate_slug(ancien["adresse"])
        except ValidationError:
            raise CommandError(
                f"Article n° {numero} : l'adresse ne doit contenir que des lettres sans accent, "
                "des chiffres et des tirets."
            ) from None
