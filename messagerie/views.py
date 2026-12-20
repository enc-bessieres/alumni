from datetime import timedelta

from django.db.models import Exists, OuterRef, Subquery
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from membres.droits import reserve_aux_membres_connectes, reserve_aux_membres_valides
from membres.views import membres_de_l_annuaire

from .forms import NouveauMessage
from .modeles import modeles
from .models import (
    NB_MAX_NOUVELLES_CONVERSATIONS,
    Conversation,
    Lecture,
    Message,
    messages_non_lus,
    nb_conversations_non_lues,
    nb_conversations_ouvertes,
)


def limite_atteinte(membre):
    depuis = timezone.now() - timedelta(hours=24)
    return nb_conversations_ouvertes(membre, depuis) >= NB_MAX_NOUVELLES_CONVERSATIONS


def interlocuteurs(conversation, membre):
    return [p for p in conversation.participants.all() if p.pk != membre.pk]


def jours():
    """Les jours que le fil écrit « Aujourd'hui » et « Hier »."""
    aujourdhui = timezone.localdate()
    return {"aujourdhui": aujourdhui, "hier": aujourdhui - timedelta(days=1)}


def bulles(messages, jour_precedent=None):
    """
    Les messages du fil, chacun avec nouveau_jour : vrai quand il ouvre un nouveau jour (un
    séparateur « Aujourd'hui », « Hier »… s'affiche avant). jour_precedent est le jour du
    dernier message déjà affiché, pour les messages ajoutés en direct à la fin du fil.
    """
    resultat = []
    for message in messages:
        jour = timezone.localdate(message.envoye_le)
        resultat.append({"message": message, "nouveau_jour": jour != jour_precedent})
        jour_precedent = jour
    return resultat


def lignes_de(membre):
    """Les conversations du membre, la plus récente en premier, pour le volet de gauche."""
    dernier = Message.objects.filter(conversation=OuterRef("pk")).order_by("-envoye_le", "-pk")
    conversations = membre.conversations.annotate(
        dernier_message=Subquery(dernier.values("texte")[:1]),
        dernier_auteur=Subquery(dernier.values("auteur")[:1]),
        non_lue=Exists(messages_non_lus(membre)),
    ).prefetch_related("participants")
    return [(c, interlocuteurs(c, membre)) for c in conversations]


def est_vu(conversation, membre):
    """Le dernier message est-il du membre, et lu par tous ses interlocuteurs ? (« Vu »)"""
    dernier = conversation.messages.order_by("-envoye_le", "-pk").first()
    if dernier is None or dernier.auteur_id != membre.pk:
        return False
    autres = conversation.participants.exclude(pk=membre.pk).count()
    lecteurs = (
        conversation.lectures.exclude(membre=membre).filter(lue_le__gte=dernier.envoye_le).count()
    )
    return autres > 0 and lecteurs == autres


@require_GET
@reserve_aux_membres_valides
def liste(request):
    """
    Les conversations du membre connecté. Avec ?volet=1, seulement la liste : le volet de
    gauche la redemande toutes les 15 secondes (?ouverte= garde la conversation ouverte en
    surbrillance).
    """
    contexte = {"lignes": lignes_de(request.user), **jours()}
    if request.GET.get("volet"):
        ouverte = request.GET.get("ouverte", "")
        contexte["ouverte"] = int(ouverte) if ouverte.isdigit() else None
        return render(request, "messagerie/_conversations.html", contexte)
    return render(request, "messagerie/liste.html", contexte)


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
def conversation(request, pk):
    # Cherchée parmi les conversations du membre : celle des autres donne une 404, sans
    # dire qu'elle existe.
    conversation = get_object_or_404(request.user.conversations, pk=pk)
    formulaire = NouveauMessage(request.POST if request.method == "POST" else None)
    en_direct = request.method == "POST" and "HX-Request" in request.headers
    if formulaire.is_valid():
        Message.objects.create(
            conversation=conversation, auteur=request.user, texte=formulaire.cleaned_data["texte"]
        )
        conversation.save(update_fields=["modifiee_le"])
        if en_direct:
            # Envoi sans recharger la page : la réponse est la suite du fil, message compris.
            return suite_du_fil(request, conversation, request.POST.get("apres", ""))
        # Après un envoi, on revient sur la page : un rechargement ne renvoie pas le message.
        return redirect(conversation)
    if en_direct:
        return HttpResponse(status=422)  # message vide ou trop long : rien ne change à l'écran
    # Ouvrir la conversation, c'est la lire : elle n'est plus « non lue ».
    Lecture.objects.update_or_create(
        conversation=conversation, membre=request.user, defaults={"lue_le": timezone.now()}
    )
    contexte = {
        "conversation": conversation,
        "interlocuteurs": interlocuteurs(conversation, request.user),
        "bulles": (les_bulles := bulles(conversation.messages.select_related("auteur"))),
        "dernier_pk": les_bulles[-1]["message"].pk if les_bulles else None,
        "vu": est_vu(conversation, request.user),
        "formulaire": formulaire,
        "lignes": lignes_de(request.user),
        "ouverte": conversation.pk,
        **jours(),
    }
    return render(request, "messagerie/conversation.html", contexte)


@require_GET
@reserve_aux_membres_valides
def nouveaux(request, pk):
    """
    Les messages arrivés depuis le dernier affiché (?apres=<identifiant>), que HTMX ajoute à la
    fin du fil toutes les 5 secondes (#210). Rien de nouveau : 204, HTMX ne change rien.
    Sans apres valide, tout le fil. La même réponse sert à l'envoi d'un message en direct.
    """
    conversation = get_object_or_404(request.user.conversations, pk=pk)
    return suite_du_fil(request, conversation, request.GET.get("apres", ""))


def suite_du_fil(request, conversation, apres):
    """
    Ce qui a changé dans le fil depuis le message n° apres : les nouveaux messages, et
    l'accusé « Vu ». La page dit ce qu'elle affiche déjà (?vu=1) : si rien n'a changé, 204.
    """
    messages = conversation.messages.select_related("auteur")
    precedent = None
    if apres.isdigit():
        precedent = conversation.messages.filter(pk=int(apres)).first()
        messages = messages.filter(pk__gt=int(apres))
    messages = list(messages)
    vu = est_vu(conversation, request.user)
    vu_affiche = (request.GET.get("vu") or request.POST.get("vu")) == "1"
    if not messages and vu == vu_affiche:
        return HttpResponse(status=204)
    if messages:
        # Recevoir un message dans la conversation ouverte, c'est le lire.
        Lecture.objects.update_or_create(
            conversation=conversation, membre=request.user, defaults={"lue_le": timezone.now()}
        )
    jour_precedent = timezone.localdate(precedent.envoye_le) if precedent else None
    dernier_pk = messages[-1].pk if messages else (int(apres) if apres.isdigit() else None)
    contexte = {
        "conversation": conversation,
        "bulles": bulles(messages, jour_precedent),
        "dernier_pk": dernier_pk,
        "vu": vu,
        **jours(),
    }
    return render(request, "messagerie/_nouveaux.html", contexte)


@require_GET
@reserve_aux_membres_connectes
def pastille(request):
    """Le nombre de conversations non lues, que l'en-tête redemande toutes les 30 secondes."""
    return render(
        request,
        "messagerie/_pastille.html",
        {"nb_non_lues": nb_conversations_non_lues(request.user)},
    )


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
def ecrire(request, pk):
    """Écrire à un membre de l'annuaire : la fiche, l'annuaire ou le mentorat y mèneront."""
    # Seulement un membre que l'annuaire montre (règle 5), et jamais soi-même.
    destinataire = get_object_or_404(membres_de_l_annuaire().exclude(pk=request.user.pk), pk=pk)
    existante = Conversation.entre(request.user, destinataire)
    if existante and request.method != "POST":
        return redirect(existante)

    # Un message tout prêt (?modele=stage) remplit la zone de saisie : le membre le complète.
    propositions = modeles(request.user, destinataire)
    choisi = next((m for m in propositions if m["code"] == request.GET.get("modele")), None)
    if request.method == "POST":
        formulaire = NouveauMessage(request.POST)
    else:
        formulaire = NouveauMessage(initial={"texte": choisi["texte"]} if choisi else None)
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
        Message.objects.create(
            conversation=conversation, auteur=request.user, texte=formulaire.cleaned_data["texte"]
        )
        conversation.save(update_fields=["modifiee_le"])
        return redirect(conversation)
    contexte = {
        "destinataire": destinataire,
        "formulaire": formulaire,
        "modeles": propositions,
        "choisi": choisi,
    }
    return render(request, "messagerie/ecrire.html", contexte)
