import streamlit as st

# 1. Traductions de la base à du texte lisible

CREATION = {"digital": "Créé numériquement", "scanned": "Scanné"}

CATEGORIE = {"contract": "Contrat", "bank_document": "Document bancaire", "invoice": "Facture",
             "official_letter": "Lettre officielle", "report": "Rapport", "form": "Formulaire",
             "identity_document": "Document d'identité"}

ENVIRONNEMENT = {"desktop": "application de bureau", "web": "application web", "mobile": "application mobile"}

CONTENU = {"typed_text": "Texte tapé", "images": "Images", "handwritten_text": "Texte manuscrit",
           "handwritten_sign": "Signature manuscrite", "scanned_sign": "Signature scannée",
           "certificate_sign": "Signature numérique", "hyperlinks": "Liens"}

CARACTERISTIQUES = {"password_protected": "Protégé par mot de passe", "ocr_processed": "OCR",
                    "compressed": "Compressé", "hybrid": "Hybride", "contains_javascript": "JavaScript",
                    "metadata_deleted": "Métadonnées supprimées", "metadata_added": "Métadonnées ajoutées", 
                    "metadata_unknown": "Métadonnées : inconnu"}

ELEMENT = {"typed_text": "Texte tapé", "image": "Image", "handwritten_text": "Texte manuscrit",
           "handwritten_sign": "Signature manuscrite", "scanned_sign": "Signature scannée",
           "certificate_sign": "Signature numérique", "hyperlink": "Lien", "metadata": "Métadonnées",
           "page": "Pages", "other": "Autre"}

ACTION = {"addition": "ajout", "modification": "modification", "deletion": "suppression",
          "font_style_change": "changement de police", "repositioning": "déplacement",
          "copy_paste": "copier-coller", "cropping": "rognage", "replacement": "remplacement",
          "resizing": "redimensionnement", "rotation": "rotation", "masking": "masquage",
          "duplication": "duplication", "creator_changed": "Creator changé", "producer_changed": "Producer changé",
          "dates_changed": "dates changées", "title_author_subject_changed": "titre/auteur/sujet changés",
          "reordering": "réordonnancement", "merging": "fusion", "splitting": "division", "other": "autre"}

NATURE = {"typed_text": "Texte tapé", "images": "Images", "handwritten_text": "Texte manuscrit",
          "handwritten_sign": "Signature manuscrite", "scanned_sign": "Signature scannée",
          "certificate_sign": "Signature numérique", "hyperlinks": "Liens", "metadata": "Métadonnées",
          "pages": "Pages", "other": "Autre"}

SCAN_MODE = {"computer": "lancé depuis l'ordinateur", "scanner_buttons": "lancé avec les boutons du scanner"}

COPIE = {"drag_and_drop": "glissée-déposée", "copy": "copiée-collée", "unknown": "inconnu"}

def champ(nom, valeur):
    """Affiche « nom : valeur », avec le nom en gras."""
    st.markdown(f"**{nom} :** {valeur}")
# 2. Outils

def date_pdf(texte): 
    """Change la date en date lisible"""
    if not texte or len(texte) < 10:
        return "—"
    t = texte.replace("D:", "")
    date = f"{t[6:8]}.{t[4:6]}.{t[0:4]}"
    if len(t) >= 12:
        date += f" {t[8:10]}:{t[10:12]}"
    return date

def etiquettes(dico_valeurs, traductions):
    """Les cases cochées (1) sont écrites comme des étiquettes"""
    actives = [traductions[cle] for cle, valeur in dico_valeurs.items() if cle in traductions and valeur == 1]
    if not actives:
        return "aucun"
    return " ".join(f"`{a}`" for a in actives)


# 3. Blocs de la fiche
def identification(doc):
    """Partie commune à tous les fichiers (section A du questionnaire)."""
    champ("Nom du fichier", doc["file_name"])
    champ("Saisi par", doc["examiner"])
    champ("Date de saisie", doc["entry_date"])
    champ("Système", f"{doc['os_used'] or '?'} {doc['os_version'] or ''}")
    champ("Taille", f"{doc['file_size_bytes']:,} octets".replace(",", " "))
    champ("Pages", doc["num_pages"])
    champ("Emplacement", f"`{doc['file_path']}`" if doc.get("file_path") else "non trouvé")

def carte_identite(doc):
    if doc["status"] == "original":
        o = doc["original"]
        texte = CATEGORIE.get(o["category"], "Document")
        if o["creation_type"] == "digital":
            dc = o["digitally_created"]
            texte += f" · {dc['software']} {dc['software_version'] or ''}"
        else:
            texte += " · scanné"
    else:
        outils = " + ".join(t["software"] for t in doc["modified"]["tools"])
        texte = f"Version modifiée · {outils}"
    texte += f" · {doc['os_used'] or '?'} · {doc['num_pages']} page(s) · {round(doc['file_size_bytes'] / 1000)} ko"
    st.info(texte)


def declare_original(o):
    champ("Type", CATEGORIE.get(o["category"], "non précisé"))
    champ("But du document", o["purpose"] or "—")
    champ("Création", CREATION[o["creation_type"]])
    if o["creation_type"] == "digital":
        dc = o["digitally_created"]
        champ("Logiciel", f"{dc['software']} {dc['software_version'] or ''} "
                          f"({ENVIRONNEMENT.get(dc['environment'], '?')})")
        champ("Caractéristiques", etiquettes(dc, CARACTERISTIQUES))
    else:
        sc = o["scanned"]
        champ("Scanner", f"{sc['scanner_brand'] or '?'} {sc['scanner_model'] or ''}")
        champ("Paramètres du scan", sc["scan_parameters"] or "—")
        champ("Mode de numérisation", SCAN_MODE.get(sc["scan_mode"], "—"))
    champ("Contenu", etiquettes(o["content"], CONTENU))
    textes = [d for d in o["content"]["details"] if d["element_type"] == "text"]
    if textes:
        with st.expander(f"Éléments de texte ({len(textes)})"):
            st.caption("Chaque élément de texte du document, avec la police déclarée.")
            st.dataframe([{"Texte": d["text_value"], "Police": d["font_style"], "Taille": d["font_size"],
                           "Couleur": d["font_color"], "Style": d["vectorial"]} for d in textes],
                         hide_index=True)
    images = [d for d in o["content"]["details"] if d["element_type"] == "image"]
    for d in images:
        champ("Image", f"rognée : {'oui' if d['cropped'] else 'non' if d['cropped'] == 0 else '?'} · "
                       f"{COPIE.get(d['copy_or_drag'], '?')} · source : {d['image_source'] or '?'}")


def declare_modifie(m, docs_par_hash):
    orig = docs_par_hash.get(m["original_hash"])
    champ("Original", orig["file_name"] if orig else "inconnu")
    st.caption(f"SHA-256 de l'original : {m['original_hash']}")
    nature = m["nature_of_modification"]
    champ("Nature", etiquettes(nature, NATURE))
    if nature["other_text"]:
        champ("Autre (précisé)", nature["other_text"])
    st.markdown("**Ce qui a été modifié :**")
    for d in m["nature_of_modification"]["details"]:
        ligne = f"- {ELEMENT[d['element_type']]} – {ACTION[d['action_type']]}"
        if d["comment"]:
            ligne += f" : {d['comment']}"
        st.markdown(ligne)
    st.markdown("**Outil(s) :**")
    for t in m["tools"]:
        st.markdown(f"- {t['software']} ({t['software_version'] or 'version inconnue'})")
    if m["save_method"]:
        champ("Enregistrement", m["save_method"])
    if m["description_other"]:
        champ("Description", m["description_other"])

def mesure(f):
    st.write("**Producer :**", f["producer"] or "—")
    st.write("**Creator :**", f["creator"] or "—")
    st.write("**Créé le :**", date_pdf(f["creation_date"]), " · **modifié le :**", date_pdf(f["mod_date"]))
    st.write("**Version PDF :**", f["pdf_version"])
    n = f["eof_count"]
    st.write("**Nombre de %%EOF :**", n,
             "→ enregistré en une fois" if n == 1 else f"→ {n - 1} enregistrement(s) incrémental(aux) ajouté(s)")
    st.write("**Images :**", f["image_count"], " · **annotations :**", f["annotation_count"])
    if f["encrypted"]:
        st.warning("Fichier chiffré")
    with st.expander("Polices"):
        st.write(f["fonts"])
    st.caption(f"Mesuré avec {f['tool_used']} le {f['extracted_at'][:10]}")


# 4. Fonction appelée par interface.py

def afficher_fiche(doc, docs_par_hash):
    carte_identite(doc)

    st.markdown("#### Déclaré (questionnaire)")
    identification(doc)
    if doc["status"] == "original":
        declare_original(doc["original"])
    else:
        declare_modifie(doc["modified"], docs_par_hash)
    if doc.get("comments"):
        with st.expander("Commentaire"):
            st.write(doc["comments"])

    st.markdown("#### Mesuré (dans le fichier)")
    if "observed_features" in doc:
        mesure(doc["observed_features"])
    else:
        st.caption("Pas de mesures : relance exporter_bdd.py avec --mesures.")

    with st.expander("Toutes les données de la base (JSON)"):
        st.caption("Exactement ce qui est enregistré dans corpus.json pour ce fichier.")
        st.json(doc)
