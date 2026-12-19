"""
Le résumé de la semaine : un e-mail court avec ce qui est nouveau sur le site (articles,
événements à venir, offres, posts) et ce qui attend le membre (messages non lus, demandes de
mentorat). Sans nouveauté, rien ne part.

    python manage.py envoyer_resume_hebdo               # envoie, 250 e-mails au plus
    python manage.py envoyer_resume_hebdo --essai       # compte sans envoyer
    python manage.py envoyer_resume_hebdo --adresse x@exemple.test   # à un seul membre

À lancer tous les jours : un membre ne reçoit pas deux résumés en moins de 7 jours, et
--maximum étale l'envoi sur plusieurs jours pour rester sous la limite du service d'e-mails.
"""

from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from blog.models import Article
from evenements.models import Evenement
from fil.models import Post
from membres.models import Membre
from mentorat.models import Relation
from messagerie.models import nb_conversations_non_lues
from offres.views import offres_publiees

NB_MAX_PAR_RUBRIQUE = 5


def nouveautes(depuis, maintenant):
    """Ce qui est nouveau pour tout le monde depuis cette date."""
    articles = Article.objects.filter(statut=Article.Statut.PUBLIE, publie_le__gte=depuis)
    evenements = Evenement.objects.filter(
        publie=True, date_debut__gte=maintenant, date_debut__lte=maintenant + timedelta(days=30)
    ).order_by("date_debut")
    offres = offres_publiees().filter(creee_le__gte=depuis).order_by("-creee_le")
    return {
        "articles": list(articles.order_by("-publie_le")[:NB_MAX_PAR_RUBRIQUE]),
        "evenements": list(evenements[:NB_MAX_PAR_RUBRIQUE]),
        "offres": list(offres[:NB_MAX_PAR_RUBRIQUE]),
        "nb_posts": Post.objects.filter(
            retire=False, groupe__isnull=True, cree_le__gte=depuis
        ).count(),
    }


def pour_ce_membre(membre):
    """Ce qui attend ce membre en particulier."""
    return {
        "nb_messages": nb_conversations_non_lues(membre),
        "nb_demandes": Relation.objects.filter(
            mentor=membre, statut=Relation.Statut.EN_ATTENTE
        ).count(),
    }


class Command(BaseCommand):
    help = "Envoie le résumé de la semaine aux membres qui ne l'ont pas reçu depuis 7 jours."

    def add_arguments(self, parser):
        parser.add_argument("--essai", action="store_true", help="Compte sans rien envoyer.")
        parser.add_argument("--adresse", help="N'envoie qu'à ce membre, même s'il l'a déjà reçu.")
        parser.add_argument("--maximum", type=int, default=250, help="E-mails au plus (250).")

    def handle(self, *args, essai, adresse, maximum, **options):
        maintenant = timezone.now()
        depuis = maintenant - timedelta(days=7)
        # Validés, actifs, qui ont déjà ouvert leur compte et n'ont pas arrêté le résumé.
        membres = Membre.objects.filter(
            statut_inscription=Membre.StatutInscription.VALIDEE,
            is_active=True,
            compte_active=True,
            resume_hebdo=True,
        )
        if adresse:
            membres = membres.filter(email__iexact=adresse)
        else:
            # Un peu moins de 7 jours : la commande ne tourne pas à la seconde près.
            limite = maintenant - timedelta(days=6, hours=20)
            membres = membres.filter(
                Q(resume_envoye_le__isnull=True) | Q(resume_envoye_le__lt=limite)
            )
        commun = nouveautes(depuis, maintenant)
        du_nouveau = bool(
            commun["articles"] or commun["evenements"] or commun["offres"] or commun["nb_posts"]
        )
        liens = {
            nom: settings.ADRESSE_DU_SITE + reverse(route)
            for nom, route in (
                ("fil", "fil:fil"),
                ("messages", "messagerie:liste"),
                ("mentorat", "mentorat:mes_relations"),
                ("parametres", "membres:parametres"),
            )
        }
        envoyes = 0
        for membre in membres.order_by("resume_envoye_le", "pk").iterator():
            if envoyes >= maximum:
                break
            personnel = pour_ce_membre(membre)
            if not du_nouveau and not any(personnel.values()):
                continue
            envoyes += 1
            if essai:
                continue
            contexte = {
                "membre": membre,
                "site": settings.ADRESSE_DU_SITE,
                "liens": liens,
                **commun,
                **personnel,
            }
            send_mail(
                subject="Cette semaine chez les anciens de l'ENC Bessières",
                message=render_to_string("notifications/emails/resume_hebdo.txt", contexte),
                from_email=None,  # DEFAULT_FROM_EMAIL
                recipient_list=[membre.email],
            )
            # Noté après l'envoi : un e-mail qui échoue sera retenté le lendemain.
            Membre.objects.filter(pk=membre.pk).update(resume_envoye_le=maintenant)
        verbe = "à envoyer" if essai else "envoyé(s)"
        self.stdout.write(f"{envoyes} résumé(s) {verbe}.")
