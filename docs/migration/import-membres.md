# Import de l'annuaire Datalumni

Issue #84 (Luc). La commande lit le `directory.csv` de Datalumni, décrit dans [export-reel.md](export-reel.md), et crée un compte par ligne. Pour s'entraîner, on utilise l'export factice, au même format ([export-factice.md](export-factice.md)).

```bash
docker compose exec web python manage.py generer_export_factice
docker compose exec web python manage.py importer_datalumni exports/datalumni-factice-directory.csv
```

→ « 6138 membres créés, 0 mis à jour, 0 ignorés, en … s. », puis le rapport des cas à regarder.

Le vrai fichier ne s'importe que sur le poste de la personne autorisée, depuis `sources/` (décision 0006). Ni ses lignes ni le rapport ne se copient dans une issue, une PR, Slack ou une IA : on cite seulement des nombres, ou un identifiant Datalumni.

## Rejouable, tout ou rien

- Un membre est retrouvé par son identifiant Datalumni (`user_id` → `legacy_id`) : relancer l'import **ne crée pas de doublon**. Il remet à jour ce que l'export contient (nom, catégorie, civilité, visibilité, situation, rôle de mentorat, poste actuel, dernière connexion), pour les comptes dont le titulaire n'est **pas encore venu** sur le nouveau site.
- **Un membre déjà venu sur le nouveau site** (il a défini son mot de passe) **n'est plus touché du tout** par une relance : ses choix d'ici priment (retrait de l'annuaire, nouvelle adresse…). La commande le compte à part : « déjà venus sur le nouveau site ».
- Le statut de l'inscription n'est fixé qu'à la création du compte : une relance ne le change jamais.
- Une erreur au milieu annule tout : la base n'est jamais à moitié importée.

## Correspondance des colonnes

| `directory.csv` | Nouveau site | Règle |
|---|---|---|
| `user_id` | `legacy_id` | Retrouve le membre à chaque relance |
| `email` | `email`, et l'adresse de django-allauth | En minuscules. Adresse **non vérifiée** : elle le sera quand le membre définira son mot de passe par le lien reçu (#85) |
| — | Mot de passe | **Aucun mot de passe utilisable** : Datalumni ne les fournit pas |
| — | `statut_inscription` | « Validée » : un compte activé chez Datalumni est considéré comme validé |
| `first_name`, `last_name`, `birth_name` | `prenom`, `nom`, `nom_de_naissance` | **Gardés tels quels**, majuscules comprises (accord de M. Robert sur #84) |
| `civility` | `civilite` | `Mme.` et `Madame` → madame ; `M.` et `Monsieur` → monsieur ; `Non renseigné` → vide |
| `category` | `categorie` | Deux catégories : **la première est gardée** (accord de M. Robert sur #84) |
| `visibility_directory` | `visible_dans_annuaire` | Toujours `True` chez Datalumni ; une case vide aussi |
| `import_date`, sinon `account_activation_date` | `cree_le` | |
| `last_login` | `last_login` | |
| `account_status` | `compte_active` | `True` : visible dans l'annuaire dès l'import. `False` (jamais activé chez Datalumni) : **hors de l'annuaire** jusqu'à ce que le membre définisse son mot de passe (#85) |
| `location` | `localisation` | Telle quelle ; coupée à 100 caractères et signalée si elle est plus longue |
| `business_sector` | `secteur` | Retrouvé par son nom dans le référentiel, sans tenir compte des majuscules ; **inconnu : signalé, jamais créé** |
| `job_search` | `recherche_opportunite` | `True` → oui ; `False` ou vide → non |
| `visibility_recruiters` | `visible_recruteurs` | `True` → oui ; `False` ou vide → non. La règle d'affichage pour les recruteurs reste à décider |
| `mentoring_role` | `ProfilMentorat.role` | `mentor` → mentor ; `mentee` → mentoré ; `mentor / mentee` → les deux. Vide : pas de profil. Comme une formation, un rôle retiré chez Datalumni n'est pas supprimé ici. Les sujets et le nombre de mentorés ne sont pas dans l'export : 1 mentoré par défaut, sans sujet |
| `current_position`, `current_company` | `Experience` (poste, entreprise) | Le **poste actuel** du parcours, **sans année de début** : l'export ne la donne pas. Le membre peut l'ajouter dans son profil, sans y être obligé ; la fiche affiche « (aujourd'hui) ». Il faut les deux colonnes : sinon, signalé et pas repris. Coupés à 150 caractères et signalés s'ils sont plus longs. Relance : mis à jour, sans doublon ; vidé chez Datalumni, il est gardé ici |
| `degree`, `campus`, `promotion_year` | `Formation` (diplôme, site, promo) | Voir « Diplômes et promos » ci-dessous |

**Pas encore importés :**
- `notifications_newsletter`, `notifications_event`, `notifications_registration` : pas encore de champ ;
- `phone` : abandonnée (minimisation, RGPD).

## Diplômes et promos

Chaque diplôme de la colonne `degree` devient une **formation** du membre (diplôme, site, promo). Les règles ont été proposées à M. Robert sur #84 :

| Cas (volumes de l'export réel) | Ce que fait l'import |
|---|---|
| Un diplôme, un site, une année | Une formation complète : « BTS SIO, promo 2017 — ENC Bessières » |
| Plusieurs diplômes pour une seule année (`BTS CG / DCG`, 121 comptes) | Une formation par diplôme ; **l'année va au dernier cité**, les autres restent sans promo. Signalé dans le rapport |
| Deux sites (52 comptes) | **Site vide** : on ne sait pas lequel va avec quel diplôme. Signalé |
| Pas de site (1160 comptes) | Site vide, sans signalement : c'est normal chez Datalumni |
| Pas de diplôme (437 comptes) | Pas de formation : surtout des recruteurs et des enseignants |
| Diplôme ou site inconnu du référentiel | **Signalé, jamais créé** : le nom est comparé sans tenir compte des majuscules |
| Une année sans diplôme, ou hors de 1950-2100 | Signalé ; l'année n'est pas reprise |

Le site et la promo d'une formation sont donc **facultatifs** (migration `referentiels` 0006). L'annuaire, la fiche du membre, la page d'accueil et le back-office n'affichent ni promo ni site vides.

Une relance met à jour la promo et le site sans doublon : un diplôme ne compte qu'une fois par membre. Une formation retirée chez Datalumni n'est pas supprimée ici.

## Lire le rapport

À la fin, la commande liste les cas à regarder, **regroupés par cause**, avec l'identifiant Datalumni seulement. Pour retrouver un membre, collez son identifiant dans la recherche de l'administration des membres.

| Cas | Le compte est… | Que faire |
|---|---|---|
| Pas d'adresse e-mail, catégorie inconnue | **Ignoré** | Vérifier l'export : le format réel a peut-être changé |
| Adresse déjà utilisée par un autre compte | **Ignoré** : on ne touche pas au compte existant | Trancher à la main : rattacher le compte à Datalumni, ou laisser la personne choisir |
| Sans catégorie, sans prénom ou sans nom | Importé, à vérifier | Compléter dans le back-office |
| Plusieurs catégories | Importé avec la première, à vérifier | Corriger dans le back-office si besoin |
| Plusieurs diplômes, deux sites, diplôme ou site inconnu, promo sans diplôme | Importé, à vérifier | Compléter ou corriger la formation dans le back-office |
| Secteur ou rôle de mentorat inconnu, localisation ou poste actuel coupé | Importé, à vérifier | Compléter dans le back-office |
| Poste actuel sans intitulé ou sans entreprise | Importé **sans** ce poste, à vérifier | Le membre pourra le saisir dans son profil |
| Homonymes (même prénom et même nom, sans tenir compte des accents ni des majuscules) | Importés tous les deux | **Ne jamais fusionner sans preuve** : ce sont souvent deux personnes |
