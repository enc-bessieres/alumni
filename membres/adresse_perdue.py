"""
« Je n'ai plus accès à cette adresse » (#153, première partie).

Un formulaire sans connexion, qui enregistre une demande pour l'équipe. La page répond
toujours la même chose, que l'ancienne adresse existe ou non : elle ne révèle pas qui est
inscrit. Le changement d'adresse lui-même se fait dans le back-office, par un administrateur
seulement (deuxième partie de #153).
"""

from allauth.core import ratelimit
from django import forms
from django.shortcuts import redirect, render

from .models import DemandeAdresse, Membre


class DemandeAdresseForm(forms.ModelForm):
    # Champ piège : invisible pour un humain, rempli par les robots (comme à l'inscription).
    site_web = forms.CharField(label="Ne pas remplir ce champ", required=False)

    class Meta:
        model = DemandeAdresse
        fields = [
            "prenom",
            "nom",
            "nom_de_naissance",
            "promo",
            "diplome",
            "ancienne_adresse",
            "nouvelle_adresse",
            "message",
        ]
        labels = {
            "prenom": "Prénom",
            "nom": "Nom",
            "nom_de_naissance": "Nom de naissance, s'il est différent",
            "promo": "Année de promo",
            "diplome": "Diplôme obtenu à l'ENC Bessières",
            "ancienne_adresse": "Ancienne adresse e-mail (celle du compte)",
            "nouvelle_adresse": "Nouvelle adresse e-mail",
            "message": "Message pour l'équipe (facultatif)",
        }
        widgets = {"message": forms.Textarea(attrs={"rows": 4})}

    def clean(self):
        donnees = super().clean()
        ancienne = (donnees.get("ancienne_adresse") or "").lower()
        nouvelle = (donnees.get("nouvelle_adresse") or "").lower()
        if ancienne and ancienne == nouvelle:
            self.add_error("nouvelle_adresse", "La nouvelle adresse doit être différente.")
        return donnees


def adresse_perdue(request):
    formulaire = DemandeAdresseForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        # Un robot a rempli le champ piège : même réponse, rien n'est enregistré.
        if formulaire.cleaned_data["site_web"]:
            return redirect("membres:demande_transmise")
        # La limite d'inscription d'allauth (5 par minute, 20 par heure pour une IP) : une
        # demande, comme une inscription, se fait sans connexion.
        if not ratelimit.consume(request, action="signup"):
            formulaire.add_error(None, "Trop de demandes. Réessayez dans quelques minutes.")
        else:
            demande = formulaire.save(commit=False)
            demande.membre = Membre.objects.filter(email__iexact=demande.ancienne_adresse).first()
            demande.save()
            return redirect("membres:demande_transmise")
    return render(request, "membres/adresse_perdue.html", {"form": formulaire})


def demande_transmise(request):
    return render(request, "membres/demande_transmise.html")
