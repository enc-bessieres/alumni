"""
Des messages tout prêts pour un premier contact. Beaucoup d'étudiants n'osent pas écrire à un
ancien : un modèle donne le ton et la longueur, le membre le complète avant d'envoyer.

Le modèle est rempli avec ce que le site sait déjà (prénom du destinataire, formation de celui
qui écrit, poste et entreprise du destinataire). Ce que le site ne sait pas reste entre
crochets : « [à compléter : …] ». Rien n'est envoyé sans que le membre clique sur « Envoyer ».
"""

BLANC = "[à compléter : {}]"


def presentation(membre):
    """« Léa Martin, BTS SIO (promo 2027) » : le nom, et la formation la plus récente."""
    nom = f"{membre.prenom} {membre.nom}".strip()
    formation = membre.formations.select_related("diplome").order_by("-promo").first()
    if formation is None:
        return nom
    promo = f" (promo {formation.promo})" if formation.promo else ""
    return f"{nom}, {formation.diplome}{promo}"


def modeles(auteur, destinataire):
    """Les modèles proposés, dans l'ordre : [{"code", "titre", "texte"}]."""
    poste = destinataire.experiences.filter(fin=None).first()
    # Sans poste connu, la phrase reste générale : pas de blanc à la place du métier de l'autre.
    metier = f"Votre métier ({poste.intitule})" if poste else "Votre métier"
    entreprise = poste.organisation if poste else "votre entreprise"
    bonjour = f"Bonjour {destinataire.prenom},\n\nJe suis {presentation(auteur)}. "
    merci = f"\n\nMerci d'avance,\n{auteur.prenom}"
    return [
        {
            "code": "stage",
            "titre": "Je cherche un stage",
            "texte": bonjour
            + f"Je cherche un stage de {BLANC.format('durée')} à partir de "
            + f"{BLANC.format('date')}, dans {BLANC.format('domaine')}. "
            + "Sauriez-vous à qui m'adresser dans votre entreprise, ou auriez-vous un conseil "
            + "pour ma recherche ?"
            + merci,
        },
        {
            "code": "alternance",
            "titre": "Je cherche une alternance",
            "texte": bonjour
            + f"Je cherche une alternance pour la rentrée {BLANC.format('année')}, en "
            + f"{BLANC.format('formation visée')}. Votre entreprise prend-elle des alternants, "
            + "et sauriez-vous à qui envoyer ma candidature ?"
            + merci,
        },
        {
            "code": "metier",
            "titre": "Découvrir son métier",
            "texte": bonjour
            + f"{metier} m'intéresse et j'aimerais mieux le connaître. "
            + "Auriez-vous un quart d'heure, par téléphone ou en visio, pour me raconter "
            + "votre quotidien et votre parcours depuis l'ENC ?"
            + merci,
        },
        {
            "code": "entreprise",
            "titre": "Poser une question sur son entreprise",
            "texte": bonjour
            + f"Je m'intéresse à {entreprise} et je prépare "
            + f"{BLANC.format('une candidature, un entretien…')}. "
            + "Accepteriez-vous de me dire comment se passe le recrutement et ce qui compte "
            + "pour y entrer ?"
            + merci,
        },
        {
            "code": "conseil",
            "titre": "Demander un conseil d'orientation",
            "texte": bonjour
            + f"J'hésite entre {BLANC.format('les choix qui se présentent')} pour la suite "
            + "de mes études. Vous êtes passé par là : qu'est-ce qui vous a aidé à choisir, "
            + "et que feriez-vous à ma place ?"
            + merci,
        },
        {
            "code": "nouvelles",
            "titre": "Reprendre contact",
            "texte": f"Bonjour {destinataire.prenom},\n\n"
            + f"C'est {auteur.prenom} {auteur.nom}. Je viens de vous retrouver sur le réseau "
            + "des anciens de l'ENC et cela m'a fait plaisir. Que devenez-vous ?\n\n"
            + f"À bientôt,\n{auteur.prenom}",
        },
    ]
