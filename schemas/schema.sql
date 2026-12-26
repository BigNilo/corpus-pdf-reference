-- =====================================================================
--  Base de référence de PDF originaux et modifiés – schéma relationnel
--  Mémoire N. Ornigg (ESC/UNIL, 2026) – version 0.1, prototype
--
--  Basé sur Diagramme_relationnel.drawio (même tables, mêmes noms),
--  aligné sur le questionnaire LimeSurvey 848441 : chaque colonne indique
--  entre crochets la question d'où vient la valeur, ex. [G01Q08].
--
--  Écrit pour SQLite 3 (fichier unique, aucun serveur) ; passe sur
--  PostgreSQL en remplaçant INTEGER PRIMARY KEY AUTOINCREMENT par
--  SERIAL / GENERATED ALWAYS AS IDENTITY et les CHECK (...) IN (...) par des ENUM.
--  Les booléens sont stockés en 0/1.
-- =====================================================================
PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------
-- 1. Qui a saisi le fichier
-- ---------------------------------------------------------------------
CREATE TABLE examiner (
    examiner_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    contributor_name  TEXT NOT NULL UNIQUE                      -- [G01Q01]
);

-- ---------------------------------------------------------------------
-- 2. Tout PDF du corpus (original OU modifié) : 1 ligne = 1 réponse au questionnaire
--    Identifiant = empreinte SHA-256 du fichier entier.
-- ---------------------------------------------------------------------
CREATE TABLE pdf_file (
    hash_sha256      TEXT PRIMARY KEY                           -- [G01Q08]
                     CHECK (length(hash_sha256) = 64 AND hash_sha256 NOT GLOB '*[^0-9a-f]*'),
    examiner_id      INTEGER NOT NULL REFERENCES examiner(examiner_id),
    entry_date       DATE NOT NULL,                             -- [G01Q02] date de saisie
    os_used          TEXT CHECK (os_used IN ('macOS','Windows','Linux','iOS','Android','other')),  -- [G01Q10]
    os_version       TEXT,                                      -- [G01Q11]
    file_name        TEXT NOT NULL,                             -- [G01Q12]
    file_size_bytes  INTEGER NOT NULL CHECK (file_size_bytes > 0),  -- [G01Q13]
    num_pages        INTEGER CHECK (num_pages > 0),             -- [G01Q14]
    status           TEXT NOT NULL CHECK (status IN ('original','modified')),  -- [G01Q05]
    file_path        TEXT,                                      -- [G01Q52] fichier déposé (chemin dans le dépôt)
    comments         TEXT                                       -- [G18Q60]
);

-- ---------------------------------------------------------------------
-- 3. Branche ORIGINAL (bleu)
-- ---------------------------------------------------------------------
CREATE TABLE original (
    pdf_hash       TEXT PRIMARY KEY REFERENCES pdf_file(hash_sha256) ON DELETE CASCADE,
    category       TEXT CHECK (category IN ('contract','bank_document','invoice','official_letter',
                                            'report','form','identity_document')),     -- [G02Q15]
    purpose        TEXT,                                        -- [G02Q16]
    creation_type  TEXT NOT NULL CHECK (creation_type IN ('digital','scanned'))      -- [G02Q18]
);

-- 3a. Créé numériquement (G02Q18 = DIGI)
CREATE TABLE digitally_created (
    original_hash          TEXT PRIMARY KEY REFERENCES original(pdf_hash) ON DELETE CASCADE,
    software               TEXT NOT NULL,                       -- [G03Q30] (+ G03Q30_other)
    software_version       TEXT,                                -- [G03Q32]
    environment            TEXT CHECK (environment IN ('desktop','web','mobile')),   -- [G03Q31]
    -- caractéristiques du PDF [G03Q37] (le diagramme avait un seul champ TEXT)
    password_protected     INTEGER NOT NULL DEFAULT 0 CHECK (password_protected IN (0,1)),
    ocr_processed          INTEGER NOT NULL DEFAULT 0 CHECK (ocr_processed IN (0,1)),
    compressed             INTEGER NOT NULL DEFAULT 0 CHECK (compressed IN (0,1)),
    hybrid                 INTEGER NOT NULL DEFAULT 0 CHECK (hybrid IN (0,1)),
    contains_javascript    INTEGER NOT NULL DEFAULT 0 CHECK (contains_javascript IN (0,1)),
    characteristics_unknown INTEGER NOT NULL DEFAULT 0 CHECK (characteristics_unknown IN (0,1)),
    -- métadonnées à la création [G03Q36] (absent du diagramme)
    metadata_deleted       INTEGER NOT NULL DEFAULT 0 CHECK (metadata_deleted IN (0,1)),
    metadata_added         INTEGER NOT NULL DEFAULT 0 CHECK (metadata_added IN (0,1)),
    metadata_unknown       INTEGER NOT NULL DEFAULT 0 CHECK (metadata_unknown IN (0,1))
);

-- 3b. Scanné (G02Q18 = SCAN)
CREATE TABLE scanned (
    original_hash    TEXT PRIMARY KEY REFERENCES original(pdf_hash) ON DELETE CASCADE,
    scanner_brand    TEXT,                                      -- [G06Q33_SQ002]
    scanner_model    TEXT,                                      -- [G06Q33_SQ001]
    scan_parameters  TEXT,                                      -- [G06Q34]
    scan_mode        TEXT CHECK (scan_mode IN ('computer','scanner_buttons'))  -- [G06Q35]
);

-- 3c. Contenu de l'original [G03Q19 si numérique / G04Q20 si scanné]
CREATE TABLE content (
    content_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    original_hash     TEXT NOT NULL UNIQUE REFERENCES original(pdf_hash) ON DELETE CASCADE,  -- 1,1
    typed_text        INTEGER NOT NULL DEFAULT 0 CHECK (typed_text IN (0,1)),
    images            INTEGER NOT NULL DEFAULT 0 CHECK (images IN (0,1)),
    handwritten_text  INTEGER NOT NULL DEFAULT 0 CHECK (handwritten_text IN (0,1)),
    handwritten_sign  INTEGER NOT NULL DEFAULT 0 CHECK (handwritten_sign IN (0,1)),
    scanned_sign      INTEGER NOT NULL DEFAULT 0 CHECK (scanned_sign IN (0,1)),
    certificate_sign  INTEGER NOT NULL DEFAULT 0 CHECK (certificate_sign IN (0,1)),
    hyperlinks        INTEGER NOT NULL DEFAULT 0 CHECK (hyperlinks IN (0,1))
);

-- 3d. Détail des éléments du contenu (0,N par contenu)
--     Texte : [G04Q61] élément, [G04Q62] police / taille / couleur / style
--     Image : [G05Q27] rognée, [G05Q29] glisser ou copier, [G05Q28] image déposée, [G06Q58] source
CREATE TABLE content_detail (
    detail_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    content_id    INTEGER NOT NULL REFERENCES content(content_id) ON DELETE CASCADE,
    element_type  TEXT NOT NULL CHECK (element_type IN ('text','image','signature','hyperlink','other')),
    -- si texte
    text_value    TEXT,
    font_style    TEXT,
    font_size     TEXT,
    font_color    TEXT,
    vectorial     TEXT,               -- gras, italique, souligné… (texte libre dans le questionnaire)
    -- si image
    cropped       INTEGER CHECK (cropped IN (0,1)),
    copy_or_drag  TEXT CHECK (copy_or_drag IN ('drag_and_drop','copy','unknown')),
    upload_image  TEXT,
    image_source  TEXT,
    CHECK (element_type = 'text' OR (text_value IS NULL AND font_style IS NULL AND font_size IS NULL)),
    CHECK (element_type = 'image' OR (cropped IS NULL AND copy_or_drag IS NULL))
);

-- ---------------------------------------------------------------------
-- 4. Branche MODIFIED (orange)
-- ---------------------------------------------------------------------
CREATE TABLE modified (
    hash_sha256        TEXT PRIMARY KEY REFERENCES pdf_file(hash_sha256) ON DELETE CASCADE,
    original_hash      TEXT NOT NULL REFERENCES original(pdf_hash),              -- [G05Q20]
    save_method        TEXT,       -- [SAVEMODE] mode d'enregistrement déclaré
    description_other  TEXT        -- [G17Q58] description d'une modification « autre »
);

-- 4a. Outils de modification : PLUSIEURS possibles [G07Q43 choix multiples + G07Q44 versions]
--     (remplace software / software_version de MODIFIED dans le diagramme)
CREATE TABLE modification_tool (
    tool_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    modified_hash     TEXT NOT NULL REFERENCES modified(hash_sha256) ON DELETE CASCADE,
    software          TEXT NOT NULL,                            -- [G07Q43] (+ G07Q43_other)
    software_version  TEXT,                                     -- [G07Q44_SQxxx]
    UNIQUE (modified_hash, software)
);

-- 4b. Nature de la modification [G07Q48] (1,1 par fichier modifié)
CREATE TABLE nature_of_modification (
    nature_mod_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    modified_hash     TEXT NOT NULL UNIQUE REFERENCES modified(hash_sha256) ON DELETE CASCADE,
    typed_text        INTEGER NOT NULL DEFAULT 0 CHECK (typed_text IN (0,1)),        -- SQ001
    images            INTEGER NOT NULL DEFAULT 0 CHECK (images IN (0,1)),            -- SQ002
    handwritten_text  INTEGER NOT NULL DEFAULT 0 CHECK (handwritten_text IN (0,1)),  -- SQ003
    handwritten_sign  INTEGER NOT NULL DEFAULT 0 CHECK (handwritten_sign IN (0,1)),  -- SQ004
    scanned_sign      INTEGER NOT NULL DEFAULT 0 CHECK (scanned_sign IN (0,1)),      -- SQ005
    certificate_sign  INTEGER NOT NULL DEFAULT 0 CHECK (certificate_sign IN (0,1)),  -- SQ006
    hyperlinks        INTEGER NOT NULL DEFAULT 0 CHECK (hyperlinks IN (0,1)),        -- SQ007
    metadata          INTEGER NOT NULL DEFAULT 0 CHECK (metadata IN (0,1)),          -- SQ008
    pages             INTEGER NOT NULL DEFAULT 0 CHECK (pages IN (0,1)),             -- SQ009
    other             INTEGER NOT NULL DEFAULT 0 CHECK (other IN (0,1)),             -- other
    other_text        TEXT                                                           -- G07Q48_other
);

-- 4c. Détail : quel élément, quelle action [G08Q49 à G08Q57 + commentaires]
CREATE TABLE modification_detail (
    detail_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    nature_mod_id  INTEGER NOT NULL REFERENCES nature_of_modification(nature_mod_id) ON DELETE CASCADE,
    element_type   TEXT NOT NULL CHECK (element_type IN ('typed_text','image','handwritten_text','handwritten_sign',
                                   'scanned_sign','certificate_sign','hyperlink','metadata','page','other')),
    action_type    TEXT NOT NULL CHECK (action_type IN ('addition','modification','deletion','font_style_change',
                                   'repositioning','copy_paste','cropping','replacement','resizing','rotation',
                                   'masking','duplication','creator_changed','producer_changed','dates_changed',
                                   'title_author_subject_changed','reordering','merging','splitting','other')),
    comment        TEXT                                         -- [G08Qxx_SQxxxcomment] ce qui a été fait
);

-- ---------------------------------------------------------------------
-- 5. (Proposition) Caractéristiques OBSERVABLES, mesurées par script, jamais saisies
--    → séparation « historique déclaré » (tables ci-dessus) / « traces mesurées » (ici)
-- ---------------------------------------------------------------------
CREATE TABLE observed_features (
    hash_sha256     TEXT PRIMARY KEY REFERENCES pdf_file(hash_sha256) ON DELETE CASCADE,
    pdf_version     TEXT,
    producer        TEXT,
    creator         TEXT,
    creation_date   TEXT,
    mod_date        TEXT,
    eof_count       INTEGER,          -- nombre de %%EOF (révisions / enregistrements incrémentaux)
    has_xmp         INTEGER CHECK (has_xmp IN (0,1)),
    encrypted       INTEGER CHECK (encrypted IN (0,1)),
    fonts           TEXT,             -- liste JSON des polices
    image_count     INTEGER,
    annotation_count INTEGER,
    tool_used       TEXT,             -- outil d'extraction + version
    extracted_at    TEXT
);

-- ---------------------------------------------------------------------
-- 6. Règles de cohérence (le statut doit correspondre à la branche)
-- ---------------------------------------------------------------------
CREATE TRIGGER original_statut BEFORE INSERT ON original
WHEN (SELECT status FROM pdf_file WHERE hash_sha256 = NEW.pdf_hash) <> 'original'
BEGIN SELECT RAISE(ABORT, 'pdf_file.status doit être original'); END;

CREATE TRIGGER modified_statut BEFORE INSERT ON modified
WHEN (SELECT status FROM pdf_file WHERE hash_sha256 = NEW.hash_sha256) <> 'modified'
BEGIN SELECT RAISE(ABORT, 'pdf_file.status doit être modified'); END;

CREATE TRIGGER digital_type BEFORE INSERT ON digitally_created
WHEN (SELECT creation_type FROM original WHERE pdf_hash = NEW.original_hash) <> 'digital'
BEGIN SELECT RAISE(ABORT, 'original.creation_type doit être digital'); END;

CREATE TRIGGER scanned_type BEFORE INSERT ON scanned
WHEN (SELECT creation_type FROM original WHERE pdf_hash = NEW.original_hash) <> 'scanned'
BEGIN SELECT RAISE(ABORT, 'original.creation_type doit être scanned'); END;

-- ---------------------------------------------------------------------
-- 7. Index et vues utiles
-- ---------------------------------------------------------------------
CREATE INDEX idx_modified_original ON modified(original_hash);
CREATE INDEX idx_tool_software     ON modification_tool(software);
CREATE INDEX idx_detail_action     ON modification_detail(element_type, action_type);

-- Une ligne par fichier modifié, avec son original et ses outils
CREATE VIEW v_modifications AS
SELECT m.hash_sha256, f.file_name, o.pdf_hash AS original_hash, fo.file_name AS original_name,
       COALESCE(dc.software, 'scan') AS original_software,
       (SELECT group_concat(software || COALESCE(' ' || software_version, ''), ' + ')
          FROM modification_tool t WHERE t.modified_hash = m.hash_sha256) AS tools,
       (SELECT group_concat(element_type || ':' || action_type, ', ')
          FROM modification_detail d JOIN nature_of_modification n USING (nature_mod_id)
         WHERE n.modified_hash = m.hash_sha256) AS actions,
       m.save_method, f.num_pages, fo.num_pages AS original_pages
FROM modified m
JOIN pdf_file f  ON f.hash_sha256 = m.hash_sha256
JOIN original o  ON o.pdf_hash = m.original_hash
JOIN pdf_file fo ON fo.hash_sha256 = o.pdf_hash
LEFT JOIN digitally_created dc ON dc.original_hash = o.pdf_hash;
