from django import forms

from moderation.filtres import mots_trouves

from .models import Demande


class DemandeForm(forms.ModelForm):
    class Meta:
        model = Demande
        fields = ["sorte", "texte"]
        widgets = {"texte": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["sorte"].choices = [("", "Choisir…"), *Demande.Sorte.choices]

    def clean_texte(self):
        texte = self.cleaned_data["texte"]
        # La même liste noire que les posts et les articles.
        mots = mots_trouves(texte)
        if mots:
            raise forms.ValidationError(
                "Votre demande contient un mot interdit : %(mots)s. Merci de la reformuler.",
                params={"mots": ", ".join(mots)},
            )
        return texte
