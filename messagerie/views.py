from datetime import timedelta

from django.db.models import Exists, OuterRef, Subquery
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.cache import patch_vary_headers
from django.views.decorators.http import require_GET, require_http_methods

from images.outils import nettoyer_image
from membres.droits import reserve_aux_membres_valides
from membres.views import membres_de_l_annuaire

from .forms import NouveauMessage
from .models import (
    NB_MAX_NOUVELLES_CONVERSATIONS,
    Conversation,
    Lecture,
    Message,
    messages_non_lus,
    nb_conversations_ouvertes,
)


def limite_atteinte(membre):
    depuis = timezone.now() - timedelta(hours=24)
    return nb_conversations_ouvertes(membre, depuis) >= NB_MAX_NOUVELLES_CONVERSATIONS


def envoyer(conversation, auteur, formulaire):
    """Enregistre le message : l'image est réduite et ses métadonnées supprimées (fiche 0007)."""
    image = formulaire.cleaned_data.get("image")
    Message.objects.create(
        conversation=conversation,
        auteur=auteur,
        texte=formulaire.cleaned_data["texte"].strip(),
        image=nettoyer_image(image) if image else "",
    )
    conversation.save(update_fields=["modifiee_le"])


def interlocuteurs(conversation, membre):
    return [p for p in conversation.participants.all() if p.pk != membre.pk]


def contexte_de_la_messagerie(membre, **contexte):
    """
    Ce que toutes les pages de la messagerie affichent : la liste des conversations du membre,
    la plus récente en premier, et les jours qui s'écrivent « Aujourd'hui » et « Hier ».
    """
    dernier = Message.objects.filter(conversation=OuterRef("pk")).order_by("-envoye_le", "-pk")
    conversations = membre.conversations.annotate(
        dernier_message=Subquery(dernier.values("texte")[:1]),
        dernier_envoi=Subquery(dernier.values("envoye_le")[:1]),
        non_lue=Exists(messages_non_lus(membre)),
    ).prefetch_related("participants")
    aujourdhui = timezone.localdate()
    return {
        "lignes": [(c, interlocuteurs(c, membre)) for c in conversations],
        "aujourdhui": aujourdhui,
        "hier": aujourdhui - timedelta(days=1),
        **contexte,
    }


@require_GET
@reserve_aux_membres_valides
def liste(request):
    """Les conversations du membre connecté ; sur ordinateur, la place d'une conversation."""
    return render(request, "messagerie/liste.html", contexte_de_la_messagerie(request.user))


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
def conversation(request, pk):
    # Cherchée parmi les conversations du membre : celle des autres donne une 404, sans
    # dire qu'elle existe.
    conversation = get_object_or_404(request.user.conversations, pk=pk)
    envoi = request.method == "POST"
    formulaire = NouveauMessage(request.POST if envoi else None, request.FILES if envoi else None)
    if formulaire.is_valid():
        envoyer(conversation, request.user, formulaire)
        # Après un envoi, on revient sur la page : un rechargement ne renvoie pas le message.
        return redirect(conversation)
    # Ouvrir la conversation, c'est la lire : elle n'est plus « non lue ».
    Lecture.objects.update_or_create(
        conversation=conversation, membre=request.user, defaults={"lue_le": timezone.now()}
    )
    contexte = contexte_de_la_messagerie(
        request.user,
        conversation=conversation,
        interlocuteurs=interlocuteurs(conversation, request.user),
        messages_de_la_conversation=conversation.messages.select_related("auteur"),
        formulaire=formulaire,
    )
    # La page interroge le serveur toutes les quelques secondes (HTMX) : on ne renvoie alors
    # que le fil des messages, pour afficher ceux qui sont arrivés entre-temps.
    if "HX-Request" in request.headers and "HX-History-Restore-Request" not in request.headers:
        reponse = render(request, "messagerie/_fil.html", contexte)
    else:
        reponse = render(request, "messagerie/conversation.html", contexte)
    patch_vary_headers(reponse, ["HX-Request"])
    return reponse


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
def ecrire(request, pk):
    """Écrire à un membre de l'annuaire : la fiche, l'annuaire ou le mentorat y mèneront."""
    # Seulement un membre que l'annuaire montre (règle 5), et jamais soi-même.
    destinataire = get_object_or_404(membres_de_l_annuaire().exclude(pk=request.user.pk), pk=pk)
    existante = Conversation.entre(request.user, destinataire)
    if existante and request.method != "POST":
        return redirect(existante)

    envoi = request.method == "POST"
    formulaire = NouveauMessage(request.POST if envoi else None, request.FILES if envoi else None)
    if formulaire.is_valid() and not existante and limite_atteinte(request.user):
        formulaire.add_error(
            None,
            f"Vous avez déjà ouvert {NB_MAX_NOUVELLES_CONVERSATIONS} nouvelles conversations "
            "en 24 heures : réessayez demain. Vous pouvez toujours répondre dans vos "
            "conversations.",
        )
    if formulaire.is_valid():
        # La conversation a pu être ouverte entre l'affichage et l'envoi (par l'autre membre,
        # ou dans un autre onglet) : le message y est ajouté, il n'est pas perdu.
        conversation = existante
        if conversation is None:
            conversation = Conversation.objects.create()
            conversation.participants.add(request.user, destinataire)
        envoyer(conversation, request.user, formulaire)
        return redirect(conversation)
    contexte = contexte_de_la_messagerie(
        request.user, destinataire=destinataire, formulaire=formulaire
    )
    return render(request, "messagerie/ecrire.html", contexte)


@require_GET
@reserve_aux_membres_valides
def image(request, pk):
    """L'image d'un message, seulement pour les participants de sa conversation (404 sinon)."""
    message = get_object_or_404(
        Message.objects.exclude(image=""), pk=pk, conversation__participants=request.user
    )
    return FileResponse(message.image.open("rb"))
