#!/usr/bin/env python3
"""
exporter_bdd.py – Construit la base de données du corpus à partir de plan_originaux.xlsx
(les mêmes valeurs que celles importées dans LimeSurvey) :

    corpus.sqlite   base SQLite (schéma : schema.sql)
    corpus.json     un seul fichier JSON avec tous les documents (schéma : corpus.schema.json)

Deux sources possibles :
  1) le plan Excel du mémoire (par défaut) ;
  2) les RÉPONSES DU QUESTIONNAIRE exportées de LimeSurvey (cas réel) :
     LimeSurvey → Réponses → Exporter → « Exportation VV » (fichier .csv/.txt séparé par tabulations).

Utilisation (dans corpus/bdd/) :
    python3 exporter_bdd.py                  # Excel : uniquement les lignes « Fait »
    python3 exporter_bdd.py --tous           # Excel : Fait + En cours
    python3 exporter_bdd.py --vv vvexport_848441.csv [autre.csv …]   # réponses LimeSurvey
    python3 exporter_bdd.py --mesures        # + caractéristiques observables (PyMuPDF) si les PDF sont présents
"""
import csv
import argparse, datetime, hashlib, json, re, sqlite3, sys, shutil
from pathlib import Path

ICI = Path(__file__).resolve().parent
BASE = ICI.parent if ICI.name == "bdd" else ICI          # dossier corpus/
PLAN = BASE / "00_plan" / "plan_originaux.xlsx"
SORTIE = ICI / "base"                 
SCHEMAS = ICI / "schemas" 
FICHIERS = SORTIE / "fichiers" 
IMAGES = FICHIERS / "images"           
# ------------------------------------------------------------ codes LimeSurvey → valeurs de la base
OS = {"AO01": "macOS", "AO02": "Windows", "AO03": "Linux", "AO04": "iOS", "AO05": "Android"}
CATEGORIE = {"SQ001": "contract", "SQ002": "bank_document", "SQ003": "invoice", "SQ004": "official_letter",
             "SQ005": "report", "SQ006": "form", "SQ008": "identity_document"}
CREATION = {"DIGI": "digital", "SCAN": "scanned"}
OUTIL_CREATION = {"SQ001": "Adobe Acrobat", "SQ002": "Adobe InDesign", "SQ003": "Adobe Photoshop", "SQ004": "Adobe Illustrator",
                  "SQ005": "Microsoft Word", "SQ006": "Microsoft PowerPoint", "SQ007": "Microsoft Excel",
                  "SQ008": "LibreOffice Writer", "SQ012": "Google Docs", "SQ011": "LaTeX", "SQ010": "ChatGPT", "SQ009": "Claude"}
ENVIRONNEMENT = {"AO01": "desktop", "AO02": "web", "AO03": "mobile"}
SCAN_MODE = {"AO01": "computer", "AO02": "scanner_buttons"}
COPIE = {"AO01": "drag_and_drop", "AO02": "copy", "AO03": "unknown"}
OUTIL_MODIF = {"SQ001": "Adobe Acrobat", "SQ002": "Adobe Photoshop", "SQ003": "Adobe InDesign", "SQ004": "Microsoft Word",
               "SQ005": "Foxit", "SQ006": "Nitro PDF", "SQ007": "PDF-XChange", "SQ008": "Preview (macOS)", "SQ009": "Ghostscript",
               "SQ010": "iLovePDF", "SQ011": "Smallpdf", "SQ012": "Sejda", "SQ013": "Python library", "SQ014": "LaTeX",
               "SQ015": "AI tool", "SQ016": "Unknown"}
CONTENU_NUM = {"SQ001": "typed_text", "SQ003": "handwritten_text", "SQ002": "images", "SQ004": "handwritten_sign",
               "SQ005": "scanned_sign", "SQ006": "certificate_sign", "SQ009": "hyperlinks"}          # G03Q19
CONTENU_SCAN = {"SQ001": "typed_text", "SQ002": "images", "SQ003": "handwritten_text", "SQ004": "handwritten_sign",
                "SQ005": "scanned_sign", "SQ006": "certificate_sign", "SQ007": "hyperlinks"}        # G04Q20
CARACT = {"SQ001": "password_protected", "SQ002": "ocr_processed", "SQ003": "compressed", "SQ004": "hybrid",
          "SQ005": "contains_javascript", "SQ006": "characteristics_unknown"}                         # G03Q37
META = {"SQ001": "metadata_deleted", "SQ002": "metadata_added", "SQ003": "metadata_unknown"}          # G03Q36
NATURE = {"SQ001": "typed_text", "SQ002": "images", "SQ003": "handwritten_text", "SQ004": "handwritten_sign",
          "SQ005": "scanned_sign", "SQ006": "certificate_sign", "SQ007": "hyperlinks", "SQ008": "metadata", "SQ009": "pages"}
# G08Q49…57 : élément modifié + actions (dans l'ordre des sous-questions du questionnaire)
ACTIONS = {
    "G08Q49": ("typed_text", ["addition", "modification", "deletion", "font_style_change", "repositioning", "copy_paste"]),
    "G08Q50": ("image", ["addition", "modification", "deletion", "cropping", "replacement", "resizing", "rotation"]),
    "G08Q51": ("handwritten_text", ["addition", "modification", "deletion", "masking", "repositioning"]),
    "G08Q52": ("handwritten_sign", ["addition", "modification", "deletion", "replacement", "repositioning", "duplication"]),
    "G08Q53": ("scanned_sign", ["addition", "modification", "deletion", "replacement", "repositioning", "duplication"]),
    "G08Q54": ("certificate_sign", ["addition", "modification", "deletion", "replacement"]),
    "G08Q55": ("hyperlink", ["addition", "modification", "deletion", "replacement"]),
    "G08Q56": ("metadata", ["addition", "modification", "deletion", "creator_changed", "producer_changed", "dates_changed",
                            "title_author_subject_changed"]),
    "G08Q57": ("page", ["addition", "modification", "deletion", "reordering", "rotation", "merging", "splitting"]),
}


def oui(v):
    return 1 if str(v or "").strip().upper() in ("Y", "OUI", "1", "TRUE") else 0


def txt(v):
    s = str(v).strip() if v is not None else ""
    return s or None


def entier(v):
    try:
        return int(float(re.sub(r"[\s'’\u202f\u00a0]", "", str(v)))) if v not in (None, "") else None
    except ValueError:
        return None


def date_iso(v):
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.date().isoformat() if isinstance(v, datetime.datetime) else v.isoformat()
    t = txt(v)
    return t[:10] if t and re.match(r"\d{4}-\d{2}-\d{2}", t) else t


def feuille(wb, nom):
    ws = wb[nom]
    h = [c.value for c in ws[1]]
    for r in ws.iter_rows(min_row=3, values_only=True):
        if r[0]:
            yield dict(zip(h, r))


def modeles_contenu(wb):
    """Onglet « Modèles de contenu » : éléments de texte [G04Q61] et leurs caractéristiques [G04Q62]."""
    ws = wb["Modèles de contenu"]
    h = [c.value for c in ws[1]]
    out, courant = {}, None
    for r in ws.iter_rows(min_row=2, values_only=True):
        d = dict(zip(h, r))
        if d.get("Modèle"):
            courant = str(d["Modèle"]).strip()
        if courant and d.get("Élément de texte (G04Q61)"):
            out.setdefault(courant, []).append(dict(
                element_type="text", text_value=txt(d.get("Élément de texte (G04Q61)")), font_style=txt(d.get("Police (G04Q62)")),
                font_size=txt(d.get("Taille")), font_color=txt(d.get("Couleur")), vectorial=txt(d.get("Style (gras, italique…)"))))
    return out


# ------------------------------------------------------------ lecture d'un export VV de LimeSurvey
VIDE = {"", "{question_not_shown}", "N/A"}

# codes de la question SAVEMODE -> valeurs enregistrées dans la base
MODE_ENREG = {"INCR": "incremental", "FULL": "full_rewrite", "SAVE": "save_mode_unknown",
              "SAVEA": "save_as_mode_unknown", "UNKN": "unknown"}

def mode_enreg(code, autre):
    """Traduit la réponse SAVEMODE ; « -oth- » renvoie le texte libre de SAVEMODE_other."""
    code = txt(code)
    if code == "-oth-":
        return f"other: {txt(autre)}" if txt(autre) else "other"
    return MODE_ENREG.get(code, code)

def fichiers_deposes(valeur):
    """Fiche JSON d'une question de dépôt -> liste de (nom d'origine, nom sur le serveur LimeSurvey)."""
    if not valeur:
        return []
    try:
        return [(f.get("name"), f"{f.get('filename')}.{f.get('ext')}") for f in json.loads(valeur)]
    except Exception:
        return []


def chercher_image(nom, nom_serveur):
    """Cherche l'image dans base/fichiers/images/ (sous son nom serveur ou son nom d'origine)."""
    for n in (nom_serveur, nom):
        if n and (IMAGES / n).exists():
            return str((IMAGES / n).relative_to(ICI))
    return None

def lire_vv(fichiers):
    """Export VV : ligne 1 = libellés, ligne 2 = codes des questions, puis 1 ligne par réponse."""
    lignes, ignores = [], []
    for f in fichiers:
        rows = list(csv.reader(open(f, encoding="utf-8-sig", newline=""), delimiter="\t"))
        codes = rows[1]
        for k, r in enumerate(rows[2:], start=1):
            d = {c: (None if v.strip() in VIDE else v.replace("{lbrace}", "{").replace("{rbrace}", "}")) for c, v in zip(codes, r)}
            rid = f"R{d.get('id') or k} ({Path(f).name})"
            if not d.get("submitdate"):      # réponse non terminée (questionnaire pas envoyé)
                ignores.append(f"{rid} : réponse non terminée (pas de date d'envoi) → ignorée"); continue
            if d.get("G01Q05") not in ("AO01", "AO02"):
                ignores.append(f"{rid} : ni original ni modifié (G01Q05 vide) → ignorée"); continue
            d["ID"] = rid
            d["Statut"] = "Fait"
            code = d.get("SAVEMODE")
            d["Mode d'enregistrement"] = (f"other: {d.get('SAVEMODE_other')}" if code == "-oth-"
                                          else MODE_ENREG.get(code)) 
            if d.get("G01Q52"):                  # fichier déposé : JSON [{"name": …, "filename": …}]
                try:
                    up = json.loads(d["G01Q52"])
                    d["G01Q52_nom"] = up[0].get("name") or up[0].get("filename")
                except Exception:
                    pass
            d["G05Q28_fichiers"] = fichiers_deposes(d.get("G05Q28"))    
            lignes.append(d)
    return lignes, ignores


def details_questionnaire(r):
    """Éléments de texte saisis dans le questionnaire : G04Q61_SQ001…010 + G04Q62_SQxxx_SQ001…004."""
    out = []
    for i in range(1, 11):
        t = txt(r.get(f"G04Q61_SQ{i:03d}"))
        if t:
            g = lambda j: txt(r.get(f"G04Q62_SQ{i:03d}_SQ{j:03d}"))
            out.append(dict(element_type="text", text_value=t, font_style=g(1), font_size=g(2), font_color=g(3), vectorial=g(4)))
    return out


# ------------------------------------------------------------ caractéristiques observables (facultatif)
def mesurer(chemin):
    import pymupdf
    raw = chemin.read_bytes()
    d = pymupdf.open(chemin)
    m = d.metadata or {}
    polices = sorted({f[3] for p in d for f in p.get_fonts()}) if not d.needs_pass else []
    return dict(pdf_version=re.match(rb"%PDF-(\d\.\d)", raw).group(1).decode() if raw.startswith(b"%PDF-") else None,
                producer=txt(m.get("producer")), creator=txt(m.get("creator")), creation_date=txt(m.get("creationDate")),
                mod_date=txt(m.get("modDate")), eof_count=raw.count(b"%%EOF"), has_xmp=int(bool(d.get_xml_metadata())) if not d.needs_pass else None,
                encrypted=int(d.is_encrypted), fonts=json.dumps(polices, ensure_ascii=False),
                image_count=sum(len(p.get_images()) for p in d) if not d.needs_pass else None,
                annotation_count=sum(len(list(p.annots())) for p in d) if not d.needs_pass else None,
                tool_used=f"PyMuPDF {pymupdf.__version__}", extracted_at=datetime.datetime.now().isoformat(timespec="seconds"))


def chercher_pdf(nom):
    for d in (FICHIERS / "originaux", FICHIERS / "modifies",
              BASE / "02_originaux" / "PDF originaux", BASE / "partage" / "PDF originaux Windows", BASE / "04_modifies"):
        if (d / nom).exists():
            return d / nom
    return None

def ranger_dans_la_base(chemin, statut):
    """Copie le PDF dans base/fichiers/originaux ou base/fichiers/modifies et renvoie le chemin de la copie."""
    dossier = FICHIERS / ("originaux" if statut == "original" else "modifies")
    dossier.mkdir(parents=True, exist_ok=True)
    copie = dossier / chemin.name
    if not copie.exists() or copie.read_bytes() != chemin.read_bytes():
        shutil.copy2(chemin, copie)
    return copie

# ------------------------------------------------------------ construction des enregistrements
def construire(tous, avec_mesures, vv=None):
    if vv:   # réponses réelles du questionnaire
        reponses, ignores = lire_vv(vv)
        originaux = [r for r in reponses if r.get("G01Q05") == "AO01"]
        modifs = [r for r in reponses if r.get("G01Q05") == "AO02"]
        modeles, statuts = {}, {"Fait"}
    else:    # plan Excel du mémoire
        from openpyxl import load_workbook
        wb = load_workbook(PLAN, data_only=True)
        modeles = modeles_contenu(wb)
        originaux, modifs = list(feuille(wb, "Originaux")), list(feuille(wb, "Modifications"))
        statuts = {"Fait", "En cours"} if tous else {"Fait"}
    docs, problemes, vus = [], (ignores if vv else []), {}

    def base(r, statut):
        h = txt(r.get("G01Q08"))
        if not h or not re.fullmatch(r"[0-9a-f]{64}", h):
            problemes.append(f"{r['ID']} : hash absent ou invalide"); return None
        if h in vus:   # même fichier déjà présent (ex. modification sans effet = copie exacte de l'original)
            problemes.append(f"{r['ID']} : même hash que {vus[h]} → fichier identique, ignoré"); return None
        vus[h] = r["ID"]
        chemin = chercher_pdf(txt(r.get("G01Q12")) or "")
        if chemin and hashlib.sha256(chemin.read_bytes()).hexdigest() != h:
            problemes.append(f"{r['ID']} : le fichier {chemin.name} ne correspond pas au hash déclaré → pas copié")
            chemin = None
        if chemin:
            chemin = ranger_dans_la_base(chemin, statut)
        doc = dict(id_plan=r["ID"], hash_sha256=h, examiner=txt(r.get("G01Q01")) or "inconnu",
                   entry_date=date_iso(r.get("G01Q02")) or date_iso(r.get("Date de production")),
                   os_used=OS.get(txt(r.get("G01Q10")), "other" if r.get("G01Q10") else None), os_version=txt(r.get("G01Q11")),
                   file_name=txt(r.get("G01Q12")), file_size_bytes=entier(r.get("G01Q13")),
                   num_pages=entier(r.get("G01Q14")), status=statut,
                   file_path=str(chemin.relative_to(ICI)) if chemin else txt(r.get("G01Q52_nom")), comments=txt(r.get("G18Q60")))
        if avec_mesures and chemin:
            try:
                doc["observed_features"] = mesurer(chemin)
            except Exception as e:
                problemes.append(f"{r['ID']} : mesure impossible ({e})")
        return doc

    # --- originaux
    for r in originaux:
        if r.get("Statut") not in statuts:
            continue
        doc = base(r, "original")
        if not doc:
            continue
        cat = next((v for k, v in CATEGORIE.items() if oui(r.get(f"G02Q15_{k}"))), None)
        ctype = CREATION.get(txt(r.get("G02Q18")))
        o = dict(category=cat, purpose=txt(r.get("G02Q16")), creation_type=ctype)
        if ctype == "digital":
            outils = [v for k, v in OUTIL_CREATION.items() if oui(r.get(f"G03Q30_{k}"))] + ([txt(r["G03Q30_other"])] if txt(r.get("G03Q30_other")) else [])
            dc = dict(software=" + ".join(outils) or "unknown", software_version=txt(r.get("G03Q32")),
                      environment=ENVIRONNEMENT.get(txt(r.get("G03Q31"))))
            dc.update({v: oui(r.get(f"G03Q37_{k}")) for k, v in CARACT.items()})
            dc.update({v: oui(r.get(f"G03Q36_{k}")) for k, v in META.items()})
            o["digitally_created"] = dc
            flags = {v: oui(r.get(f"G03Q19_{k}")) for k, v in CONTENU_NUM.items()}
        else:
            o["scanned"] = dict(scanner_brand=txt(r.get("G06Q33_SQ002")), scanner_model=txt(r.get("G06Q33_SQ001")),
                                scan_parameters=txt(r.get("G06Q34")), scan_mode=SCAN_MODE.get(txt(r.get("G06Q35"))))
            flags = {v: oui(r.get(f"G04Q20_{k}")) for k, v in CONTENU_SCAN.items()}
            # un scan déclare parfois son contenu dans G03Q19 : on combine
            for k, v in CONTENU_NUM.items():
                flags[v] = flags[v] or oui(r.get(f"G03Q19_{k}"))
        details = details_questionnaire(r)          # saisis dans le questionnaire
        m = re.search(r"Modèle\s+(\w+)", str(r.get("G04Q61/62") or ""))
        if not details and m and m.group(1) in modeles:   # Excel : renvoi vers l'onglet « Modèles de contenu »
            details += modeles[m.group(1)]
        deposees = r.get("G05Q28_fichiers", [])
        if flags.get("images") and (r.get("G05Q27") or r.get("G06Q58") or r.get("G05Q29") or deposees):
            for nom, nom_serveur in (deposees or [(None, None)]):
                chemin_image = chercher_image(nom, nom_serveur) if nom else None
                if nom and not chemin_image:
                    problemes.append(f"{r['ID']} : image déposée {nom} introuvable dans base/fichiers/images/")
                details.append(dict(element_type="image",
                                    cropped=oui(r.get("G05Q27")) if r.get("G05Q27") else None,
                                    copy_or_drag=COPIE.get(txt(r.get("G05Q29"))),
                                    upload_image=chemin_image or nom,
                                    image_source=txt(r.get("G06Q58"))))
        o["content"] = dict(flags, details=details)
        doc["original"] = o
        docs.append(doc)

    hashes_originaux = {d["hash_sha256"] for d in docs}
    hashes_modifies = {txt(r.get("G01Q08")) for r in modifs}
    # --- modifications
    for r in modifs:
        if r.get("Statut") not in statuts:
            continue
        doc = base(r, "modified")
        if not doc:
            continue
        oh = txt(r.get("G05Q20"))
        if oh not in hashes_originaux and oh in hashes_modifies:
            problemes.append(f"{r['ID']} : modifie un fichier DÉJÀ MODIFIÉ (hash {oh[:12]}…) → chaîne de modifications, non prévue par le schéma → ignoré"); continue
        if oh not in hashes_originaux:
            problemes.append(f"{r['ID']} : l'original (hash {str(oh)[:12]}…) n'est pas dans la base → ignoré"); continue
        outils = [OUTIL_MODIF[k] for k in OUTIL_MODIF if oui(r.get(f"G07Q43_{k}"))]
        if txt(r.get("G07Q43_other")):
            outils.append(txt(r["G07Q43_other"]))
        versions = [txt(r.get(f"G07Q44_SQ{i:03d}")) for i in range(1, 11)]
        tools = [dict(software=o, software_version=versions[i] if i < len(versions) else None) for i, o in enumerate(outils)]
        nature = {v: oui(r.get(f"G07Q48_{k}")) for k, v in NATURE.items()}
        nature["other"] = 1 if txt(r.get("G07Q48_other")) else 0
        nature["other_text"] = txt(r.get("G07Q48_other"))
        details = []
        for q, (elem, actions) in ACTIONS.items():
            for i, a in enumerate(actions, start=1):
                if oui(r.get(f"{q}_SQ{i:03d}")):
                    details.append(dict(element_type=elem, action_type=a, comment=txt(r.get(f"{q}_SQ{i:03d}comment"))))
            if txt(r.get(f"{q}_other")):
                details.append(dict(element_type=elem, action_type="other", comment=txt(r.get(f"{q}_othercomment")) or txt(r.get(f"{q}_other"))))
        if not details and txt(r.get("G17Q58")):
            details.append(dict(element_type="other", action_type="other", comment=txt(r.get("G17Q58"))))
        doc["modified"] = dict(original_hash=oh, save_method=mode_enreg(r.get("SAVEMODE"), r.get("SAVEMODE_other")) or txt(r.get("Mode d'enregistrement")), description_other=txt(r.get("G17Q58")),
                               tools=tools, nature_of_modification=dict(nature, details=details))
        docs.append(doc)
    return docs, problemes


# ------------------------------------------------------------ écriture SQLite
def ecrire_sqlite(docs, chemin):
    if chemin.exists():
        chemin.unlink()
    db = sqlite3.connect(chemin)
    db.executescript((SCHEMAS / "schema.sql").read_text(encoding="utf-8"))
    ex = {}
    for d in docs:
        if d["examiner"] not in ex:
            ex[d["examiner"]] = db.execute("INSERT INTO examiner(contributor_name) VALUES (?)", (d["examiner"],)).lastrowid
        db.execute("""INSERT INTO pdf_file VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                   (d["hash_sha256"], ex[d["examiner"]], d["entry_date"], d["os_used"], d["os_version"], d["file_name"],
                    d["file_size_bytes"], d["num_pages"], d["status"], d["file_path"], d["comments"]))
        if "observed_features" in d:
            f = d["observed_features"]
            db.execute(f"INSERT INTO observed_features(hash_sha256,{','.join(f)}) VALUES (?{',?' * len(f)})", (d["hash_sha256"], *f.values()))
        if d["status"] == "original":
            o = d["original"]
            db.execute("INSERT INTO original VALUES (?,?,?,?)", (d["hash_sha256"], o["category"], o["purpose"], o["creation_type"]))
            if "digitally_created" in o:
                dc = o["digitally_created"]
                db.execute(f"INSERT INTO digitally_created(original_hash,{','.join(dc)}) VALUES (?{',?' * len(dc)})", (d["hash_sha256"], *dc.values()))
            if "scanned" in o:
                s = o["scanned"]
                db.execute("INSERT INTO scanned VALUES (?,?,?,?,?)", (d["hash_sha256"], *s.values()))
            c = {k: v for k, v in o["content"].items() if k != "details"}
            cid = db.execute(f"INSERT INTO content(original_hash,{','.join(c)}) VALUES (?{',?' * len(c)})", (d["hash_sha256"], *c.values())).lastrowid
            for det in o["content"]["details"]:
                db.execute(f"INSERT INTO content_detail(content_id,{','.join(det)}) VALUES (?{',?' * len(det)})", (cid, *det.values()))
    for d in docs:   # les modifiés après tous les originaux (clé étrangère)
        if d["status"] != "modified":
            continue
        m = d["modified"]
        db.execute("INSERT INTO modified VALUES (?,?,?,?)", (d["hash_sha256"], m["original_hash"], m["save_method"], m["description_other"]))
        for t in m["tools"]:
            db.execute("INSERT INTO modification_tool(modified_hash,software,software_version) VALUES (?,?,?)",
                       (d["hash_sha256"], t["software"], t["software_version"]))
        n = {k: v for k, v in m["nature_of_modification"].items() if k != "details"}
        nid = db.execute(f"INSERT INTO nature_of_modification(modified_hash,{','.join(n)}) VALUES (?{',?' * len(n)})",
                         (d["hash_sha256"], *n.values())).lastrowid
        for det in m["nature_of_modification"]["details"]:
            db.execute("INSERT INTO modification_detail(nature_mod_id,element_type,action_type,comment) VALUES (?,?,?,?)",
                       (nid, det["element_type"], det["action_type"], det["comment"]))
    db.commit()
    return db


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tous", action="store_true"); ap.add_argument("--mesures", action="store_true")
    ap.add_argument("--vv", nargs="+", metavar="EXPORT_VV", help="export(s) VV des réponses LimeSurvey")
    a = ap.parse_args()
    SORTIE.mkdir(exist_ok=True)
    docs, problemes = construire(a.tous, a.mesures, a.vv)
    corpus = dict(schema="corpus-pdf-forensique", schema_version="0.1", generated_at=datetime.datetime.now().isoformat(timespec="seconds"),
                  source=", ".join(Path(f).name for f in a.vv) if a.vv else PLAN.name, questionnaire="LimeSurvey 757795", hash_algorithm="SHA-256",
                  examiners=sorted({d["examiner"] for d in docs}), documents=docs)
    (SORTIE / "corpus.json").write_text(json.dumps(corpus, ensure_ascii=False, indent=2), encoding="utf-8")
    db = ecrire_sqlite(docs, SORTIE / "corpus.sqlite")
    n = lambda t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
    print(f"{n('original')} originaux, {n('modified')} modifiés, {n('modification_detail')} actions de modification, "
          f"{n('modification_tool')} outils → {SORTIE/'corpus.sqlite'} + corpus.json")
    for p in problemes:
        print("  ⚠", p)


if __name__ == "__main__":
    main()
