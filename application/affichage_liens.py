import streamlit as st

from donnees import modifications_de
from affichage_fiche import ELEMENT, ACTION


def resume_modification(m):
    """Une ligne qui résume une modification : outil(s) + ce qui a été fait."""
    outils = " + ".join(t["software"] for t in m["modified"]["tools"])
    actions = ", ".join(f"{ELEMENT[d['element_type']]} – {ACTION[d['action_type']]}"
                        for d in m["modified"]["nature_of_modification"]["details"])
    return outils, actions


def liste_modifications(modifs, aller_a, doc_actuel=None):
    """Un tableau de modifications, avec un bouton « Ouvrir » par ligne."""
    for m in modifs:
        outils, actions = resume_modification(m)
        c1, c2, c3, c4 = st.columns([2, 2, 4, 1])
        c1.write(f"**{m['file_name']}**")
        c2.write(outils)
        c3.write(actions)
        if doc_actuel is not None and m["hash_sha256"] == doc_actuel["hash_sha256"]:
            c4.write("*(ce fichier)*")
        else:
            c4.button("Ouvrir", key=f"ouvrir_{m['hash_sha256']}", on_click=aller_a, args=(m,))


def afficher_liens(doc, docs, docs_par_hash, aller_a):
    st.subheader("Liens avec les autres fichiers")

    if doc["status"] == "original":
        modifs = modifications_de(doc["hash_sha256"], docs)
        if not modifs:
            st.info("Aucune version modifiée de cet original dans le corpus.")
            return
        st.write(f"Cet original a **{len(modifs)}** version(s) modifiée(s) :")
        liste_modifications(modifs, aller_a)

    else:
        original = docs_par_hash.get(doc["modified"]["original_hash"])
        if original is None:
            st.warning("L'original de ce fichier n'est pas dans le corpus.")
            return
        c1, c2 = st.columns([3, 1])
        c1.write(f"Modifié à partir de l'original **{original['file_name']}**")
        c2.button("Ouvrir l'original", on_click=aller_a, args=(original,))

        freres = modifications_de(original["hash_sha256"], docs)
        st.write(f"Toutes les versions modifiées de cet original ({len(freres)}) :")
        liste_modifications(freres, aller_a, doc_actuel=doc)