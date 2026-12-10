from django.contrib import messages
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify

from membres.droits import reserve_aux_membres_valides

from .forms import EvenementPropositionForm
from .models import Evenement, Inscription


def _contexte_inscription(evenement, membre, erreur_inscription=None):
    maintenant = timezone.now()
    nb_inscrits = Inscription.objects.filter(evenement=evenement).count()
    est_inscrit = Inscription.objects.filter(
        evenement=evenement,
        membre=membre,
    ).exists()
    est_commence = evenement.date_debut <= maintenant
    places_restantes = (
        max(0, evenement.places - nb_inscrits) if evenement.places is not None else None
    )
    est_complet = (
        (not est_inscrit) and evenement.places is not None and nb_inscrits >= evenement.places
    )
    return {
        "nb_inscrits": nb_inscrits,
        "places_restantes": places_restantes,
        "est_inscrit": est_inscrit,
        "est_commence": est_commence,
        "est_complet": est_complet,
        "erreur_inscription": erreur_inscription,
    }


@reserve_aux_membres_valides
def liste(request):
    maintenant = timezone.now()
    evenements_publies = Evenement.objects.filter(publie=True).select_related("organisateur")
    evenements_a_venir = evenements_publies.filter(date_debut__gte=maintenant).order_by(
        "date_debut"
    )
    evenements_passes = evenements_publies.filter(date_debut__lt=maintenant).order_by("-date_debut")
    return render(
        request,
        "evenements/liste.html",
        {
            "evenements_a_venir": evenements_a_venir,
            "evenements_passes": evenements_passes,
        },
    )


@reserve_aux_membres_valides
def detail(request, slug):
    evenement = get_object_or_404(
        Evenement.objects.select_related("organisateur"),
        slug=slug,
        publie=True,
    )
    contexte = {"evenement": evenement}
    contexte.update(_contexte_inscription(evenement, request.user))
    return render(request, "evenements/detail.html", contexte)


@reserve_aux_membres_valides
def inscription(request, slug):
    evenement = get_object_or_404(
        Evenement.objects.select_related("organisateur"),
        slug=slug,
        publie=True,
    )
    if request.method != "POST":
        return redirect("evenements:detail", slug=evenement.slug)

    erreur_inscription = None
    maintenant = timezone.now()

    with transaction.atomic():
        evenement_verrouille = get_object_or_404(
            Evenement.objects.select_for_update(),
            pk=evenement.pk,
        )
        inscription_existante = Inscription.objects.filter(
            evenement=evenement_verrouille,
            membre=request.user,
        ).first()

        if inscription_existante is not None:
            inscription_existante.delete()
        elif evenement_verrouille.date_debut <= maintenant:
            erreur_inscription = "Cet événement a déjà commencé, les inscriptions sont closes."
        elif (
            evenement_verrouille.places is not None
            and Inscription.objects.filter(evenement=evenement_verrouille).count()
            >= evenement_verrouille.places
        ):
            erreur_inscription = "Cet événement est complet."
        else:
            try:
                Inscription.objects.create(
                    evenement=evenement_verrouille,
                    membre=request.user,
                )
            except IntegrityError:
                erreur_inscription = "Vous êtes déjà inscrit à cet événement."

    est_htmx = request.headers.get("HX-Request") == "true" or bool(
        request.META.get("HTTP_HX_REQUEST")
    )
    if est_htmx:
        contexte = {"evenement": evenement}
        contexte.update(_contexte_inscription(evenement, request.user, erreur_inscription))
        return render(request, "evenements/_bloc_inscription.html", contexte)

    return redirect("evenements:detail", slug=evenement.slug)


def _slug_unique(titre):
    base = slugify(titre)[:180] or "evenement"
    slug = base
    numero = 2
    while Evenement.objects.filter(slug=slug).exists():
        slug = f"{base}-{numero}"
        numero += 1
    return slug


@reserve_aux_membres_valides
def proposer(request):
    if request.method == "POST":
        form = EvenementPropositionForm(request.POST)
        if form.is_valid():
            evenement = form.save(commit=False)
            evenement.organisateur = request.user
            evenement.publie = False
            evenement.slug = _slug_unique(evenement.titre)
            evenement.save()
            messages.success(request, "Votre proposition a bien été enregistrée.")
            return redirect("evenements:mes_propositions")
    else:
        form = EvenementPropositionForm()
    return render(request, "evenements/proposer.html", {"form": form})


@reserve_aux_membres_valides
def mes_propositions(request):
    propositions = Evenement.objects.filter(organisateur=request.user).order_by("-cree_le")
    return render(request, "evenements/mes_propositions.html", {"propositions": propositions})
