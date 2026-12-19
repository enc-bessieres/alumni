"""
Les e-mails du mentorat. La cloche ne prévient que les membres déjà sur le site : un mentor
qui ne s'y connecte pas ne verrait jamais une demande. L'e-mail va le chercher.
"""

from django.core.mail import send_mail
from django.urls import reverse


def prevenir(request, destinataire, sujet, lignes, adresse=None):
    """Un e-mail court : bonjour, les lignes, puis le lien vers la page où agir."""
    lien = request.build_absolute_uri(adresse or reverse("mentorat:mes_relations"))
    texte = "\n\n".join(
        [f"Bonjour {destinataire.prenom},", *lignes, lien, "L'équipe Alumni ENC Bessières"]
    )
    # Un e-mail qui ne part pas n'empêche pas la demande : la cloche prévient aussi.
    send_mail(
        subject=f"Mentorat : {sujet}",
        message=texte,
        from_email=None,  # DEFAULT_FROM_EMAIL
        recipient_list=[destinataire.email],
        fail_silently=True,
    )
