import pymupdf
import streamlit as st

from donnees import chemin_du_fichier


def afficher_pdf(doc):
    st.subheader("Le fichier")

    chemin = chemin_du_fichier(doc)
    if chemin is None:
        st.warning(f"Fichier introuvable : {doc.get('file_path') or 'aucun chemin enregistré'}")
        return

    pdf = pymupdf.open(chemin)
    if pdf.needs_pass:
        st.info("Ce PDF est protégé par un mot de passe : aperçu impossible.")
    else:
        numero = st.number_input("Page", min_value=1, max_value=len(pdf), value=1)
        page = pdf[numero - 1]
        image = page.get_pixmap(dpi=110)
        st.image(image.tobytes("png"), width="stretch")

    st.download_button("Télécharger le PDF", data=chemin.read_bytes(),
                       file_name=doc["file_name"], mime="application/pdf")