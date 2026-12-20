"""
Les indicateurs du tableau de bord. Uniquement des nombres : aucun nom de membre ne sort d'ici.

Trois populations, à ne pas confondre :
- les comptes : tout ce qui est en base et actif, y compris les comptes importés de Datalumni
  que leur titulaire n'a jamais ouverts ;
- les membres : comptes validés ET activés (le titulaire s'est connecté au moins une fois) ;
- l'annuaire : les membres qui ne s'en sont pas retirés (règle 5). Les entreprises et les
  villes ne comptent qu'eux.
"""

from collections import Counter
from datetime import timedelta

from django.db.models import Count, Exists, OuterRef, Q
from django.db.models.functions import TruncMonth
from django.utils import timezone

from blog.models import Article
from carte.geocodage import villes_des_membres
from entraide.models import Aide, Demande
from entreprises.views import cle, experiences_visibles
from evenements.models import Evenement, Inscription
from fil.models import Commentaire, Jaime, Post
from groupes.models import Adhesion, Groupe
from invitations.models import Invitation
from membres.models import DemandeAdresse, Experience, Membre
from mentorat.models import Relation
from mentorat.views import mentors_visibles
from messagerie.models import Message
from offres.models import Candidature, Offre
from referentiels.models import Formation

PERIODES = {30: "30 jours", 90: "3 mois", 365: "12 mois"}
MOIS = [
    "janv.",
    "févr.",
    "mars",
    "avr.",
    "mai",
    "juin",
    "juil.",
    "août",
    "sept.",
    "oct.",
    "nov.",
    "déc.",
]


def comptes():
    return Membre.objects.filter(is_active=True).exclude(
        statut_inscription=Membre.StatutInscription.REFUSEE
    )


def membres():
    return Membre.objects.filter(
        is_active=True, compte_active=True, statut_inscription=Membre.StatutInscription.VALIDEE
    )


def taux(partie, total):
    return round(100 * partie / total) if total else 0


def evolution(maintenant, avant):
    """« +12 » ou « −3 » par rapport à la période précédente ; rien si les deux sont nuls."""
    ecart = maintenant - avant
    if not maintenant and not avant:
        return ""
    return f"+{ecart}" if ecart > 0 else str(ecart).replace("-", "−")


def lignes(paires, total=None):
    """Des barres : [{"nom", "n", "part"}], la plus longue à 100 %."""
    paires = [(nom, n) for nom, n in paires if n]
    plus_grand = max((n for _, n in paires), default=0)
    return [
        {
            "nom": nom,
            "n": n,
            "largeur": taux(n, plus_grand),
            "part": taux(n, total) if total else None,
        }
        for nom, n in paires
    ]


def vue_d_ensemble(debut, avant):
    tous, actifs = comptes(), membres()
    nb_comptes, nb_membres = tous.count(), actifs.count()
    connectes = actifs.filter(last_login__gte=debut).count()
    arrives = actifs.filter(cgu_acceptees_le__gte=debut).count()
    arrives_avant = actifs.filter(cgu_acceptees_le__gte=avant, cgu_acceptees_le__lt=debut).count()
    return {
        "comptes": nb_comptes,
        "membres": nb_membres,
        "taux_activation": taux(nb_membres, nb_comptes),
        "dormants": tous.filter(compte_active=False).count(),
        "connectes": connectes,
        "taux_connectes": taux(connectes, nb_membres),
        "arrives": arrives,
        "arrives_evolution": evolution(arrives, arrives_avant),
        "annuaire": actifs.filter(visible_dans_annuaire=True).count(),
    }


def arrivees_par_mois(maintenant):
    """Les 12 derniers mois : combien de membres ont ouvert leur compte (CGU acceptées)."""
    # Le premier jour du mois, onze mois avant le mois en cours : douze mois, celui-ci compris.
    mois_en_cours = timezone.localtime(maintenant).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    annee, numero = mois_en_cours.year, mois_en_cours.month - 11
    if numero < 1:
        annee, numero = annee - 1, numero + 12
    premier = mois_en_cours.replace(year=annee, month=numero)
    comptes_par_mois = dict(
        membres()
        .filter(cgu_acceptees_le__gte=premier)
        .annotate(mois=TruncMonth("cgu_acceptees_le"))
        .values_list("mois")
        .annotate(n=Count("pk"))
    )
    par_cle = {(m.year, m.month): n for m, n in comptes_par_mois.items()}
    mois, annee, numero = [], premier.year, premier.month
    for _ in range(12):
        mois.append(
            {"nom": f"{MOIS[numero - 1]} {annee % 100:02d}", "n": par_cle.get((annee, numero), 0)}
        )
        annee, numero = (annee + 1, 1) if numero == 12 else (annee, numero + 1)
    plus_grand = max(m["n"] for m in mois) or 1
    for m in mois:
        m["hauteur"] = taux(m["n"], plus_grand)
    return mois


def activation(champ, noms=None):
    """Pour chaque valeur du champ : comptes, membres activés, taux. Le plus gros d'abord."""
    totaux = dict(comptes().values_list(champ).annotate(n=Count("pk", distinct=True)))
    actives = dict(membres().values_list(champ).annotate(n=Count("pk", distinct=True)))
    resultat = [
        {
            "nom": (noms or {}).get(valeur, valeur),
            "comptes": n,
            "membres": actives.get(valeur, 0),
            "taux": taux(actives.get(valeur, 0), n),
        }
        for valeur, n in totaux.items()
        if valeur not in (None, "")
    ]
    return sorted(resultat, key=lambda ligne: -ligne["comptes"])


def activation_par_decennie():
    """Les promos regroupées par dix ans : « 2010-2019 »."""
    par_promo = activation("formations__promo")
    decennies = {}
    for ligne in par_promo:
        debut = ligne["nom"] // 10 * 10
        cumul = decennies.setdefault(
            debut, {"nom": f"{debut}-{debut + 9}", "comptes": 0, "membres": 0}
        )
        cumul["comptes"] += ligne["comptes"]
        cumul["membres"] += ligne["membres"]
    for cumul in decennies.values():
        cumul["taux"] = taux(cumul["membres"], cumul["comptes"])
    return [decennies[debut] for debut in sorted(decennies, reverse=True)]


def profils():
    """Ce que les membres ont rempli : plus un profil est complet, plus l'annuaire sert."""
    actifs = membres()
    total = actifs.count()
    poste = Experience.objects.filter(membre=OuterRef("pk"), fin=None)
    formation = Formation.objects.filter(membre=OuterRef("pk")).exclude(promo=None)
    compte = actifs.aggregate(
        photo=Count("pk", filter=~Q(photo="")),
        ville=Count("pk", filter=~Q(localisation="")),
        linkedin=Count("pk", filter=~Q(linkedin="")),
        poste=Count("pk", filter=Exists(poste)),
        formation=Count("pk", filter=Exists(formation)),
        recherche=Count("pk", filter=Q(recherche_opportunite=True)),
        retires=Count("pk", filter=Q(visible_dans_annuaire=False)),
    )
    libelles = [
        ("formation", "Diplôme et promo renseignés"),
        ("poste", "Poste actuel renseigné"),
        ("ville", "Ville renseignée"),
        ("photo", "Photo de profil"),
        ("linkedin", "Lien LinkedIn"),
        ("recherche", "En recherche d'opportunité"),
        ("retires", "Retirés de l'annuaire"),
    ]
    return [
        {
            "nom": nom,
            "n": compte[code],
            "part": taux(compte[code], total),
            "largeur": taux(compte[code], total),
        }
        for code, nom in libelles
    ]


def carrieres():
    """Où travaillent les membres de l'annuaire : entreprises, secteurs, villes (dix premiers)."""
    entreprises, noms = Counter(), {}
    for experience in experiences_visibles().filter(fin=None):
        code = cle(experience.organisation)
        if code:
            entreprises[code] += 1
            noms.setdefault(code, experience.organisation.strip())
    secteurs = (
        membres()
        .filter(visible_dans_annuaire=True, secteur__isnull=False)
        .values_list("secteur__nom")
        .annotate(n=Count("pk"))
        .order_by("-n")[:10]
    )
    villes = sorted(villes_des_membres().values(), key=lambda ville: -ville[1])[:10]
    return {
        "entreprises": lignes([(noms[code], n) for code, n in entreprises.most_common(10)]),
        "nb_entreprises": len(entreprises),
        "secteurs": lignes(list(secteurs)),
        "villes": lignes(villes),
    }


def activite(debut, avant):
    """Ce qui s'est passé sur la période, comparé à la période précédente de même durée."""

    def mesure(nom, requete, champ):
        maintenant = requete.filter(**{f"{champ}__gte": debut}).count()
        precedent = requete.filter(**{f"{champ}__gte": avant, f"{champ}__lt": debut}).count()
        return {"nom": nom, "n": maintenant, "evolution": evolution(maintenant, precedent)}

    publiees = Offre.objects.filter(statut__in=[Offre.Statut.PUBLIEE, Offre.Statut.POURVUE])
    return [
        {
            "titre": "Échanges",
            "mesures": [
                mesure("Posts sur le fil", Post.objects.filter(retire=False), "cree_le"),
                mesure("Commentaires", Commentaire.objects.filter(retire=False), "cree_le"),
                mesure("J'aime", Jaime.objects.all(), "cree_le"),
                mesure("Messages privés", Message.objects.all(), "envoye_le"),
                mesure("Adhésions à un groupe", Adhesion.objects.all(), "cree_le"),
            ],
        },
        {
            "titre": "Emploi et entraide",
            "mesures": [
                mesure("Offres publiées", publiees, "creee_le"),
                mesure("Candidatures", Candidature.objects.all(), "envoyee_le"),
                mesure("Demandes de mentorat", Relation.objects.all(), "demandee_le"),
                mesure("Coups de main demandés", Demande.objects.filter(retire=False), "cree_le"),
                mesure("Aides proposées", Aide.objects.all(), "cree_le"),
            ],
        },
        {
            "titre": "Vie du réseau",
            "mesures": [
                mesure(
                    "Articles publiés",
                    Article.objects.filter(statut=Article.Statut.PUBLIE),
                    "publie_le",
                ),
                mesure("Inscriptions à un événement", Inscription.objects.all(), "inscrit_le"),
                mesure("Invitations envoyées", Invitation.objects.all(), "envoyee_le"),
            ],
        },
    ]


def evenements_a_venir(maintenant):
    evenements = (
        Evenement.objects.filter(publie=True, date_debut__gte=maintenant)
        .annotate(inscrits=Count("inscriptions"))
        .order_by("date_debut")[:6]
    )
    for evenement in evenements:
        evenement.remplissage = (
            taux(evenement.inscrits, evenement.places) if evenement.places else None
        )
    return evenements


def a_traiter(maintenant):
    """Ce qui attend une décision de l'équipe, avec l'adresse du back-office où la prendre."""
    attente = Membre.StatutInscription.EN_ATTENTE
    return [
        (
            "Inscriptions à valider",
            Membre.objects.filter(statut_inscription=attente, is_active=True).count(),
            "/validation/",
        ),
        (
            "Offres à valider",
            Offre.objects.filter(statut=Offre.Statut.EN_ATTENTE).count(),
            "/admin/offres/offre/?statut__exact=en_attente",
        ),
        (
            "Événements proposés",
            Evenement.objects.filter(publie=False, date_debut__gte=maintenant).count(),
            "/admin/evenements/evenement/?publie__exact=0",
        ),
        (
            "Articles à valider",
            Article.objects.filter(statut=Article.Statut.EN_ATTENTE).count(),
            "/admin/blog/article/?statut__exact=en_attente",
        ),
        (
            "Groupes demandés",
            Groupe.objects.filter(statut=Groupe.Statut.EN_ATTENTE).count(),
            "/admin/groupes/groupe/?statut__exact=attente",
        ),
        (
            "Adresses perdues",
            DemandeAdresse.objects.filter(statut=DemandeAdresse.Statut.A_TRAITER).count(),
            "/admin/membres/demandeadresse/?statut__exact=a_traiter",
        ),
    ]


def tableau(jours):
    maintenant = timezone.now()
    debut, avant = maintenant - timedelta(days=jours), maintenant - timedelta(days=2 * jours)
    categories = dict(Membre.Categorie.choices)
    relations = Relation.objects.filter(statut=Relation.Statut.ACCEPTEE).count()
    return {
        "ensemble": vue_d_ensemble(debut, avant),
        "mois": arrivees_par_mois(maintenant),
        "par_categorie": activation("categorie", categories),
        "par_diplome": activation("formations__diplome__nom"),
        "par_decennie": activation_par_decennie(),
        "profils": profils(),
        "carrieres": carrieres(),
        "activite": activite(debut, avant),
        "mentorat": {"mentors": mentors_visibles().count(), "relations": relations},
        "invitations": {
            "envoyees": Invitation.objects.count(),
            "arrivees": membres().filter(email__in=Invitation.objects.values("email")).count(),
        },
        "evenements": evenements_a_venir(maintenant),
        "a_traiter": a_traiter(maintenant),
    }
