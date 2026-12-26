# Base de référence de PDF originaux et modifiés

Cette base rassemble des PDF **originaux** et des versions **modifiées** de ces originaux, avec pour chaque fichier son historique de production : avec quel logiciel il a été créé, ce qui a été modifié, avec quel outil et quelle version. Chaque fichier est identifié par son empreinte **SHA-256**.

Les informations sont saisies par les contributeurs dans un **questionnaire LimeSurvey**. Un script transforme les réponses en base de données (JSON + SQLite), et une **interface web** permet de consulter chaque fichier à côté de ses caractéristiques.

```
Contributeur ──► Questionnaire LimeSurvey ──► Export VV ──► exporter_bdd.py ──► base/ ──► Interface
  (décrit son PDF,                                           (traduit, vérifie,     corpus.json
   dépose le fichier)                                         copie les PDF)        corpus.sqlite
                                                                                    fichiers/
```

---

## Contenu du dossier

```
bdd/
├── README_bdd.md            ce fichier
├── exporter_bdd.py          réponses LimeSurvey → base
├── schemas/
│   ├── schema.sql           structure de la base SQLite (tables, règles)
│   └── corpus.schema.json   structure du fichier JSON (champs, types, valeurs autorisées)
├── base/                    produit par exporter_bdd.py — ne pas modifier à la main
│   ├── corpus.json          tous les documents, dans un seul fichier
│   ├── corpus.sqlite        la même chose sous forme de base relationnelle
│   └── fichiers/
│       ├── originaux/       les PDF originaux
│       └── modifies/        les PDF modifiés
└── application/             interface de consultation (Streamlit)
    ├── interface.py         fichier principal
    ├── donnees.py           lecture de la base
    ├── filtres.py           filtres
    ├── affichage_pdf.py     aperçu du fichier
    ├── affichage_fiche.py   caractéristiques
    └── affichage_liens.py   liens original ↔ modifications
```

## Installation

Python 3.10 ou plus récent, puis :

```
pip3 install pymupdf streamlit
```

---

## 1. Contribuer (contributeur)

Une réponse au questionnaire = un PDF. Avant de produire les fichiers, lire la liste des champs (partie « Ce que contient la base ») : on note tout **pendant** la production.

**Un original**
1. Créer le PDF avec son logiciel habituel.
2. Calculer son SHA-256 (Mac : `shasum -a 256 fichier.pdf` ; Windows : `Get-FileHash fichier.pdf -Algorithm SHA256`).
3. Remplir le questionnaire en répondant « original » : identité et système, hash, nom, taille, pages, type de document, logiciel et version, contenu.
4. Déposer le PDF dans `base/fichiers/originaux/`.

**Une version modifiée**
1. Partir **toujours d'une copie de l'original**, jamais d'un fichier déjà modifié.
2. Modifier, enregistrer, calculer le SHA-256 du nouveau fichier.
3. Remplir le questionnaire en répondant « modifié » : **hash de l'original** (qui doit déjà avoir été saisi), outil et version, ce qui a été modifié et comment (ancienne → nouvelle valeur dans les commentaires).
4. Déposer le PDF dans `base/fichiers/modifies/`.


## 2. Mettre à jour la base (responsable)

À faire chaque fois que de nouvelles réponses arrivent.

1. Dans LimeSurvey, **exporter toutes les réponses** au format **VV** (Réponses → Exporter → Exportation VV). Ne pas limiter l'export à une plage de réponses.
2. Lancer le script :

```
cd bdd
python3 exporter_bdd.py --vv export_reponses.csv --mesures
```

`--mesures` ajoute les caractéristiques mesurées directement dans chaque PDF (voir plus bas).

Le script **reconstruit toute la base** à chaque fois à partir de l'export : une réponse corrigée ou supprimée dans LimeSurvey l'est aussi dans la base. Seuls les PDF nouveaux ou changés sont recopiés.

**Contrôles faits par le script.** Une réponse qui ne passe pas un contrôle est mise de côté et signalée par ⚠ :

| Message | Ce qu'il faut faire |
|---|---|
| réponse non terminée | demander au contributeur de terminer le questionnaire |
| ni original ni modifié | la question G01Q05 est vide : compléter la réponse |
| hash absent ou invalide | le SHA-256 doit faire 64 caractères (0-9, a-f) |
| le fichier ne correspond pas au hash déclaré | mauvais fichier déposé, ou hash mal recopié |
| même hash que … | le fichier est déjà dans la base (doublon, ou modification sans effet) |
| l'original n'est pas dans la base | saisir d'abord l'original |
| modifie un fichier déjà modifié* | chaîne de modifications, pas encore prise en charge |

\* Dans le cas d'une modification faite sur un fichier modifié, le fichier qui subit la modification doit être reremplit comme un original. Son hash devient le hash "original". 



## 3. Consulter (tout le monde)

```
cd bdd
streamlit run application/interface.py
```

Le navigateur s'ouvre sur l'interface :
- **à gauche**, le PDF : aperçu page par page et téléchargement du fichier d'origine (même SHA-256) ;
- **à droite**, ses caractéristiques : ce qui a été **déclaré** dans le questionnaire, ce qui a été **mesuré** dans le fichier, et toutes les données brutes ;
- **en bas**, les liens : les versions modifiées d'un original, ou l'original d'une version modifiée ;
- **dans la barre latérale**, des filtres combinables (statut, type de document, création, outils, élément modifié, recherche par nom ou par hash).

Pour partager la base, il suffit d'envoyer le dossier `bdd/` (compressé) : les chemins des PDF sont relatifs à ce dossier.

---

## Ce que contient la base

Chaque document est soit un **original**, soit une **modification** d'un original. Les informations **déclarées** viennent du questionnaire (code de la question entre crochets) ; les informations **mesurées** sont relevées automatiquement dans le fichier.

**Tous les fichiers** (`pdf_file`)

| Champ | Question |
|---|---|
| SHA-256 (identifiant) | [G01Q08] |
| contributeur, date de saisie | [G01Q01], [G01Q02] |
| système d'exploitation et version | [G01Q10], [G01Q11] |
| nom, taille, nombre de pages | [G01Q12], [G01Q13], [G01Q14] |
| original ou modifié | [G01Q05] |
| fichier déposé | [G01Q52] |
| commentaires | [G18Q60] |

**Originaux** (`original`, `digitally_created`, `scanned`, `content`, `content_detail`)

| Champ | Question |
|---|---|
| type de document, but | [G02Q15], [G02Q16] |
| créé numériquement ou scanné | [G02Q18] |
| logiciel de création, version, environnement (bureau / web / mobile) | [G03Q30], [G03Q32], [G03Q31] |
| caractéristiques (mot de passe, OCR, compression, hybride, JavaScript) | [G03Q37] |
| métadonnées supprimées ou ajoutées | [G03Q36] |
| scanner, paramètres, mode de numérisation | [G06Q33], [G06Q34], [G06Q35] |
| contenu (texte tapé, images, manuscrit, signatures, liens) | [G03Q19] / [G04Q20] |
| éléments de texte (police, taille, couleur, style) | [G04Q61], [G04Q62] |
| images (rognée, glissée ou copiée, source) | [G05Q27], [G05Q29], [G06Q58] |

**Modifications** (`modified`, `modification_tool`, `nature_of_modification`, `modification_detail`)

| Champ | Question |
|---|---|
| hash de l'original | [G05Q20] |
| outil(s) de modification et versions (plusieurs possibles) | [G07Q43], [G07Q44] |
| nature de la modification (texte, images, signatures, métadonnées, pages…) | [G07Q48] |
| détail : élément, action (ajout, modification, suppression…) et commentaire | [G08Q49] à [G08Q57] |
| description d'une modification « autre » | [G17Q58] |

**Caractéristiques mesurées** (`observed_features`, avec `--mesures`) : version PDF, Producer, Creator, dates de création et de modification, nombre de marques `%%EOF` (enregistrements successifs), présence de XMP, chiffrement, polices, nombre d'images et d'annotations, outil et date de la mesure.

Les détails (types, valeurs autorisées, champs obligatoires) sont dans `schemas/schema.sql` et `schemas/corpus.schema.json`.

### Exemples de requêtes SQL (`base/corpus.sqlite`)

```sql
-- Nombre de modifications par outil
SELECT software, count(*) FROM modification_tool GROUP BY software ORDER BY 2 DESC;

-- Toutes les modifications d'un original
SELECT * FROM v_modifications WHERE original_name = 'contrat.pdf';

-- Producer observé selon l'outil de modification
SELECT t.software, o.producer, count(*)
FROM modification_tool t JOIN observed_features o ON o.hash_sha256 = t.modified_hash
GROUP BY 1, 2 ORDER BY 1;
```

---

## Limites de la version actuelle

- Les PDF déposés dans LimeSurvey ne sont pas transmis par l'export VV : ils doivent être copiés à la main dans `base/fichiers/`.
- Le questionnaire ne vérifie pas que l'original d'une modification existe, ni le format des nombres : c'est le script qui le signale après coup.
- Une modification d'un fichier déjà modifié (chaîne de modifications) n'est pas encore prise en charge.
- Il n'existe pas de catégorie « traitement du document » (compression, OCR, suppression du mot de passe) : ces modifications sont classées « autre ».
- La base et l'interface fonctionnent sur un seul ordinateur ; un serveur partagé reste à mettre en place.
