from django.contrib import messages
from django.core.mail import send_mail
from django.db.models import Count, Exists, OuterRef, Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from membres.droits import reserve_aux_membres_valides
from messagerie.models import Conversation, Message
from notifications.models import notifier

from .forms import DemandeForm
from .models import Aide, Demande, Sorte

LISTE = "entraide:liste"


def demandes_visibles(membre):
    """Les demandes non retirées, leur nombre d'aides, et si ce membre a déjà proposé la sienne."""
    return (
        Demande.objects.filter(retire=False)
        .select_related("auteur", "sorte")
        .annotate(
            nb_aides=Count("aides"),
            deja_propose=Exists(Aide.objects.filter(demande=OuterRef("pk"), aidant=membre)),
        )
        # Les aidants de chaque demande, en une requête : son auteur les voit et les remercie.
        .prefetch_related(Prefetch("aides", queryset=Aide.objects.select_related("aidant")))
    )


def prevenir(request, destinataire, sujet, phrase, adresse):
    """La cloche, et un e-mail court : celui qui ne revient pas sur le site est prévenu aussi."""
    notifier(destinataire, phrase, adresse)
    lien = request.build_absolute_uri(adresse)
    send_mail(
        subject=f"Coup de main : {sujet}",
        message=f"Bonjour {destinataire.prenom},\n\n{phrase}\n\n{lien}\n\n"
        "L'équipe Alumni ENC Bessières",
        from_email=None,  # DEFAULT_FROM_EMAIL
        recipient_list=[destinataire.email],
        # Un e-mail qui ne part pas n'empêche rien : la cloche prévient aussi.
        fail_silently=True,
    )


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
def liste(request):
    """Les demandes en cours et le formulaire pour en poster une. ?sorte= et ?vue= filtrent."""
    formulaire = DemandeForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        demande = formulaire.save(commit=False)
        demande.auteur = request.user
        demande.save()
        messages.success(
            request,
            "Votre demande est publiée. Vous serez prévenu dès qu'un membre propose son aide.",
        )
        return redirect(LISTE)
    demandes = demandes_visibles(request.user)
    miennes = request.GET.get("vue") == "miennes"
    sorte = request.GET.get("sorte", "")
    if miennes:
        demandes = demandes.filter(auteur=request.user)
    else:
        demandes = demandes.filter(reglee=False)
    if sorte:
        demandes = demandes.filter(sorte=sorte)
    contexte = {
        "demandes": demandes,
        "formulaire": formulaire,
        "miennes": miennes,
        "sorte": sorte,
        # Les sortes viennent du back-office (entraide.Sorte), dans l'ordre qu'il leur donne.
        "sortes": [(s.code, f"{s.symbole} {s.court}") for s in Sorte.objects.all()],
    }
    return render(request, "entraide/liste.html", contexte)


@require_POST
@reserve_aux_membres_valides
def aider(request, pk):
    """« Je peux aider » : l'aide est notée, et la conversation s'ouvre avec le demandeur."""
    demande = get_object_or_404(
        demandes_visibles(request.user).filter(reglee=False).exclude(auteur=request.user), pk=pk
    )
    _, cree = Aide.objects.get_or_create(demande=demande, aidant=request.user)
    conversation = Conversation.entre(request.user, demande.auteur)
    if conversation is None:
        conversation = Conversation.objects.create()
        conversation.participants.add(request.user, demande.auteur)
    if cree:
        # Le premier message rappelle la demande : le demandeur sait pourquoi on lui écrit.
        Message.objects.create(
            conversation=conversation,
            auteur=request.user,
            texte=(
                f"Bonjour {demande.auteur.prenom}, je peux vous donner un coup de main "
                f"({demande.get_sorte_display().lower()}). Votre demande : « {demande.texte} »"
            ),
        )
        prevenir(
            request,
            demande.auteur,
            f"{request.user.prenom} peut vous aider",
            f"{request.user.prenom} {request.user.nom} propose de vous aider : "
            f"{demande.get_sorte_display().lower()}.",
            conversation.get_absolute_url(),
        )
        messages.success(request, "Merci ! La conversation est ouverte : écrivez-lui la suite.")
    return redirect(conversation)


@require_POST
@reserve_aux_membres_valides
def regler(request, pk):
    """L'auteur ferme sa demande : elle quitte la liste, les aides restent à remercier."""
    demande = get_object_or_404(Demande, pk=pk, auteur=request.user)
    demande.reglee = True
    demande.save(update_fields=["reglee"])
    messages.success(
        request, "Votre demande est réglée. Pensez à remercier ceux qui vous ont aidé !"
    )
    return redirect(f"{reverse(LISTE)}?vue=miennes")


@require_POST
@reserve_aux_membres_valides
def remercier(request, pk):
    """L'auteur d'une demande remercie un aidant : cela compte sur la fiche de l'aidant."""
    aide = get_object_or_404(
        Aide.objects.select_related("aidant", "demande"),
        pk=pk,
        demande__auteur=request.user,
        remerciee=False,
    )
    aide.remerciee = True
    aide.save(update_fields=["remerciee"])
    prevenir(
        request,
        aide.aidant,
        f"{request.user.prenom} vous remercie",
        f"{request.user.prenom} {request.user.nom} vous remercie pour votre coup de main.",
        reverse("membres:fiche", args=[aide.aidant.pk]),
    )
    messages.success(request, f"{aide.aidant.prenom} est remercié.")
    return redirect(f"{reverse(LISTE)}?vue=miennes")
