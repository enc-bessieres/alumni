"""
« Vos premiers pas » : la carte qui accueille un nouveau membre sur l'accueil et lui propose
quatre gestes, dans l'ordre où ils rendent le réseau utile. Chaque étape se coche toute seule
quand elle est faite ; la carte disparaît quand tout est fait, ou quand le membre la ferme.
"""

from django.urls import reverse

from fil.models import Commentaire, Post
from invitations.models import Invitation
from messagerie.models import Message


def premiers_pas(membre, completude, promo):
    """Les étapes, faites ou non. None quand il n'y a plus rien à montrer."""
    if membre.premiers_pas_masques:
        return None
    a_ecrit = (
        Post.objects.filter(auteur=membre).exists()
        or Commentaire.objects.filter(auteur=membre).exists()
    )
    etapes = [
        {
            "titre": "Complétez votre profil",
            "texte": f"Il est complet à {completude['pourcentage']} %. Une fiche complète est "
            "trouvée par vos camarades comme par les recruteurs.",
            "bouton": (completude["suivante"] or {}).get("libelle", "Mon profil"),
            "lien": (completude["suivante"] or {}).get("lien", reverse("membres:profil")),
            "fait": completude["complet"],
        },
        {
            "titre": "Dites bonjour",
            "texte": (
                f"Votre groupe « {promo.nom} » vous attend : présentez-vous à vos camarades."
                if promo
                else "Présentez-vous sur le fil d'actualités : ce que vous faites, où vous êtes."
            ),
            "bouton": "Ouvrir ma promo" if promo else "Ouvrir le fil",
            "lien": promo.get_absolute_url() if promo else reverse("fil:fil"),
            "fait": a_ecrit,
        },
        {
            "titre": "Retrouvez un camarade",
            "texte": "Cherchez un nom, une promo ou une entreprise dans l'annuaire, et écrivez "
            "un premier message.",
            "bouton": "Ouvrir l'annuaire",
            "lien": reverse("membres:annuaire"),
            "fait": Message.objects.filter(auteur=membre).exists(),
        },
        {
            "titre": "Invitez un camarade",
            "texte": "Le réseau vaut par ceux qui y sont : faites venir quelqu'un de votre promo.",
            "bouton": "Inviter",
            "lien": reverse("invitations:invitations"),
            "fait": Invitation.objects.filter(invitant=membre).exists(),
        },
    ]
    faites = sum(1 for etape in etapes if etape["fait"])
    if faites == len(etapes):
        return None
    # La première étape à faire est mise en avant : c'est elle qui porte le bouton plein.
    next(etape for etape in etapes if not etape["fait"])["suivante"] = True
    return {"etapes": etapes, "faites": faites, "total": len(etapes)}
