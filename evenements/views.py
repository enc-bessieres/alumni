from datetime import timedelta
from datetime import timezone as dt_timezone
from zoneinfo import ZoneInfo

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify

from membres.droits import reserve_aux_membres_valides

from .agenda import liens_agenda
from .forms import EvenementPropositionForm
from .models import Evenement, Inscription


def _contexte_inscription(evenement, membre, erreur_inscription=None):
    maintenant = timezone.now()
    inscriptions_qs = Inscription.objects.filter(evenement=evenement).select_related("membre")
    nb_inscrits = inscriptions_qs.count()
    peut_voir_tous = membre.has_perm("evenements.voir_les_inscrits") or (
        evenement.organisateur_id is not None and evenement.organisateur_id == membre.pk
    )
    if peut_voir_tous:
        inscrits_visibles = list(inscriptions_qs)
    else:
        inscrits_visibles = list(inscriptions_qs.filter(visible_dans_liste=True))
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
        "inscrits_visibles": inscrits_visibles,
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
    adresse = request.build_absolute_uri(request.path)
    contexte = {"evenement": evenement, "agenda": liens_agenda(evenement, adresse)}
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


def _echapper_ics(texte):
    if not texte:
        return ""
    valeur = str(texte).replace("\\", "\\\\")
    valeur = valeur.replace(",", "\\,").replace(";", "\\;")
    valeur = valeur.replace("\r\n", "\\n").replace("\n", "\\n")
    return valeur


def _formater_utc(dt):
    fuseau_paris = ZoneInfo("Europe/Paris")
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, fuseau_paris)
    dt_utc = dt.astimezone(dt_timezone.utc)
    return dt_utc.strftime("%Y%m%dT%H%M%SZ")


def _generer_ics(evenement, url_absolue):
    fin = evenement.date_fin or (evenement.date_debut + timedelta(hours=1))
    lignes = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Alumni ENC Bessieres//Evenements//FR",
        "BEGIN:VEVENT",
        f"UID:evenement-{evenement.pk}-{evenement.slug}@alumni-enc-bessieres",
        f"DTSTAMP:{_formater_utc(timezone.now())}",
        f"DTSTART:{_formater_utc(evenement.date_debut)}",
        f"DTEND:{_formater_utc(fin)}",
        f"SUMMARY:{_echapper_ics(evenement.titre)}",
    ]
    if evenement.lieu:
        lignes.append(f"LOCATION:{_echapper_ics(evenement.lieu)}")
    lignes.extend(
        [
            f"URL:{_echapper_ics(url_absolue)}",
            "END:VEVENT",
            "END:VCALENDAR",
        ]
    )
    return "\r\n".join(lignes) + "\r\n"


@reserve_aux_membres_valides
def agenda_ics(request, slug):
    evenement = get_object_or_404(Evenement, slug=slug, publie=True)
    url_absolue = request.build_absolute_uri(
        evenement.get_absolute_url()
        if hasattr(evenement, "get_absolute_url")
        else f"/evenements/{evenement.slug}/"
    )
    contenu = _generer_ics(evenement, url_absolue)
    reponse = HttpResponse(contenu, content_type="text/calendar; charset=utf-8")
    reponse["Content-Disposition"] = f'attachment; filename="{evenement.slug}.ics"'
    return reponse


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
