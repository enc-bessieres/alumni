"""
Les sortes de coup de main passent du code à une table du back-office, chargée avec les sortes
de départ validées par Timothée Robert le 20 décembre 2026. Les demandes déjà posées gardent
leur sorte : les six anciens codes (cv, entretien, metier, stage, etudes, autre) sont conservés.

Cette migration ne passe qu'une fois : ensuite, c'est le back-office qui fait foi.
"""

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import F

# code, nom, nom court, symbole
SORTES = [
    ("cv", "Relire mon CV", "CV", "📄"),
    ("lettre", "Relire ma lettre de motivation", "Lettre", "✉️"),
    ("entretien", "Préparer un entretien", "Entretien", "🎤"),
    ("tenue", "Choisir une tenue adéquate", "Tenue", "👔"),
    ("stage", "Trouver un stage", "Stage", "🔎"),
    ("alternance", "Trouver une alternance", "Alternance", "🧭"),
    ("metier", "Question sur un métier ou une entreprise", "Métier", "☕"),
    ("etudes", "Avis sur une école ou une formation", "Études", "🎓"),
    ("oral", "Préparer un oral (concours, BTS)", "Oral", "🗣️"),
    ("linkedin", "Améliorer mon profil LinkedIn", "LinkedIn", "💼"),
    ("autre", "Autre", "Autre", "🤝"),
]


def charger(apps, schema_editor):
    Sorte = apps.get_model("entraide", "Sorte")
    for rang, (code, nom, court, symbole) in enumerate(SORTES, start=1):
        Sorte.objects.get_or_create(
            code=code, defaults={"nom": nom, "court": court, "symbole": symbole, "ordre": rang * 10}
        )
    # L'ancien code de chaque demande est le code de sa sorte.
    apps.get_model("entraide", "Demande").objects.update(sorte_nouvelle_id=F("sorte"))


class Migration(migrations.Migration):
    dependencies = [("entraide", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="Sorte",
            fields=[
                (
                    "code",
                    models.SlugField(
                        max_length=30, primary_key=True, serialize=False, verbose_name="code"
                    ),
                ),
                (
                    "nom",
                    models.CharField(
                        help_text="Exemple : Relire mon CV", max_length=60, verbose_name="nom"
                    ),
                ),
                (
                    "court",
                    models.CharField(
                        help_text="Pour la pastille qui filtre la liste : CV",
                        max_length=20,
                        verbose_name="nom court",
                    ),
                ),
                (
                    "symbole",
                    models.CharField(
                        default="🤝", help_text="Un émoji.", max_length=8, verbose_name="symbole"
                    ),
                ),
                ("ordre", models.PositiveSmallIntegerField(default=100, verbose_name="ordre")),
            ],
            options={
                "verbose_name": "sorte de coup de main",
                "verbose_name_plural": "sortes de coup de main",
                "ordering": ["ordre", "nom"],
            },
        ),
        migrations.AddField(
            model_name="demande",
            name="sorte_nouvelle",
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.PROTECT, to="entraide.sorte"
            ),
        ),
        migrations.RunPython(charger, migrations.RunPython.noop),
        migrations.RemoveField(model_name="demande", name="sorte"),
        migrations.RenameField(model_name="demande", old_name="sorte_nouvelle", new_name="sorte"),
        migrations.AlterField(
            model_name="demande",
            name="sorte",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                to="entraide.sorte",
                verbose_name="de quoi avez-vous besoin ?",
            ),
        ),
    ]
