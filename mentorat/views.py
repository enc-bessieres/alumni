from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.cache import patch_vary_headers
from django.views.decorators.http import require_GET, require_http_methods

from membres.droits import reserve_aux_membres_valides
from membres.views import membres_de_l_annuaire

from .forms import ROLES_QUI_ACCOMPAGNENT, FiltreDesMentors, PreferencesMentorat
from .models import ProfilMentorat, Sujet


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
def mes_preferences(request):
    """Un membre validé se déclare mentor ou mentoré, ou arrête le mentorat (règle 3)."""
    # Toujours le profil du membre connecté : on ne peut pas modifier celui d'un autre.
    profil = ProfilMentorat.objects.filter(membre=request.user).first()
    donnees = request.POST if request.method == "POST" else None
    formulaire = PreferencesMentorat(donnees, instance=profil)

    if request.method == "POST" and formulaire.is_valid():
        role = formulaire.cleaned_data["role"]
        if role:
            profil = formulaire.save(commit=False)
            profil.membre = request.user
            profil.role = role
            profil.save()
            formulaire.save_m2m()  # les sujets, enregistrés une fois le profil créé
            messages.success(request, "Vos préférences de mentorat sont enregistrées.")
        else:
            if profil:
                profil.delete()
            messages.success(request, "Vous ne participez pas au mentorat.")
        # Après un envoi, on revient sur la page : un rechargement ne renvoie pas le formulaire.
        return redirect("mentorat:mes_preferences")

    contexte = {"formulaire": formulaire, "sujets_existent": Sujet.objects.exists()}
    return render(request, "mentorat/mes_preferences.html", contexte)


@require_GET
@reserve_aux_membres_valides
def liste_des_mentors(request):
    """Les mentors, filtrables par sujet. Réservée aux membres validés (règle 3)."""
    filtre = FiltreDesMentors(request.GET)
    filtre.is_valid()  # un sujet inconnu est ignoré : on montre alors tous les mentors
    # Seulement les membres que l'annuaire a le droit de montrer (règle 5).
    mentors = (
        ProfilMentorat.objects.filter(
            role__in=ROLES_QUI_ACCOMPAGNENT, membre__in=membres_de_l_annuaire()
        )
        .select_related("membre")
        .prefetch_related("sujets")
        .order_by("membre__nom", "membre__prenom", "pk")
    )
    if filtre.cleaned_data.get("sujet"):
        mentors = mentors.filter(sujets=filtre.cleaned_data["sujet"])
    contexte = {"filtre": filtre, "mentors": mentors}

    # Comme l'annuaire : HTMX ne redemande que la liste, un retour arrière la page entière.
    partiel = (
        "HX-Request" in request.headers and "HX-History-Restore-Request" not in request.headers
    )
    gabarit = "mentorat/_mentors.html" if partiel else "mentorat/liste.html"
    reponse = render(request, gabarit, contexte)
    patch_vary_headers(reponse, ["HX-Request"])
    return reponse
