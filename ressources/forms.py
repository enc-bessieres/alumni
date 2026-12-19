from django import forms

from moderation.filtres import mots_trouves

from .models import Ressource


class Proposition(forms.ModelForm):
    """Un membre propose un lien. Le dépôt de documents reste à l'école, dans le back-office."""

    class Meta:
        model = Ressource
        fields = ["titre", "categorie", "lien", "description"]
        labels = {"lien": "Adresse du lien", "description": "En une phrase : à quoi sert-elle ?"}
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["lien"].required = True
        self.fields["lien"].widget.attrs["placeholder"] = "https://"
        self.fields["categorie"].empty_label = "Choisir une catégorie"

    def clean(self):
        donnees = super().clean()
        # La même liste noire que les posts et les articles.
        texte = f"{donnees.get('titre', '')} {donnees.get('description', '')}"
        mots = mots_trouves(texte)
        if mots:
            raise forms.ValidationError(
                "Votre proposition contient un mot interdit : %(mots)s. Merci de la reformuler.",
                params={"mots": ", ".join(mots)},
            )
        return donnees
