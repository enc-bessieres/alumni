"""
Remplit les autres pages légales avec le texte de l'ENC (#190) : pour l'instant la charte
du mentorat, reprise de Datalumni et adaptée au fonctionnement du nouveau site.

Même principe que la migration 0004 : un fichier par page dans textes/, figé avec cette
migration, et une page déjà remplie dans le back-office n'est pas écrasée.
"""

from pathlib import Path

from django.db import migrations
from django.utils import timezone

from django_prose_editor.fields import create_sanitizer

TEXTES = Path(__file__).parent / "textes"
PAGES = {
    "a-propos": "0005_a-propos.html",
    "charte-du-mentorat": "0005_charte-du-mentorat.html",
    "mentions-legales": "0005_mentions-legales.html",
}

# Même liste que les migrations 0003 et 0004, figée pour la même raison.
EXTENSIONS = {
    "Heading": {"levels": [2, 3]},
    "Bold": True,
    "Italic": True,
    "BulletList": True,
    "OrderedList": True,
    "ListItem": True,
    "Blockquote": True,
    "Link": {"enableTarget": False, "protocols": ["http", "https", "mailto"]},
}

nettoyer = create_sanitizer(EXTENSIONS)


def remplir_les_pages(apps, schema_editor):
    Page = apps.get_model("pages_libres", "Page")
    for slug, fichier in PAGES.items():
        texte = nettoyer((TEXTES / fichier).read_text(encoding="utf-8"))
        # update() ne touche pas à modifiee_le (auto_now) : on la met à jour nous-mêmes.
        Page.objects.filter(slug=slug, contenu__contains="À COMPLÉTER").update(
            contenu=texte, modifiee_le=timezone.now()
        )


class Migration(migrations.Migration):
    dependencies = [("pages_libres", "0004_texte_des_cgu")]

    operations = [migrations.RunPython(remplir_les_pages, migrations.RunPython.noop)]
