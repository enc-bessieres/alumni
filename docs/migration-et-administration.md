# Migration Datalumni et administration

Domaine de Luc (issues #10, #39, #84, #158, #159, #161, #162, #177). Cette page explique ce qui existe, comment s'en servir et comment le vérifier. Les détails sont dans les pages citées : celle-ci sert de porte d'entrée.

**Uniquement avec l'export factice** (décision 0006) : le vrai fichier de Datalumni ne s'ouvre que sur le poste de la personne autorisée, et rien de ce qu'il contient ne va dans le dépôt, une issue, une PR, Slack ou une IA.

## Ce qui est livré

| Élément | Où | Rôle |
|---|---|---|
| **Import de l'annuaire** | `datalumni/importation.py`, commande `importer_datalumni` | Lit le `directory.csv` de Datalumni et crée un compte par ligne, avec ses formations (diplôme, site, promo). Rejouable sans doublon, tout ou rien |
| **Bilan et rapport** | `datalumni/importation.py` (`bilan()`), option `--rapport` | À la fin de l'import : les contrôles en nombres, puis les cas à vérifier, regroupés par cause, avec l'identifiant Datalumni seulement (#158) |
| **Export factice** | `datalumni/export_factice.py`, commande `generer_export_factice` | Un faux `directory.csv` au format réel : 6138 comptes inventés, avec les cas difficiles du vrai fichier. Même graine, même fichier |
| **Compte activé** | champ `compte_active` du membre (Alex, #85), rempli par l'import | `account_status` de Datalumni : seuls les comptes activés là-bas entrent dans l'annuaire |
| **Anciens liens** | `datalumni/anciens_liens.py`, `datalumni/urls.py` | `/profile/<identifiant>` mène à la fiche du membre, `/directory` à l'annuaire, `/blog/<adresse>` à l'article de même adresse (#159) |
| **Recherche par identifiant** | `membres/admin.py` | Un identifiant du rapport, collé dans la recherche des membres du back-office, retrouve le compte |
| **Référentiels** | `referentiels/`, back-office | Sites, niveaux, diplômes, secteurs, types de contrat, tags : voir [donnees-de-developpement.md](donnees-de-developpement.md) |

**Les pages du domaine :**

| Page | À lire pour… |
|---|---|
| [migration/export-reel.md](migration/export-reel.md) | Le format et les volumes du vrai fichier (colonnes, nombres seulement) |
| [migration/export-factice.md](migration/export-factice.md) | Ce que le faux fichier reproduit, et ce qu'il invente |
| [migration/import-membres.md](migration/import-membres.md) | Les règles de l'import, colonne par colonne, et la lecture du rapport |
| [migration/ecarts-datalumni.md](migration/ecarts-datalumni.md) | Ce que Datalumni fait et que le nouveau site ne fait pas (encore) |
| [recette/migration.md](recette/migration.md) | Les 9 scénarios de recette, avec les résultats attendus |
| [bascule.md](bascule.md) | La procédure du jour J, pas à pas, et les durées mesurées |

## Lancer l'import

```bash
docker compose exec web python manage.py generer_export_factice
docker compose exec web python manage.py importer_datalumni exports/datalumni-factice-directory.csv --rapport exports/rapport.txt
```

- `generer_export_factice` : `--sortie` pour un autre fichier, `--graine 7` pour un autre tirage, tout aussi reproductible.
- `--rapport` écrit les cas à vérifier dans un fichier ; l'écran ne montre que leurs titres et leur nombre. Sans `--rapport`, tout s'affiche à l'écran.
- `exports/` n'est pas versionné : le faux fichier et le rapport ne partent jamais dans le dépôt.

**Rejouable :** un membre est retrouvé par son identifiant Datalumni (`legacy_id`). Relancer l'import ne crée aucun doublon : il remet à jour les comptes dont le titulaire n'est pas encore venu sur le nouveau site. **Un membre déjà venu** (il a défini son mot de passe) n'est plus touché du tout : ses choix d'ici priment.

**Tout ou rien :** une erreur au milieu annule tout. Un fichier qui n'a pas les colonnes de Datalumni est refusé avant d'écrire quoi que ce soit.

## Vérifier en 10 minutes

Dans une base à part (`alumni_blanc`), pour ne jamais toucher sa base de travail :

```bash
docker compose exec web python manage.py test datalumni
docker compose exec db dropdb -U alumni --if-exists alumni_blanc
docker compose exec db createdb -U alumni alumni_blanc
docker compose exec -e POSTGRES_DB=alumni_blanc web python manage.py migrate
docker compose exec web python manage.py generer_export_factice
docker compose exec -e POSTGRES_DB=alumni_blanc web python manage.py importer_datalumni exports/datalumni-factice-directory.csv --rapport exports/rapport.txt
docker compose exec -e POSTGRES_DB=alumni_blanc web python manage.py importer_datalumni exports/datalumni-factice-directory.csv --rapport exports/rapport.txt
```

| Vérification | Résultat attendu |
|---|---|
| Les tests | `OK` |
| `generer_export_factice` | « Export factice écrit : 6138 comptes → exports/datalumni-factice-directory.csv » |
| Le premier import | « 6138 membres créés, 0 mis à jour, 0 ignorés, en N s. » (une dizaine de secondes), puis « 5828 formations (diplôme, site et promo). » |
| Le bilan, juste après | 6138 comptes, dont 1233 activés ; 1233 dans l'annuaire ; 0 mots de passe définis, 0 adresses vérifiées ; 5828 formations, dont 1146 sans site et 137 sans promo ; 5 sans catégorie |
| Le second import | « 0 membres créés, 6138 mis à jour, 0 ignorés, en N s. » : aucun doublon, le même bilan |
| `Select-String -Path exports/rapport.txt -Pattern "@"` (PowerShell) | Aucune ligne : le rapport ne contient aucune adresse, seulement des identifiants |

Les anciens liens, la première connexion d'un compte importé et le back-office se vérifient sur un second site branché sur `alumni_blanc` : scénarios R5 à R9 de [recette/migration.md](recette/migration.md).

Pour finir : `docker compose exec db dropdb -U alumni alumni_blanc`.

## Lire le bilan

| Ligne | Ce qu'on attend juste après la bascule | Si ce n'est pas le cas |
|---|---|---|
| « N comptes, dont A activés » | N = le nombre de lignes de l'export ; A = les comptes activés chez Datalumni | Des comptes ignorés : lire le début du rapport |
| « A dans l'annuaire » | Le même A | Un compte activé mais caché : voir son choix de visibilité au back-office |
| « 0 mots de passe définis, 0 adresses vérifiées » | 0 et 0 : personne n'est encore venu | Un compte déjà venu (relance après l'ouverture) : normal, il n'est plus modifié |
| « formations, dont … sans site et … sans promo » | Les volumes de l'export ([export-reel.md](migration/export-reel.md)) | Un diplôme ou un site inconnu : lire le rapport |
| « … sans catégorie » | Quelques comptes | À compléter au back-office |

Après la bascule, « activés » compte aussi les membres activés par leur première connexion sur le nouveau site. Le détail de chaque cas du rapport, et ce qu'il faut en faire, est dans [import-membres.md](migration/import-membres.md#lire-le-rapport).

## Choix à connaître

- **Les données réelles ne quittent pas le poste autorisé** (décision 0006). Le vrai fichier se trouve dans `sources/`, un dépôt privé à part ; le rapport ne contient que des identifiants Datalumni, que le back-office sait retrouver.
- **Aucun mot de passe n'est repris** : Datalumni ne les fournit pas. Chaque membre définit le sien par un lien reçu à sa première connexion (#85).
- **Seuls les 1233 comptes activés chez Datalumni entrent dans l'annuaire.** Les 4905 autres n'y ont jamais mis les pieds : ils restent cachés jusqu'à leur première connexion, et ne reçoivent pas l'annonce de la bascule.
- **Tous les comptes importés sont « validés »** : un compte de Datalumni a déjà été accepté par l'école. Le statut n'est fixé qu'à la création : une relance ne le change jamais.
- **Rien n'est inventé** : un diplôme ou un site inconnu du référentiel est signalé, jamais créé ; une promo qu'on ne sait pas rattacher reste vide. Les noms sont gardés tels quels, majuscules comprises (accord de M. Robert sur #84).
- **Un ancien lien ne révèle pas un compte caché** : `/profile/…` d'un membre absent de l'annuaire mène à l'annuaire, comme un identifiant inconnu. Redirection temporaire (302) pour un profil, le membre pouvant se cacher plus tard ; permanente (301) pour `/directory`.

## Ce qui reste

- **Les colonnes que l'import ne reprend pas encore** ([ecarts-datalumni.md](migration/ecarts-datalumni.md), § 1) : `location`, `business_sector`, `job_search`, `visibility_recruiters`, et le poste actuel (`current_position`, `current_company`). Les champs arrivent avec #183 et #184 (Alex) ; je les ajoute à l'import après leur fusion. `phone` est abandonnée (minimisation, RGPD) ; `notifications_event` et `notifications_registration` sont à décider avec Alex et Steeve.
- **Le consentement à la newsletter** (`notifications_newsletter`, 300 comptes) : à garder avant la bascule.
- **Les CGU de l'ENC pour les comptes importés**, acceptées à la première connexion : issue #189 (Alex).
- **La migration à blanc n° 3**, puis la même sur le serveur : leurs durées vont dans [bascule.md](bascule.md).
- **Après la bascule** : l'import CSV des promos sortantes, le changement de catégorie en masse, l'export des membres ([ecarts-datalumni.md](migration/ecarts-datalumni.md), § 3).
