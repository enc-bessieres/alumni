"""
Import de l'annuaire Datalumni (`directory.csv`) : un compte par ligne (issue #84).

Le format est celui des exports réels (docs/migration/export-reel.md). Un membre est retrouvé
par son identifiant Datalumni (`user_id` → `legacy_id`) : relancer l'import ne crée pas de
doublon, il remet à jour ce que l'export contient.

Datalumni ne fournit pas les mots de passe : chaque compte est créé sans mot de passe
utilisable, et le membre définit le sien par un lien reçu par e-mail (#85).

Les colonnes `degree`, `campus` et `promotion_year` deviennent les formations du membre
(diplôme, site, promo), rattachées aux référentiels par leur nom. `mentoring_role` devient son
profil de mentorat. `current_position` et `current_company` deviennent son poste actuel, sans
année de début (l'export ne la donne pas).

Le résumé liste les cas à traiter à la main, par identifiant Datalumni seulement (jamais de
nom ni d'e-mail : ce sont des données réelles). Rien n'est fusionné automatiquement.
"""

import csv
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime

from allauth.account.models import EmailAddress
from django.contrib.auth.hashers import UNUSABLE_PASSWORD_PREFIX
from django.db import transaction

from datalumni.export_factice import COLONNES
from membres.models import CompteSupprime, Experience, Membre
from membres.views import membres_de_l_annuaire
from mentorat.models import ProfilMentorat
from referentiels.models import Diplome, Formation, Secteur, Site

# Sépare deux valeurs dans `category`, `campus` et `degree` seulement : certains secteurs
# contiennent eux-mêmes « / » (« Conseil / Audit »).
SEPARATEUR = " / "
CATEGORIES = {
    "Alumni": Membre.Categorie.ALUMNI,
    "Étudiant": Membre.Categorie.ETUDIANT,
    "Enseignant": Membre.Categorie.ENSEIGNANT,
    "Équipe administrative": Membre.Categorie.ADMINISTRATIF,
    "Candidat": Membre.Categorie.CANDIDAT,
    "Recruteur": Membre.Categorie.RECRUTEUR,
}
# Les 5 écritures de Datalumni ; « Non renseigné » devient vide.
CIVILITES = {
    "Mme.": Membre.Civilite.MADAME,
    "Madame": Membre.Civilite.MADAME,
    "M.": Membre.Civilite.MONSIEUR,
    "Monsieur": Membre.Civilite.MONSIEUR,
    "Non renseigné": "",
    "": "",
}
ROLES_DE_MENTORAT = {
    "mentor": ProfilMentorat.Role.MENTOR,
    "mentee": ProfilMentorat.Role.MENTORE,
    "mentor / mentee": ProfilMentorat.Role.LES_DEUX,
}
PROMO_MIN, PROMO_MAX = 1950, 2100  # les bornes du champ Formation.promo


class FormatInattendu(Exception):
    """Le fichier n'a pas les colonnes de directory.csv : on n'importe rien."""


class CompteIgnore(Exception):
    """Une ligne qu'on ne peut pas importer telle quelle : elle est signalée, pas créée."""


@dataclass
class Resume:
    crees: int = 0
    mis_a_jour: int = 0
    formations: int = 0
    # Comptes dont le titulaire est déjà venu sur le nouveau site : une relance n'y touche pas.
    deja_venus: int = 0
    # (identifiant Datalumni, raison) : comptes non importés.
    ignores: list = field(default_factory=list)
    # raison → identifiants Datalumni : comptes importés, mais à regarder.
    a_verifier: dict = field(default_factory=lambda: defaultdict(list))
    # Groupes d'identifiants de membres qui portent le même prénom et le même nom.
    homonymes: list = field(default_factory=list)


def lire_csv(chemin):
    """Les lignes de directory.csv (UTF-8 avec BOM), en dictionnaires. Vérifie les colonnes."""
    with open(chemin, encoding="utf-8-sig", newline="") as fichier:
        lecteur = csv.DictReader(fichier)
        manquantes = [c for c in COLONNES if c not in (lecteur.fieldnames or [])]
        if manquantes:
            raise FormatInattendu(f"colonnes manquantes : {', '.join(manquantes)}")
        return list(lecteur)


def moment(texte):
    """« 2026-06-24 » (date seule, comme import_date) ou une date ISO avec fuseau ; vide → None."""
    if not texte:
        return None
    valeur = datetime.fromisoformat(texte)
    return valeur if valeur.tzinfo else valeur.replace(tzinfo=UTC)


def champs_du_membre(ligne, secteurs):
    """
    Les champs du Membre tirés d'une ligne, et la liste des cas à regarder (raisons).
    `secteurs` : {nom en minuscules : objet du référentiel}.
    """
    if not ligne["email"]:
        raise CompteIgnore("pas d'adresse e-mail (elle est obligatoire)")
    a_regarder = []

    categories = ligne["category"].split(SEPARATEUR) if ligne["category"] else []
    if not categories:
        a_regarder.append("sans catégorie")
    elif len(categories) > 1:
        a_regarder.append("plusieurs catégories : la première est gardée")
    if categories and categories[0] not in CATEGORIES:
        raise CompteIgnore(f"catégorie inconnue : {categories[0]}")

    if not (ligne["first_name"] and ligne["last_name"]):
        a_regarder.append("sans prénom ou sans nom")
    if ligne["civility"] not in CIVILITES:
        a_regarder.append(f"civilité inconnue : {ligne['civility']}")

    # Coupée plutôt que refusée par PostgreSQL : une seule ligne trop longue annulerait tout.
    longueur = Membre._meta.get_field("localisation").max_length
    if len(ligne["location"]) > longueur:
        a_regarder.append(f"localisation coupée à {longueur} caractères")
    secteur = secteurs.get(ligne["business_sector"].casefold())
    if ligne["business_sector"] and secteur is None:
        a_regarder.append(f"secteur inconnu : {ligne['business_sector']}")

    champs = {
        "email": Membre.objects.normalize_email(ligne["email"]),
        "civilite": CIVILITES.get(ligne["civility"], ""),
        # Les noms sont gardés tels quels, en majuscules (à confirmer par M. Robert, #84) :
        # une conversion automatique se tromperait sur les particules et les noms composés.
        "prenom": ligne["first_name"],
        "nom": ligne["last_name"],
        "nom_de_naissance": ligne["birth_name"],
        "categorie": CATEGORIES[categories[0]] if categories else "",
        # Toujours True chez Datalumni ; une case vide suit la même règle.
        "visible_dans_annuaire": ligne["visibility_directory"] != "False",
        "localisation": ligne["location"][:longueur],
        "secteur": secteur,
        # Une case vide veut dire non : on n'affiche pas un choix que le membre n'a pas fait.
        "recherche_opportunite": ligne["job_search"] == "True",
        "visible_recruteurs": ligne["visibility_recruiters"] == "True",
        "last_login": moment(ligne["last_login"]),
        # Activé chez Datalumni (1233 comptes) : visible dans l'annuaire dès l'import. Jamais
        # activé (4905) : hors de l'annuaire jusqu'à sa première connexion ici (#85, accord sur
        # #84). Un membre déjà venu sur le nouveau site n'est jamais touché par une relance.
        "compte_active": ligne["account_status"] == "True",
    }
    return champs, a_regarder


def formations_du_compte(ligne, diplomes, sites):
    """
    Les formations d'une ligne, [(diplôme, site, promo)], et la liste des cas à regarder.
    `diplomes` et `sites` : {nom en minuscules : objet du référentiel}.

    Règles proposées à M. Robert sur #84 :
    - plusieurs diplômes pour une seule année : l'année va au dernier cité, les autres n'ont
      pas de promo ;
    - deux sites, ou aucun : site vide (on ne sait pas lequel va avec quel diplôme) ;
    - un nom inconnu des référentiels est signalé, jamais créé.
    """
    a_regarder = []
    noms_sites = ligne["campus"].split(SEPARATEUR) if ligne["campus"] else []
    site = None
    if len(noms_sites) > 1:
        a_regarder.append("deux sites : site laissé vide")
    elif noms_sites:
        site = sites.get(noms_sites[0].casefold())
        if site is None:
            a_regarder.append(f"site inconnu : {noms_sites[0]}")

    noms = ligne["degree"].split(SEPARATEUR) if ligne["degree"] else []
    promo = int(ligne["promotion_year"]) if ligne["promotion_year"] else None
    if promo is not None and not PROMO_MIN <= promo <= PROMO_MAX:
        a_regarder.append(f"promo hors de {PROMO_MIN}-{PROMO_MAX} : {promo}")
        promo = None
    if promo is not None and not noms:
        a_regarder.append("promo sans diplôme")
    if len(noms) > 1:
        a_regarder.append("plusieurs diplômes : l'année va au dernier cité")

    formations = []
    for rang, nom in enumerate(noms):
        diplome = diplomes.get(nom.casefold())
        if diplome is None:
            a_regarder.append(f"diplôme inconnu : {nom}")
            continue
        dernier = rang == len(noms) - 1
        formations.append((diplome, site, promo if dernier else None))
    return formations, a_regarder


def poste_actuel(ligne):
    """
    Le poste actuel tiré d'une ligne : (intitulé, entreprise) ou None, et les cas à regarder.
    Il faut les deux : le parcours n'accepte pas une ligne sans poste ou sans entreprise.
    """
    intitule, organisation = ligne["current_position"], ligne["current_company"]
    if not (intitule or organisation):
        return None, []
    if not (intitule and organisation):
        return None, ["poste actuel sans intitulé ou sans entreprise : non repris"]
    longueur = Experience._meta.get_field("intitule").max_length  # 150, comme organisation
    a_regarder = []
    if len(intitule) > longueur or len(organisation) > longueur:
        a_regarder.append(f"poste actuel coupé à {longueur} caractères")
    return (intitule[:longueur], organisation[:longueur]), a_regarder


def cle_du_nom(ligne):
    """Le prénom et le nom sans accents ni majuscules : « Inès MARTIN » → « ines martin »."""
    texte = unicodedata.normalize("NFKD", f"{ligne['first_name']} {ligne['last_name']}")
    sans_accents = "".join(c for c in texte if not unicodedata.combining(c))
    return " ".join(sans_accents.casefold().split())


def reperer_homonymes(lignes, resume):
    """Les membres qui portent le même prénom et le même nom : à regarder, jamais fusionnés."""
    par_nom = defaultdict(list)
    for ligne in lignes:
        if ligne["first_name"] and ligne["last_name"]:
            par_nom[cle_du_nom(ligne)].append(ligne["user_id"])
    resume.homonymes = [ids for ids in par_nom.values() if len(ids) > 1]


@transaction.atomic  # tout ou rien : une erreur à la 3000e ligne n'en laisse pas 2999 en base
def importer(lignes):
    """Crée ou met à jour un membre par ligne de directory.csv. Renvoie le Resume."""
    resume = Resume()
    # Chargés une fois pour toutes, plutôt qu'une requête par ligne : 6138 lignes.
    par_legacy_id = {str(m.legacy_id): m for m in Membre.objects.exclude(legacy_id=None)}
    proprietaire = {e.lower(): str(i) for e, i in Membre.objects.values_list("email", "legacy_id")}
    adresses = {a.user_id: a for a in EmailAddress.objects.filter(primary=True)}
    # Ceux qui ont supprimé leur compte ici : l'import ne les recrée pas (#176).
    supprimes = {str(i) for i in CompteSupprime.objects.values_list("legacy_id", flat=True)}
    diplomes = {d.nom.casefold(): d for d in Diplome.objects.all()}
    sites = {s.nom.casefold(): s for s in Site.objects.all()}
    secteurs = {s.nom.casefold(): s for s in Secteur.objects.all()}
    profils = {p.membre_id: p for p in ProfilMentorat.objects.all()}
    # Le poste repris par un import précédent : en cours (pas de fin) et sans année de début.
    postes = {
        e.membre_id: e
        for e in Experience.objects.filter(membre__legacy_id__isnull=False, debut=None, fin=None)
    }
    # Les formations déjà en base des comptes importés : {(membre, diplôme) : formation}.
    existantes = {
        (f.membre_id, f.diplome_id): f
        for f in Formation.objects.filter(membre__legacy_id__isnull=False)
    }
    # Écrites en une fois à la fin : quelques requêtes au lieu d'une ou deux par formation.
    a_creer, a_modifier, profils_a_creer = {}, [], []
    postes_a_creer, postes_a_modifier = [], []

    for ligne in lignes:
        identifiant = ligne["user_id"]
        if identifiant in supprimes:
            continue
        membre = par_legacy_id.get(identifiant)
        # Déjà venu sur le nouveau site : il a défini son mot de passe par le lien reçu (#85).
        # Ses choix d'ici (retrait de l'annuaire, nouvelle adresse…) priment sur l'export :
        # une relance ne touche plus du tout à ce compte (règle 5, remarque d'Alex sur #102).
        if membre is not None and membre.has_usable_password():
            resume.deja_venus += 1
            continue
        try:
            champs, a_regarder = champs_du_membre(ligne, secteurs)
        except CompteIgnore as raison:
            resume.ignores.append((identifiant, str(raison)))
            continue
        for raison in a_regarder:
            resume.a_verifier[raison].append(identifiant)
        # Une adresse déjà prise par un autre compte (inscrit sur le nouveau site, ou autre
        # ligne de l'export) : on ne touche pas à ce compte. À trancher à la main.
        if proprietaire.get(champs["email"], identifiant) != identifiant:
            resume.ignores.append((identifiant, "adresse e-mail déjà utilisée par un autre compte"))
            continue

        if membre is None:
            membre = Membre(
                legacy_id=identifiant,
                # Un compte activé chez Datalumni est considéré comme validé (export-reel.md).
                statut_inscription=Membre.StatutInscription.VALIDEE,
            )
            # Pas de mot de passe chez Datalumni : le membre le définira par le lien reçu (#85).
            membre.set_unusable_password()
            if creation := moment(ligne["import_date"]) or moment(ligne["account_activation_date"]):
                membre.cree_le = creation
            resume.crees += 1
        else:
            resume.mis_a_jour += 1
        for nom, valeur in champs.items():
            setattr(membre, nom, valeur)
        membre.save()
        proprietaire[membre.email] = identifiant

        # L'adresse vue par django-allauth. Non vérifiée : elle le sera quand le membre
        # définira son mot de passe par le lien reçu à cette adresse (#85).
        adresse = adresses.get(membre.pk)
        if adresse is None:
            EmailAddress.objects.create(user=membre, email=membre.email, primary=True)
        elif adresse.email != membre.email:
            adresse.email, adresse.verified = membre.email, False
            adresse.save()

        formations, a_regarder = formations_du_compte(ligne, diplomes, sites)
        for raison in a_regarder:
            resume.a_verifier[raison].append(identifiant)
        for diplome, site, promo in formations:
            cle = (membre.pk, diplome.pk)
            formation = existantes.get(cle)
            if formation is None:
                # Un diplôme ne compte qu'une fois par membre, même cité deux fois sur la ligne.
                a_creer[cle] = Formation(membre=membre, diplome=diplome, site=site, promo=promo)
            elif (formation.site, formation.promo) != (site, promo):
                # Relance : seulement les formations qui ont changé chez Datalumni.
                formation.site, formation.promo = site, promo
                a_modifier.append(formation)
        resume.formations += len(formations)

        # Les sujets et le nombre de mentorés ne sont pas dans l'export : le membre les choisira.
        role = ROLES_DE_MENTORAT.get(ligne["mentoring_role"])
        profil = profils.get(membre.pk)
        if role is None and ligne["mentoring_role"]:
            resume.a_verifier[f"rôle de mentorat inconnu : {ligne['mentoring_role']}"].append(
                identifiant
            )
        elif role and profil is None:
            profils_a_creer.append(ProfilMentorat(membre=membre, role=role))
        elif role and profil.role != role:
            profil.role = role
            profil.save()

        # Une colonne vidée chez Datalumni ne retire pas le poste, comme pour le mentorat.
        poste, a_regarder = poste_actuel(ligne)
        for raison in a_regarder:
            resume.a_verifier[raison].append(identifiant)
        existant = postes.get(membre.pk)
        if poste and existant is None:
            intitule, organisation = poste
            postes_a_creer.append(
                Experience(membre=membre, intitule=intitule, organisation=organisation)
            )
        elif poste and (existant.intitule, existant.organisation) != poste:
            existant.intitule, existant.organisation = poste
            postes_a_modifier.append(existant)

    Formation.objects.bulk_create(a_creer.values(), batch_size=1000)
    Formation.objects.bulk_update(a_modifier, ["site", "promo"], batch_size=1000)
    ProfilMentorat.objects.bulk_create(profils_a_creer)
    Experience.objects.bulk_create(postes_a_creer, batch_size=1000)
    Experience.objects.bulk_update(postes_a_modifier, ["intitule", "organisation"], batch_size=1000)
    reperer_homonymes(lignes, resume)
    return resume


@dataclass
class Bilan:
    """Les contrôles de fin d'import, sur les comptes importés seulement : rien que des nombres."""

    comptes: int
    actives: int
    dans_l_annuaire: int
    mots_de_passe: int
    adresses_verifiees: int
    formations: int
    sans_site: int
    sans_promo: int
    sans_categorie: int


def bilan():
    """
    Ce qu'on vérifiait à la main après chaque migration à blanc (#158). Juste après la bascule,
    on attend : autant de comptes dans l'annuaire que d'activés chez Datalumni (#85), et ni mot
    de passe ni adresse vérifiée (ils viennent avec le lien de première connexion).
    Après la bascule, « activés » compte aussi les membres activés par leur première connexion.
    """
    importes = Membre.objects.exclude(legacy_id=None)
    formations = Formation.objects.filter(membre__legacy_id__isnull=False)
    return Bilan(
        comptes=importes.count(),
        actives=importes.filter(compte_active=True).count(),
        dans_l_annuaire=membres_de_l_annuaire().exclude(legacy_id=None).count(),
        mots_de_passe=importes.exclude(password__startswith=UNUSABLE_PASSWORD_PREFIX).count(),
        adresses_verifiees=EmailAddress.objects.filter(
            user__legacy_id__isnull=False, verified=True
        ).count(),
        formations=formations.count(),
        sans_site=formations.filter(site=None).count(),
        sans_promo=formations.filter(promo=None).count(),
        sans_categorie=importes.filter(categorie="").count(),
    )
