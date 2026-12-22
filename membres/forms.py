from django import forms
from django.core.files.uploadedfile import UploadedFile

from images.outils import photo_de_profil, verifier_taille
from referentiels.models import Diplome, Formation, Secteur, Site

from .models import Experience, Membre


class FiltresAnnuaire(forms.Form):
    """
    La recherche et les filtres de l'annuaire. Ils arrivent dans l'adresse (?q=…&promo=…) :
    une recherche se partage par un simple lien. Tous les champs sont facultatifs.
    """

    TRIS = [
        ("", "Nom"),
        ("promo", "Promo la plus récente"),
        ("recents", "Derniers inscrits"),
    ]

    q = forms.CharField(label="Nom, poste ou entreprise", required=False, max_length=100)
    categorie = forms.ChoiceField(
        label="Catégorie",
        required=False,
        choices=[("", "Toutes")] + Membre.Categorie.choices,
    )
    site = forms.ModelChoiceField(
        label="Site", required=False, queryset=Site.objects.all(), empty_label="Tous"
    )
    diplome = forms.ModelChoiceField(
        label="Diplôme", required=False, queryset=Diplome.objects.all(), empty_label="Tous"
    )
    promo = forms.TypedChoiceField(label="Promo", required=False, coerce=int, empty_value=None)
    secteur = forms.ModelChoiceField(
        label="Secteur", required=False, queryset=Secteur.objects.all(), empty_label="Tous"
    )
    lieu = forms.CharField(
        label="Ville ou pays",
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={"data-ville": ""}),
    )
    recherche = forms.BooleanField(label="En recherche d'opportunité", required=False)
    tri = forms.ChoiceField(label="Trier par", required=False, choices=TRIS)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Seulement les promos qui existent, de la plus récente à la plus ancienne.
        # Une formation importée peut ne pas avoir de promo (#84) : pas d'option vide en double.
        promos = (
            Formation.objects.exclude(promo=None)
            .order_by("-promo")
            .values_list("promo", flat=True)
            .distinct()
        )
        self.fields["promo"].choices = [("", "Toutes")] + [(p, p) for p in promos]


class ParametresForm(forms.ModelForm):
    """
    Les réglages que le membre change lui-même. Seuls les champs listés ici peuvent être
    modifiés : un champ ajouté à la main dans la requête (is_staff, groupes…) est ignoré.
    """

    class Meta:
        model = Membre
        fields = [
            "visible_dans_annuaire",
            "email_visible",
            "linkedin",
            "resume_hebdo",
            "messages_de_l_ecole",
        ]
        labels = {
            "messages_de_l_ecole": "Recevoir les messages de l'école par e-mail",
            "resume_hebdo": "Recevoir le résumé de la semaine par e-mail",
            "visible_dans_annuaire": "Apparaître dans l'annuaire",
            "email_visible": "Montrer mon adresse e-mail sur ma fiche",
            "linkedin": "Mon profil LinkedIn",
        }
        help_texts = {
            "visible_dans_annuaire": (
                "Les membres validés voient votre nom, votre catégorie et vos diplômes, jamais "
                "votre adresse e-mail. Décochez pour ne plus apparaître dans l'annuaire."
            ),
            "email_visible": "Seuls les membres validés voient votre fiche.",
            "linkedin": "Facultatif. Par exemple https://www.linkedin.com/in/prenom-nom/",
        }
        # Le lecteur d'écran lit l'explication avec chaque champ (accessibilité).
        widgets = {
            "visible_dans_annuaire": forms.CheckboxInput(
                attrs={"aria-describedby": "id_visible_dans_annuaire_aide"}
            ),
            "email_visible": forms.CheckboxInput(
                attrs={"aria-describedby": "id_email_visible_aide"}
            ),
            "linkedin": forms.URLInput(attrs={"aria-describedby": "id_linkedin_aide"}),
        }


class ExperienceForm(forms.ModelForm):
    """
    Une ligne du parcours. L'année de début est obligatoire, sauf pour une ligne déjà enregistrée
    sans année : le poste actuel repris de Datalumni (#214). Sans ça, le membre importé devrait
    inventer une année pour enregistrer son profil.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.debut is None:
            self.fields[
                "debut"
            ].help_text = "Reprise de Datalumni sans année : ajoutez-la si vous voulez."
        else:
            self.fields["debut"].required = True


# Le parcours (#59) : toutes les expériences du membre dans un seul formulaire, plus une ligne vide
# pour en ajouter une. Le jeu de formulaires est lié au membre connecté : il ne peut ni voir ni
# modifier les expériences d'un autre, même en trafiquant les identifiants envoyés.
ParcoursFormSet = forms.inlineformset_factory(
    Membre,
    Experience,
    form=ExperienceForm,
    fields=["intitule", "organisation", "service", "secteur", "lieu", "debut", "fin"],
    extra=1,
    can_delete=True,
    can_delete_extra=False,  # pas de case « Supprimer » sur la ligne vide
    max_num=20,
    validate_max=True,
)


class SituationForm(forms.ModelForm):
    """La situation du membre, en haut de la page Profil : seuls ces champs sont modifiables."""

    class Meta:
        model = Membre
        fields = ["localisation", "secteur", "recherche_opportunite"]
        # data-ville : static/js/villes.js propose les communes pendant la saisie.
        widgets = {"localisation": forms.TextInput(attrs={"data-ville": ""})}
        labels = {
            "localisation": "Où vivez-vous ?",
            "secteur": "Secteur d'activité",
            "recherche_opportunite": "Je suis en recherche d'opportunité",
        }
        help_texts = {
            "localisation": (
                "Facultatif. Une ville ou un pays, par exemple « Lyon ». "
                "Tapez un code postal pour retrouver la ville."
            ),
            "recherche_opportunite": (
                "Un emploi, un stage ou une alternance : les membres validés le voient sur votre "
                "fiche."
            ),
        }


class PhotoForm(forms.ModelForm):
    """La photo de profil : un fichier du poste, ou une prise de vue de la webcam."""

    class Meta:
        model = Membre
        fields = ["photo"]
        widgets = {"photo": forms.FileInput(attrs={"accept": "image/*"})}

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        if not isinstance(photo, UploadedFile):
            raise forms.ValidationError("Choisissez une image, ou prenez une photo.")
        verifier_taille(photo)
        return photo_de_profil(photo)
