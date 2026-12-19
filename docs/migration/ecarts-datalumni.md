# Écarts avec Datalumni : migration et administration

*Relevé du lundi 7 décembre 2026 (issue #161), à partir de `docs/01-audit-existant.md`, `docs/02-repartition.md` et `docs/migration/export-reel.md`.*

Ce que Datalumni fait aujourd'hui et que le nouveau site ne fait pas encore, pour le domaine **migration, administration et e-mails** (Luc). Pour chaque écart : une proposition, **avant la bascule**, **après**, ou **abandonné**.

Les écarts qui relèvent du domaine d'un autre étudiant sont signalés, pas tranchés : la décision lui revient.

## 1. Les données de l'export qui ne sont reprises nulle part

L'import reprend aujourd'hui l'identité, l'adresse, la catégorie, les diplômes, les sites, les promos, la visibilité dans l'annuaire, la situation du membre, son rôle de mentorat et son poste actuel. **Les autres colonnes du tableau ne sont pas encore reprises** : sans décision, elles sont perdues à la bascule.

| Colonne | Comptes | Où elle irait | Domaine | Proposition |
|---|---|---|---|---|
| `location` | 663 | Profil : localisation | Alex | **Fait** (#184, puis l'import) |
| `phone` | 996 | Rien de prévu dans le profil | Alex | **Abandonnée**, sauf besoin précis : on ne reprend pas une donnée personnelle qui ne sert à rien (RGPD, minimisation) |
| `current_position`, `current_company` | 357 | Profil : expériences | Alex | **Fait** : le poste actuel du parcours, sans année de début (accord d'Alex) |
| `business_sector` | 340 | Profil : secteur, avec le référentiel des secteurs (#39) | Alex | **Fait** (#184, puis l'import) |
| `visibility_recruiters` | 642 | Visible des recruteurs | Alex | **Fait** : le choix est gardé. Ce qu'il change pour les recruteurs reste à décider |
| `job_search` | 283 | Profil : en recherche d'opportunité | Alex | **Fait** (#184, puis l'import) |
| `notifications_event`, `notifications_registration` | 5788, 5779 | Paramètres : notifications | Alex, Steeve | À décider avec eux |
| `mentoring_role` | 282 | Mentorat : mentor, mentoré ou les deux | Steeve | **Fait** : un profil de mentorat, sans sujet |
| `notifications_newsletter` | 300 | Le consentement à la newsletter | Luc | **Avant la bascule** : garder le consentement (voir § 4) |

**Pourquoi avant la bascule :** l'import ne touche plus un compte dès que son titulaire a défini son mot de passe (#102). Une colonne ajoutée après la bascule n'atteindrait donc pas les membres déjà venus.

**Proposition de méthode :** quand un champ existe dans le site (PR de son domaine), j'ajoute sa colonne à l'import dans une petite PR, avec un test. L'import reste à un seul endroit.

## 2. Les contenus et les fichiers

| Élément | Datalumni | Nouveau site | Proposition |
|---|---|---|---|
| Articles | 14 | Pas dans l'export : **repris à la main** par Marie Dominique (#175) | Avant la bascule. Garder l'adresse de chaque article : l'ancien lien `/blog/<adresse>` fonctionne alors tout seul (#159, PR #167) |
| Événements | 2 | Pas dans l'export : repris à la main | Avant la bascule, si l'équipe le souhaite (le plus récent date de janvier 2026) |
| Photos et CV des profils | 296 photos | **Absents des exports** (#86, ouverte) | Dépend de la réponse de Datalumni (#86). Sinon, chaque membre remet sa photo |
| Relations de mentorat | 6 | `mentoring_pairs.csv` | **Abandonné** : trop peu de lignes (`export-reel.md`) |
| Offres et candidatures | 1 offre, 66 candidatures | `jobs.csv`, `job_applications.csv` | Domaine de Vera |
| Groupes (clubs), messages | 1 club, en attente de validation | Pas dans l'export | **Abandonné** : rien à reprendre |
| Enquête France Compétences | 6314 lignes | Hors du site | **Abandonné** pour le site : conservée par l'établissement |

## 3. L'administration

| Fonction de Datalumni | Nouveau site | Proposition |
|---|---|---|
| Référentiels : sites, niveaux, diplômes, secteurs, types de contrat, tags | **Fait** (back-office) | — |
| Validation des inscriptions | **Fait** (page des validateurs) | — |
| Import de l'annuaire Datalumni | **Fait** (`importer_datalumni`) ; bilan et rapport dans un fichier : PR #164 | — |
| **Import CSV de membres** : promos sortantes, étudiants de l'année | Absent | **Après la bascule**, avant juin 2027 (sortie de la promo 2027) |
| **Changement de rôle en masse** (par exemple : étudiants diplômés → alumni) | Absent | **Après la bascule** : une action groupée du back-office, au même moment |
| **Export des membres** (CSV) | Absent | Après la bascule, si l'équipe administrative en a besoin. Réservé aux administrateurs (RGPD) |
| Relance des comptes inactifs | Absente | Remplacée par l'**e-mail d'annonce** de la bascule (§ 4) ; une relance plus tard, si besoin |
| Tableau de bord et statistiques | Absent | **Abandonné** pour l'instant : l'accueil affiche déjà les chiffres clés |

## 4. Les e-mails

| Fonction | Nouveau site | Proposition |
|---|---|---|
| E-mails du compte : inscription, lien de connexion, mot de passe | **Fait** (Mailpit en développement) | — |
| **E-mail d'annonce de la bascule**, aux 1233 comptes activés (décision du 30 novembre, #86) | Absent | **Avant la bascule, indispensable.** Il donne l'adresse de la page de connexion, pas un lien : le lien de première connexion ne dure qu'une heure. Rien aux 4905 comptes jamais activés. Envoi par lots ; prestataire et DNS (SPF, DKIM, DMARC) : Timothée |
| Newsletter, avec désinscription | Absente | Garder le consentement **avant** la bascule (§ 1) ; l'envoi peut venir **après**. Datalumni l'utilise-t-il vraiment ? Question posée à Philippe (`docs/01`, § 3) |
| Adresses mortes (rejets) | Absent | **Après la bascule** : il faut le vrai prestataire d'envoi. Les adresses de l'école fermées passent par « Je n'ai plus accès à mon adresse e-mail » (#153) |

## 5. Les comptes

| Fonction | Nouveau site | Proposition |
|---|---|---|
| Première connexion d'un compte importé | **En cours** (#85, Alex) | — |
| Adresse de l'école fermée (environ 220 membres actifs, #86) | **En cours** : « Je n'ai plus accès à mon adresse e-mail » (#153, PR #157, Alex) | Avant la bascule : ces membres ne recevront ni l'annonce ni le lien |
| Anciens mots de passe | **Abandonné** : Datalumni ne les fournit pas. Chaque membre définit le sien par un lien (#85) | — |
| Connexion avec Google ou LinkedIn | Absente | Domaine d'Alex. Il faut d'abord les applications Google et LinkedIn de l'ENC (`docs/06`, § 2) |
| Anciens liens `/profile/…`, `/directory`, `/blog/…` | **En cours** (PR #167, #159) | — |

## Ce qu'il faut décider avant la bascule

1. Avec Alex et Steeve : les notifications du § 1 (`notifications_event`, `notifications_registration`), et dans quel champ. Je les ajoute ensuite à l'import.
2. Avec Timothée : l'envoi de l'e-mail d'annonce (prestataire, lots, DNS).
3. Avec l'équipe : qui reprend à la main les 2 événements, en gardant leur adresse (les 14 articles : Marie Dominique, #175).
