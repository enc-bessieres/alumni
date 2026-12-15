# Comptes, profils et annuaire

Domaine d'Alex (issues #9, #85, #89, #153 et suivantes). Cette page explique ce qui existe, comment s'en servir et comment le vérifier.

## Ce qui est livré

| Élément | Où | Rôle |
|---|---|---|
| **Le membre** | `membres/models.py` | Le compte : identité (civilité, prénom, nom, nom de naissance), adresse e-mail (sert d'identifiant), catégorie (Alumni, Étudiant, Enseignant, Équipe administrative, Candidat, Recruteur), statut de l'inscription, choix de visibilité, `legacy_id` pour l'import Datalumni |
| **Inscription** | `membres/inscription.py`, `templates/account/signup.html` | Le formulaire d'allauth complété par l'identité, la catégorie et la case des CGU. Piège à robots et limite de 5 inscriptions par minute et par adresse IP |
| **Validation** | `membres/validation.py`, page `/validation/` | Les inscriptions en attente : « Valider » ou « Refuser », et le membre est prévenu par e-mail (#89) |
| **Contrôle à la connexion** | `membres/adapter.py` | Une inscription refusée ne se connecte pas ; une inscription en attente se connecte, avec un message (décision 0005) |
| **Connexion par l'adresse** | `membres/connexion.py`, page `/connexion/` | Étape 1 : l'adresse seule. Un compte importé sans mot de passe reçoit un lien ; les autres passent à l'étape 2, le mot de passe (#85) |
| **Première connexion** | `membres/connexion.py`, `templates/membres/definir_mot_de_passe.html` | La page du lien : « Définir » (compte jamais activé chez Datalumni) ou « Modifier mon mot de passe » (compte déjà activé). Elle vérifie l'adresse et active le compte |
| **Annuaire** | `membres/views.py`, page `/annuaire/` | La liste des membres, 25 par page, avec recherche (nom, prénom) et filtres (catégorie, site, diplôme, promo) en HTMX |
| **Fiche** | `membres/views.py`, page `/annuaire/<numéro>/` | Le nom, la catégorie, les diplômes ; l'e-mail et LinkedIn seulement si le membre l'a choisi |
| **Paramètres** | `membres/views.py`, page `/parametres/` | Le membre choisit d'être visible dans l'annuaire, de montrer son e-mail, son lien LinkedIn |
| **« Je n'ai plus accès à cette adresse »** | `membres/adresse_perdue.py`, page `/adresse-perdue/` | Une demande sans connexion, enregistrée pour l'équipe (#153, première partie) |
| **Droits** | `membres/droits.py` | Les groupes Validateur et Administrateur, et les décorateurs `reserve_aux_membres_valides` et `reserve_aux_membres_connectes` |
| **Back-office** | `membres/admin.py` | Les comptes : l'équipe voit les choix du membre sans pouvoir les changer ; seul un administrateur touche aux mots de passe et aux groupes |

## Qui voit quoi

| Visiteur | Annuaire et fiches | Paramètres | Validation |
|---|---|---|---|
| Non connecté | Renvoyé vers `/connexion/` | Renvoyé vers `/connexion/` | Renvoyé vers `/connexion/` |
| Inscrit en attente | Page « Votre inscription est en attente de validation » | Oui | Non (403) |
| Membre validé | Oui | Oui | Non (403) |
| Validateur ou Administrateur | Oui | Oui | Oui |

Un membre apparaît dans l'annuaire s'il est **validé**, **actif**, **activé** (`compte_active`) et **visible** (son choix, vrai par défaut : décision 0004). Sinon sa fiche donne une 404, comme s'il n'existait pas. Seule exception : chacun voit sa propre fiche.

## Vérifier en 10 minutes

Avec les fausses données (`docs/donnees-de-developpement.md`) et un compte d'administration (pour la validation) :

```bash
docker compose up -d
docker compose exec web python manage.py test membres
docker compose exec web python manage.py charger_donnees_dev
docker compose exec web python manage.py createsuperuser
```

`createsuperuser` seulement si tu n'as pas encore de compte d'administration : adresse en `@exemple.test`, mot de passe au choix.

Pour trouver une adresse de compte importé jamais activé :
`docker compose exec web python manage.py shell -c "from membres.models import Membre; print([m.email for m in Membre.objects.filter(email__endswith='@exemple.test', compte_active=False)[:2]])"`

| Vérification | Résultat attendu |
|---|---|
| Les tests | `OK` |
| http://localhost:8000/annuaire/ sans être connecté | Renvoyé vers la connexion |
| `/connexion/` avec `ines.dupont.1@exemple.test`, puis le mot de passe commun | Connecté, renvoyé vers l'accueil |
| `/annuaire/`, filtre « Enseignant » | Seulement des enseignants ; l'adresse de la page garde le filtre |
| Une fiche de l'annuaire | Nom, catégorie, diplômes ; pas d'e-mail |
| `/parametres/` : décocher « visible dans l'annuaire », enregistrer | « Vos paramètres sont enregistrés. » ; le membre n'est plus dans l'annuaire des autres |
| Se déconnecter ; `/connexion/` avec l'adresse d'un compte importé jamais activé | Page « Un lien vous a été envoyé » ; l'e-mail arrive dans Mailpit (http://localhost:8026) |
| Ouvrir le lien, choisir un mot de passe | Page « Définir mon mot de passe », puis connecté ; le membre entre dans l'annuaire |
| Rouvrir le même lien | « Ce lien n'est plus valable » |
| `/compte/signup/` : s'inscrire avec une adresse en `@exemple.test` | Lien de vérification dans Mailpit ; une fois cliqué, connecté avec le message « en attente » |
| Le nouvel inscrit ouvre `/annuaire/` | Page « Votre inscription est en attente de validation » |
| Avec le superutilisateur : `/validation/`, « Valider » | L'inscrit reçoit un e-mail ; son annuaire s'ouvre |
| `/adresse-perdue/` sans être connecté | « Votre demande a été transmise à l'équipe », même pour une adresse inconnue ; la demande est dans le back-office |

## Choix à connaître

- **L'adresse e-mail est l'identifiant.** Il n'y a pas de nom d'utilisateur (`ACCOUNT_LOGIN_METHODS = {"email"}`).
- **La connexion commence par l'adresse seule.** Les 4905 comptes jamais activés chez Datalumni n'ont pas de mot de passe : il faut leur envoyer un lien, sans révéler à un inconnu qui est inscrit. Les envois sont limités par adresse IP et par adresse e-mail.
- **`compte_active` n'est pas `is_active`.** `is_active` est le compte bloqué ou non par l'équipe ; `compte_active` dit si le membre est déjà entré une fois (chez Datalumni ou ici). Un compte importé jamais activé reste hors de l'annuaire.
- **Le contrôle des inscriptions est dans `AdaptateurCompte.login()`**, pas dans `pre_login` : la connexion par le lien de vérification ne repasse pas par `pre_login`.
- **Les droits ne sont définis que dans `membres/droits.py`** (règle 3). Une vue demande une permission ; elle ne décide jamais elle-même qui a le droit.
- **Le changement d'adresse se fait au back-office**, par un administrateur, jamais par le membre seul : la demande « Je n'ai plus accès à cette adresse » ne change rien d'elle-même.

## Ce qui reste

- **En relecture :** les protections de la première connexion (#154), le parcours du profil (#183), la situation du membre reprise de Datalumni (#184), puis le changement d'adresse au back-office (#153, seconde partie) et l'acceptation des CGU à la première connexion (#188, en brouillon jusqu'à la fusion des trois premières).
- **À décider :** la suppression du compte par le membre (#176) ; ce que `visible_recruteurs` change pour les recruteurs ; le changement d'adresse par le membre lui-même (`ACCOUNT_CHANGE_EMAIL`).
