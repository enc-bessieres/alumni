# Mentorat et messagerie

Domaine de Steeve, « mise en relation » (issues #48, #79, #104, #105, #139, #143). Cette page explique ce qui existe, comment s'en servir et comment le vérifier. Elle décrit l'état une fois fusionnées les PR de la semaine 6 (liste en fin de page).

## Ce qui est livré

### Mentorat

| Élément | Où | Rôle |
|---|---|---|
| **Profil de mentorat** | `mentorat/models.py` (`ProfilMentorat`), page `/mentorat/mes-preferences/` | Le membre se déclare mentor, mentoré ou les deux, choisit ses sujets et le nombre maximum de membres qu'il accompagne |
| **Sujets** | `mentorat/models.py` (`Sujet`), back-office | La liste des sujets, tenue par l'équipe. À COMPLÉTER : la liste réelle des sujets |
| **Liste des mentors** | `mentorat/views.py`, page `/mentorat/` | Les mentors présents dans l'annuaire, filtrables par sujet (HTMX). « Complet » quand un mentor a atteint son maximum |
| **Solliciter un mentor** | page `/mentorat/solliciter/<numéro>/` | Le membre écrit un message ; la demande est « en attente » |
| **Mes relations de mentorat** | page `/mentorat/mes-relations/` | Les demandes reçues (comme mentor) et envoyées (comme mentoré), avec leur état. Le mentor accepte ou refuse ; l'un ou l'autre termine une relation acceptée |
| **Retour d'expérience** | `mentorat/models.py` (`RetourExperience`) | Une fois la relation terminée, chacun peut dire, une fois, ce qu'elle lui a apporté. Seule l'école le lit |
| **Back-office** | `mentorat/admin.py` | Les sujets (modifiables), les profils et les relations avec leurs retours (en lecture) |
| **Charte du mentorat** | page libre `/page/charte-du-mentorat/` | Le texte est une page libre de Marie-Dominique ; il est cité dans le pied de page et sur la liste des mentors |

### Messagerie

| Élément | Où | Rôle |
|---|---|---|
| **Conversations privées** | `messagerie/models.py` (`Conversation`, `Message`, `Lecture`) | Entre deux membres validés. « Écrire » depuis la fiche d'un membre ou la liste des mentors |
| **Page des messages** | `messagerie/views.py`, page `/messages/` | Les conversations à gauche, la conversation ouverte à droite (une seule colonne sur téléphone) |
| **Fil de discussion** | `templates/messagerie/_fil.html` | Des bulles (reçues à gauche, envoyées à droite), séparées par jour |
| **Messages en direct** (#210) | `messagerie/views.py` (`nouveaux`, `pastille`), `_suite.html` | Dans une conversation ouverte, HTMX demande toutes les 5 secondes les messages arrivés après le dernier affiché et les ajoute à la fin du fil ; les recevoir, c'est les lire. La pastille des non lus de l'en-tête se met à jour toutes les 30 secondes. Sans JavaScript, la page marche comme avant |
| **Non lus** | `messagerie/templatetags/messagerie.py` | Le nombre de conversations non lues, dans la zone membre de l'en-tête |
| **Images et émojis** | `messagerie/views.py` (`image`), `static/js/messagerie.js` | Une image par message (5 Mo au plus, réduite à 1600 px, sans données EXIF), servie aux seuls participants ; un panneau d'émojis |
| **Limite anti-abus** | `messagerie/models.py` (`NB_MAX_NOUVELLES_CONVERSATIONS`) | Un nombre maximum de nouvelles conversations par jour |

## Qui voit quoi

| Visiteur | Liste des mentors | Mes relations | Messages | Retours d'expérience |
|---|---|---|---|---|
| Non connecté | Renvoyé vers la connexion | Renvoyé vers la connexion | Renvoyé vers la connexion | Non |
| Inscrit en attente | Page « en attente de validation » | Idem | Idem | Non |
| Membre validé | Oui | Les siennes | Ses conversations | Le sien, au moment de l'écrire |
| Administrateur (back-office) | Oui | Toutes, en lecture | Non : les messages sont privés | Oui, en lecture |

Les droits passent tous par `reserve_aux_membres_valides` (`membres/droits.py`, règle 3). On ne sollicite qu'un mentor présent dans l'annuaire (`membres_de_l_annuaire()`, règle 5), jamais soi-même. Une seule demande en cours entre deux membres : la base le garantit (contrainte `une_seule_relation_en_cours`).

## Vérifier en 10 minutes

```bash
docker compose up -d
docker compose exec web python manage.py test mentorat messagerie
docker compose exec web python manage.py charger_donnees_dev
```

Deux faux membres suffisent : `ines.dupont.1@exemple.test` et un autre membre validé de l'annuaire, avec le mot de passe commun des fausses données (`.env`).

| Vérification | Résultat attendu |
|---|---|
| Les tests | `OK` |
| Membre A : `/mentorat/mes-preferences/`, « Mentor », un sujet, 1 membre au plus | « Vos préférences de mentorat sont enregistrées. » |
| Membre B : `/mentorat/`, filtrer sur ce sujet | Le membre A, avec ses initiales et ses sujets |
| Membre B : « Solliciter », un message | Renvoyé vers « Mes relations », demande « En attente » |
| Membre A : « Mes relations », « Accepter » | Relation « Acceptée » ; sur `/mentorat/`, A est « Complet » pour un troisième membre |
| Membre B : « Terminer la relation », puis un retour d'expérience | « Merci pour votre retour. » ; le retour est dans le back-office, sur la page de la relation |
| Membre B : « Écrire » sur la fiche de A, un message avec un émoji et une image | Bulle envoyée à droite, l'image dans la bulle |
| Membre A : l'en-tête | Une pastille « 1 » sur la zone membre ; `/messages/` montre la conversation en gras |
| Un troisième membre ouvre l'adresse de l'image | 404 |

## Choix à connaître

- **HTMX plutôt que SSE pour le direct** : une requête toutes les 5 secondes, sur la conversation ouverte seulement, qui ne renvoie que les nouveaux messages (204 s'il n'y en a pas). C'est assez pour 1233 membres, et le serveur reste simple (pas de connexion ouverte en permanence). Le SSE se branchera sur la même vue (voir plus bas).
- **Les images de la messagerie** passent par les outils communs `images/outils.py` (décisions 0003 et 0007). En production, leur stockage reste à décider (#92).
- **Le retour d'expérience** n'est lu que par l'école : il sert à améliorer le mentorat, pas à noter un membre.

## Ce qui reste à faire après le stage

| Fonction | Où elle en est |
|---|---|
| Groupes et clubs (création validée, adhésion, posts du groupe) | Non commencé : la page affiche « Bientôt ». Datalumni n'avait qu'un club, en attente de validation (`docs/migration/ecarts-datalumni.md`) |
| Notifications dans le site | Livré : application `notifications` (liste, ouvrir, tout marquer comme lu, pastille dans le menu du compte) ; le mentorat prévient d'une demande, d'une réponse et d'une fin de relation. Reste : la pastille sur le résumé du compte (en-tête), et d'autres usages (nouveau message, inscription validée) en appelant `notifications.models.notifier()` |
| Le vrai temps réel par SSE, avec LISTEN/NOTIFY de PostgreSQL (`docs/03-evolutions.md`, § 4) | Non commencé : il se branchera sur la vue `nouveaux` |
| La liste des membres connectés et le salon public | Non commencé |
| L'envoi de fichiers, la messagerie flottante sur toutes les pages | Non commencé |
| E-mail pour un message reçu hors connexion | Non commencé |
| Reprise de `mentoring_role` (282 comptes) à l'import | À décider avec Luc (`docs/migration/ecarts-datalumni.md`) : le champ existe (`ProfilMentorat.role`) |

## PR de la semaine 6

#163 (focus clavier), menu du fil, composants partagés, mentorat 2/3 (limite et fin de relation), messagerie 1/3 (fil de discussion), allure sobre, paramètres en rubriques, logo et pied de page, styles des rubriques, accueil et fiche ; puis, une fois les précédentes fusionnées : messagerie 2/3 (liste des conversations), messagerie 3/3 (images et émojis), mentorat 3/3 (retour d'expérience).
