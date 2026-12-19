"""
« Ajouter à mon agenda » sans fichier : Google Agenda et Outlook acceptent un lien qui ouvre
l'événement prérempli. Le fichier .ics (vue agenda_ics) reste pour les autres agendas.
"""

from datetime import UTC, timedelta
from urllib.parse import urlencode

from django.utils.html import strip_tags


def liens_agenda(evenement, adresse):
    """Les liens Google Agenda et Outlook d'un événement ; adresse est sa page sur le site."""
    debut = evenement.date_debut.astimezone(UTC)
    # Sans heure de fin, une heure : la même règle que le fichier .ics.
    fin = (evenement.date_fin or evenement.date_debut + timedelta(hours=1)).astimezone(UTC)
    resume = " ".join(strip_tags(evenement.description).split())[:500]
    details = f"{resume}\n\n{adresse}".strip()
    google = {
        "action": "TEMPLATE",
        "text": evenement.titre,
        "dates": f"{debut:%Y%m%dT%H%M%SZ}/{fin:%Y%m%dT%H%M%SZ}",
        "details": details,
        "location": evenement.lieu,
    }
    outlook = {
        "path": "/calendar/action/compose",
        "rru": "addevent",
        "subject": evenement.titre,
        "startdt": f"{debut:%Y-%m-%dT%H:%M:%SZ}",
        "enddt": f"{fin:%Y-%m-%dT%H:%M:%SZ}",
        "body": details,
        "location": evenement.lieu,
    }
    return {
        "google": f"https://calendar.google.com/calendar/render?{urlencode(google)}",
        "outlook": f"https://outlook.live.com/calendar/0/deeplink/compose?{urlencode(outlook)}",
    }
