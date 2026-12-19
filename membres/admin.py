from django.contrib import admin, messages
from django.contrib.admin.utils import unquote
from django.contrib.auth.admin import UserAdmin
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect
from django.urls import path

from . import adresse_perdue
from .droits import peut_gerer_le_compte, peut_modifier_le_compte
from .models import DemandeAdresse, Membre

# Ce qu'un validateur ne peut pas modifier : il ne touche qu'au statut de l'inscription.
CHAMPS_DU_COMPTE = [
    "email",
    "civilite",
    "prenom",
    "nom",
    "nom_de_naissance",
    "categorie",
    "is_active",
    "is_staff",
    "groups",
]
# Réservés aux superutilisateurs : un administrateur donne des groupes, pas des permissions.
CHAMPS_DU_SUPERUTILISATEUR = ["is_superuser", "user_permissions"]


@admin.register(Membre)
class MembreAdmin(UserAdmin):
    """
    Back-office des membres, fourni par Django. On choisit les champs affichés, et on applique
    les règles de membres/droits.py : on ne décide pas ici qui a le droit.
    """

    list_display = [
        "nom",
        "prenom",
        "email",
        "categorie",
        "statut_inscription",
        "compte_active",
        "cree_le",
        "is_staff",
    ]
    # Les validateurs trouvent les inscriptions à valider avec les filtres « statut » (en attente)
    # et « créé le » (par exemple les 7 derniers jours) : décision 0005.
    list_filter = [
        "statut_inscription",
        "compte_active",
        "cree_le",
        "categorie",
        "groups",
        "is_staff",
    ]
    # legacy_id : retrouver un membre signalé par le rapport d'import (#84).
    search_fields = ["nom", "prenom", "nom_de_naissance", "email", "legacy_id"]
    ordering = ["nom", "prenom"]
    # Les choix du membre (annuaire, e-mail, LinkedIn) : l'équipe les voit, sans les changer.
    # compte_active aussi : c'est la première connexion du membre qui l'active (#85).
    readonly_fields = [
        "legacy_id",
        "compte_active",
        "last_login",
        "cree_le",
        "visible_dans_annuaire",
        "email_visible",
        "linkedin",
        "localisation",
        "secteur",
        "recherche_opportunite",
        "visible_recruteurs",
        "cgu_acceptees_le",
    ]
    filter_horizontal = ["groups", "user_permissions"]

    fieldsets = [
        (None, {"fields": ["email", "password"]}),
        (
            "Identité",
            {"fields": ["civilite", "prenom", "nom", "nom_de_naissance", "categorie"]},
        ),
        (
            "Inscription",
            {"fields": ["statut_inscription", "compte_active", "is_active", "cgu_acceptees_le"]},
        ),
        # Les choix du membre (Paramètres) : l'équipe les voit, mais ne les change pas.
        ("Annuaire et fiche", {"fields": ["visible_dans_annuaire", "email_visible", "linkedin"]}),
        # La situation (Profil), et visible_recruteurs repris de Datalumni (#169).
        (
            "Situation",
            {
                "fields": [
                    "localisation",
                    "secteur",
                    "recherche_opportunite",
                    "visible_recruteurs",
                ]
            },
        ),
        # Le rôle = les groupes (Validateur, Administrateur), définis dans membres/droits.py.
        ("Rôle et droits", {"fields": ["groups", "is_staff", "is_superuser", "user_permissions"]}),
        ("Suivi", {"fields": ["legacy_id", "cree_le", "last_login"]}),
    ]
    add_fieldsets = [
        (
            None,
            {"fields": ["email", "prenom", "nom", "categorie", "password1", "password2"]},
        ),
    ]

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if obj is None or peut_gerer_le_compte(request.user, obj):
            return fieldsets
        # Sans ce droit, ni l'empreinte du mot de passe ni le lien pour le changer.
        return [
            (titre, {**options, "fields": [c for c in options["fields"] if c != "password"]})
            for titre, options in fieldsets
        ]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and "email" in form.changed_data:
            # Changée sur la fiche (demande sans compte relié) : allauth suit (#153).
            adresse_perdue.remplacer_l_adresse_d_allauth(obj)

    def get_readonly_fields(self, request, obj=None):
        champs = list(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser:
            champs += CHAMPS_DU_SUPERUTILISATEUR
        if not peut_gerer_le_compte(request.user, obj):
            champs += CHAMPS_DU_COMPTE
        if not request.user.has_perm("membres.valider_inscription"):
            champs.append("statut_inscription")
        return list(dict.fromkeys(champs))  # sans doublon

    def has_change_permission(self, request, obj=None):
        if obj is not None and not peut_modifier_le_compte(request.user, obj):
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        # Django la vérifie aussi pour chaque ligne de la suppression en masse.
        if obj is not None and not peut_modifier_le_compte(request.user, obj):
            return False
        return super().has_delete_permission(request, obj)

    def user_change_password(self, request, id, form_url=""):
        membre = self.get_object(request, unquote(id))
        if membre is not None and not peut_gerer_le_compte(request.user, membre):
            raise PermissionDenied
        return super().user_change_password(request, id, form_url)


@admin.register(DemandeAdresse)
class DemandeAdresseAdmin(admin.ModelAdmin):
    """
    Les demandes « Je n'ai plus accès à cette adresse » (#153), la plus ancienne d'abord.
    Visibles des administrateurs seulement (membres/droits.py). Une demande vient toujours du
    formulaire du site : on ne la crée pas ici, et on n'en modifie que le statut. Le bouton
    « Changer l'adresse et envoyer le lien » change l'adresse du compte (partie 2).
    """

    list_display = ["cree_le", "prenom", "nom", "promo", "ancienne_adresse", "membre", "statut"]
    list_filter = ["statut", "cree_le"]
    search_fields = ["prenom", "nom", "nom_de_naissance", "ancienne_adresse", "nouvelle_adresse"]
    ordering = ["cree_le"]
    readonly_fields = [
        "prenom",
        "nom",
        "nom_de_naissance",
        "promo",
        "diplome",
        "ancienne_adresse",
        "nouvelle_adresse",
        "message",
        "membre",
        "cree_le",
    ]

    autocomplete_fields = ["membre"]
    change_form_template = "admin/membres/demandeadresse/change_form.html"

    def has_add_permission(self, request):
        return False

    def get_readonly_fields(self, request, obj=None):
        champs = list(super().get_readonly_fields(request, obj))
        # Ancienne adresse mal tapée : aucun compte relié. L'administrateur le choisit, après
        # avoir vérifié l'identité ; le bouton apparaît une fois la demande enregistrée.
        if obj and obj.membre is None and obj.statut == DemandeAdresse.Statut.A_TRAITER:
            champs.remove("membre")
        return champs

    def peut_changer_l_adresse(self, request, demande):
        """Le bouton « Changer l'adresse » : demande à traiter, compte trouvé, droit de le gérer."""
        return (
            demande.statut == DemandeAdresse.Statut.A_TRAITER
            and demande.membre is not None
            and peut_gerer_le_compte(request.user, demande.membre)
        )

    def render_change_form(self, request, context, *args, obj=None, **kwargs):
        context["peut_changer_l_adresse"] = obj is not None and self.peut_changer_l_adresse(
            request, obj
        )
        return super().render_change_form(request, context, *args, obj=obj, **kwargs)

    def get_urls(self):
        return [
            path(
                "<int:pk>/changer-adresse/",
                self.admin_site.admin_view(self.changer_adresse),
                name="membres_demandeadresse_changer_adresse",
            ),
            *super().get_urls(),
        ]

    def changer_adresse(self, request, pk):
        """Le bouton du back-office : vérifie les droits, puis adresse_perdue.changer_adresse."""
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        demande = get_object_or_404(DemandeAdresse, pk=pk)
        if not self.has_change_permission(request, demande):
            raise PermissionDenied
        if demande.membre is not None and not peut_gerer_le_compte(request.user, demande.membre):
            raise PermissionDenied
        erreur, avertissement = adresse_perdue.changer_adresse(request, demande)
        if erreur:
            messages.error(request, erreur)
        else:
            self.log_change(request, demande, "Adresse du compte changée")
            messages.success(request, f"L'adresse du compte est maintenant {demande.membre.email}.")
            if avertissement:
                messages.warning(request, avertissement)
        return redirect("admin:membres_demandeadresse_change", pk)
