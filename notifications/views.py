from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from membres.droits import reserve_aux_membres_connectes

from .models import Notification, tout_marquer_lu

NB_AFFICHEES = 50


@require_GET
@reserve_aux_membres_connectes
def liste(request):
    """Les dernières notifications du membre connecté, les non lues en gras."""
    notifications = Notification.objects.filter(destinataire=request.user)[:NB_AFFICHEES]
    return render(request, "notifications/liste.html", {"notifications": notifications})


@require_POST
@reserve_aux_membres_connectes
def ouvrir(request, pk):
    """Marque la notification comme lue, puis mène à la page concernée.

    En POST : un simple lien suivi par un navigateur ou un robot ne change rien. Seul le
    destinataire peut l'ouvrir (404 pour les autres).
    """
    notification = get_object_or_404(Notification, pk=pk, destinataire=request.user)
    if not notification.lue:
        notification.lue_le = timezone.now()
        notification.save(update_fields=["lue_le"])
    lien_du_site = url_has_allowed_host_and_scheme(
        notification.lien, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    return redirect(notification.lien if lien_du_site else "notifications:liste")


@require_POST
@reserve_aux_membres_connectes
def tout_lire(request):
    tout_marquer_lu(request.user)
    return redirect("notifications:liste")
