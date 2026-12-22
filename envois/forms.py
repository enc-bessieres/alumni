from django import forms

from membres.forms import FiltresAnnuaire

from .models import Envoi


class EnvoiForm(FiltresAnnuaire):
    """
    Les filtres de l'annuaire (une seule définition, dans `membres`), plus l'objet et le message.
    La recherche par nom, la ville et le tri n'ont pas de sens pour écrire à un groupe.
    """

    objet = forms.CharField(label="Objet de l'e-mail", max_length=150)
    message = forms.CharField(
        label="Message",
        max_length=5000,
        widget=forms.Textarea(attrs={"rows": 10}),
        help_text="Le message commence tout seul par « Bonjour Prénom, » et finit par la "
        "signature du réseau. Texte simple, sans mise en forme.",
    )

    FILTRES = ["categorie", "site", "diplome", "promo", "secteur", "recherche"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for champ in ("q", "lieu", "tri"):
            del self.fields[champ]
        self.order_fields(["objet", "message"])

    def filtres(self):
        return {champ: self.cleaned_data.get(champ) for champ in self.FILTRES}

    def cible(self):
        """Les filtres choisis, en clair : « Alumni · BTS SIO · promo 2021 »."""
        choisis = self.filtres()
        morceaux = []
        if choisis["categorie"]:
            morceaux.append(dict(self.fields["categorie"].choices)[choisis["categorie"]])
        morceaux += [str(choisis[c]) for c in ("site", "diplome", "secteur") if choisis[c]]
        if choisis["promo"]:
            morceaux.append(f"promo {choisis['promo']}")
        if choisis["recherche"]:
            morceaux.append("en recherche d'opportunité")
        return " · ".join(morceaux) or "Tous les membres"

    def enregistrer(self, auteur):
        return Envoi.objects.create(
            auteur=auteur,
            objet=self.cleaned_data["objet"],
            message=self.cleaned_data["message"],
            cible=self.cible(),
        )
