"""
Remplit les pages CGU et confidentialité avec le texte de l'ENC (#81).

Le texte vient de M. Chenut, corrigé par l'équipe pour décrire le vrai site, avec l'accord de
M. Robert, puis validé par M. Chenut (DPO) le 15 décembre 2026. Il est rangé à côté,
dans textes/ : un fichier par page, figé avec cette migration.

Une page déjà remplie dans le back-office n'est pas écrasée : on ne remplace que le texte
« À COMPLÉTER » posé par la migration 0002.
"""

from pathlib import Path

from django.db import migrations
from django.utils import timezone

from django_prose_editor.fields import create_sanitizer

TEXTES = Path(__file__).parent / "textes"
PAGES = {"cgu": "0004_cgu.html", "confidentialite": "0004_confidentialite.html"}

# Même liste que la migration 0003, figée pour la même raison.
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
    dependencies = [("pages_libres", "0003_texte_vers_html")]

    operations = [migrations.RunPython(remplir_les_pages, migrations.RunPython.noop)]
