from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.cache import patch_vary_headers
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from membres.droits import reserve_aux_membres_valides
from membres.views import membres_de_l_annuaire
from messagerie.models import Conversation, Message
from notifications.models import notifier

from .courriels import prevenir
from .forms import (
    ROLES_QUI_ACCOMPAGNENT,
    FiltreDesMentors,
    PreferencesMentorat,
    RetourDExperience,
    Sollicitation,
)
from .models import ProfilMentorat, Relation, Sujet


def mentors_visibles():
    """Les mentors que l'annuaire a le droit de montrer (règle 5)."""
    return ProfilMentorat.objects.filter(
        role__in=ROLES_QUI_ACCOMPAGNENT, membre__in=membres_de_l_annuaire()
    )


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
    mentors = (
        mentors_visibles()
        .select_related("membre")
        .prefetch_related("sujets")
        # Les mentorés qu'il accompagne déjà : la liste affiche « Complet » à la place de
        # « Solliciter » quand il n'a plus de place.
        .annotate(
            nb_accompagnes=Count(
                "membre__relations_comme_mentor",
                filter=Q(membre__relations_comme_mentor__statut=Relation.Statut.ACCEPTEE),
            )
        )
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


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
def solliciter(request, pk):
    """Un membre validé demande à un mentor (le membre n° pk) de l'accompagner."""
    mentors = mentors_visibles().exclude(membre=request.user).select_related("membre")
    profil = get_object_or_404(mentors, membre__pk=pk)
    en_cours = Relation.objects.filter(
        mentor=profil.membre, mentore=request.user, statut__in=Relation.EN_COURS
    )
    if en_cours.exists():
        messages.info(request, "Vous avez déjà une demande en cours avec ce mentor.")
        return redirect("mentorat:mes_relations")
    if profil.est_complet():
        messages.info(
            request, f"{profil.membre.prenom} accompagne déjà le nombre maximum de membres."
        )
        return redirect("mentorat:liste")

    formulaire = Sollicitation(request.POST if request.method == "POST" else None)
    if formulaire.is_valid():
        try:
            # La contrainte en base arrête un double envoi : pas de seconde demande.
            with transaction.atomic():
                Relation.objects.create(
                    mentor=profil.membre,
                    mentore=request.user,
                    message=formulaire.cleaned_data["message"],
                )
                notifier(
                    profil.membre,
                    f"{request.user.prenom} {request.user.nom} vous demande de l'accompagner.",
                    reverse("mentorat:mes_relations"),
                )
        except IntegrityError:
            pass
        else:
            prevenir(
                request,
                profil.membre,
                f"{request.user.prenom} {request.user.nom} vous demande de l'accompagner",
                [
                    f"{request.user.prenom} {request.user.nom} vous sollicite comme mentor "
                    "sur la plateforme des anciens de l'ENC Bessières. Voici son message :",
                    formulaire.cleaned_data["message"],
                    "Pour accepter ou refuser sa demande :",
                ],
            )
        messages.success(request, f"Votre demande est envoyée à {profil.membre.prenom}.")
        return redirect("mentorat:mes_relations")

    contexte = {"profil": profil, "formulaire": formulaire}
    return render(request, "mentorat/solliciter.html", contexte)


@require_GET
@reserve_aux_membres_valides
def mes_relations(request):
    """Les demandes reçues (comme mentor) et envoyées (comme mentoré) du membre connecté."""
    contexte = {
        "recues": Relation.objects.filter(mentor=request.user).select_related("mentore"),
        "envoyees": Relation.objects.filter(mentore=request.user).select_related("mentor"),
        "formulaire_retour": RetourDExperience(),
    }
    return render(request, "mentorat/mes_relations.html", contexte)


@require_POST
@reserve_aux_membres_valides
def repondre(request, pk):
    """Le mentor accepte ou refuse une demande qui lui est adressée, et seulement celle-là."""
    relation = get_object_or_404(
        Relation, pk=pk, mentor=request.user, statut=Relation.Statut.EN_ATTENTE
    )
    reponse = request.POST.get("reponse")
    if reponse == "accepter":
        # Le nombre maximum de mentorés choisi dans les préférences est respecté. Un mentor
        # qui a quitté le mentorat peut encore refuser, mais plus accepter.
        profil = ProfilMentorat.objects.filter(membre=request.user).first()
        if profil is None or not profil.accompagne:
            messages.error(request, "Vous n'êtes plus mentor : vous pouvez seulement refuser.")
            return redirect("mentorat:mes_relations")
        if profil.est_complet():
            messages.error(
                request,
                "Vous accompagnez déjà le nombre maximum de membres choisi dans vos préférences : "
                "terminez une relation ou augmentez ce nombre pour accepter cette demande.",
            )
            return redirect("mentorat:mes_relations")
        relation.statut = Relation.Statut.ACCEPTEE
        messages.success(
            request,
            f"Vous accompagnez maintenant {relation.mentore.prenom}. "
            "Sa demande ouvre votre conversation : répondez-lui ici.",
        )
        texte = f"{request.user.prenom} {request.user.nom} a accepté de vous accompagner."
    elif reponse == "refuser":
        relation.statut = Relation.Statut.REFUSEE
        messages.success(request, "La demande est refusée.")
        texte = f"{request.user.prenom} {request.user.nom} a refusé votre demande de mentorat."
    else:
        return HttpResponseBadRequest("Réponse inconnue.")
    relation.repondue_le = timezone.now()
    relation.save(update_fields=["statut", "repondue_le"])
    if relation.statut == Relation.Statut.REFUSEE:
        notifier(relation.mentore, texte, reverse("mentorat:mes_relations"))
        prevenir(
            request,
            relation.mentore,
            f"{request.user.prenom} {request.user.nom} ne peut pas vous accompagner",
            [
                f"{request.user.prenom} {request.user.nom} ne peut pas donner suite à votre "
                "demande de mentorat pour le moment.",
                "D'autres mentors sont disponibles :",
            ],
            reverse("mentorat:liste"),
        )
        return redirect("mentorat:mes_relations")
    # Acceptée : la demande devient le premier message de leur conversation, pour que le
    # mentor n'ait plus qu'à répondre.
    conversation = ouvrir_la_conversation(relation)
    notifier(relation.mentore, texte, conversation.get_absolute_url())
    prevenir(
        request,
        relation.mentore,
        f"{request.user.prenom} {request.user.nom} accepte de vous accompagner",
        [
            f"Bonne nouvelle : {request.user.prenom} {request.user.nom} accepte d'être votre "
            "mentor.",
            "Votre conversation est ouverte :",
        ],
        conversation.get_absolute_url(),
    )
    return redirect(conversation)


def ouvrir_la_conversation(relation):
    """Leur conversation ; créée avec la demande s'ils ne se sont jamais écrit."""
    conversation = Conversation.entre(relation.mentor, relation.mentore)
    if conversation is None:
        conversation = Conversation.objects.create()
        conversation.participants.add(relation.mentor, relation.mentore)
        Message.objects.create(
            conversation=conversation, auteur=relation.mentore, texte=relation.message
        )
    return conversation


@require_POST
@reserve_aux_membres_valides
def terminer(request, pk):
    """Le mentor ou le mentoré met fin à une relation acceptée ; personne d'autre (404)."""
    relation = get_object_or_404(
        Relation.objects.filter(Q(mentor=request.user) | Q(mentore=request.user)),
        pk=pk,
        statut=Relation.Statut.ACCEPTEE,
    )
    relation.statut = Relation.Statut.TERMINEE
    relation.terminee_le = timezone.now()
    relation.save(update_fields=["statut", "terminee_le"])
    autre = relation.mentore if request.user == relation.mentor else relation.mentor
    notifier(
        autre,
        f"{request.user.prenom} {request.user.nom} a mis fin à votre relation de mentorat.",
        reverse("mentorat:mes_relations"),
    )
    messages.success(request, "La relation de mentorat est terminée.")
    return redirect("mentorat:mes_relations")


@require_POST
@reserve_aux_membres_valides
def retour(request, pk):
    """Après la fin d'une relation, le mentor ou le mentoré laisse son retour d'expérience."""
    relation = get_object_or_404(
        Relation.objects.filter(Q(mentor=request.user) | Q(mentore=request.user)),
        pk=pk,
        statut=Relation.Statut.TERMINEE,
    )
    formulaire = RetourDExperience(request.POST)
    if formulaire.is_valid():
        champ = "retour_du_mentor" if request.user == relation.mentor else "retour_du_mentore"
        setattr(relation, champ, formulaire.cleaned_data["retour"])
        relation.save(update_fields=[champ])
        messages.success(request, "Merci : votre retour d'expérience est enregistré.")
    else:
        messages.error(request, "Votre retour d'expérience est vide ou trop long.")
    return redirect("mentorat:mes_relations")
