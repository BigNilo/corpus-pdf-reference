import pymupdf
import streamlit as st

from donnees import chemin_du_fichier, chemin_dans_la_base


def images_deposees(doc, docs_par_hash):
    """Les images d'origine déclarées pour ce document (pour un modifié : celles de son original)."""
    if doc["status"] == "original":
        original = doc
    else:
        original = docs_par_hash.get(doc["modified"]["original_hash"])
    if original is None:
        return []
    details = original["original"]["content"]["details"]
    return [d for d in details if d["element_type"] == "image" and d.get("upload_image")]


@st.cache_data
def images_du_pdf(chemin):
    """Toutes les images incorporées dans le PDF, une seule fois chacune."""
    pdf = pymupdf.open(chemin)
    if pdf.needs_pass:
        return None
    images, vues = [], set()
    for page in pdf:
        for img in page.get_images(full=True):
            xref = img[0]
            if xref in vues:
                continue
            vues.add(xref)
            info = pdf.extract_image(xref)
            images.append({"page": page.number + 1, "octets": info["image"], "format": info["ext"],
                           "largeur": info["width"], "hauteur": info["height"]})
    return images


def afficher_images(doc, docs_par_hash):
    st.markdown("#### Images")

    # --- 1. Image d'origine, déposée dans le questionnaire -------------
    st.markdown("**Image d'origine** (déposée dans le questionnaire)")
    deposees = images_deposees(doc, docs_par_hash)
    if not deposees:
        st.caption("Aucune image d'origine déposée.")
    for d in deposees:
        chemin = chemin_dans_la_base(d["upload_image"])
        if chemin is None:
            st.warning(f"Image déposée introuvable : {d['upload_image']}")
        else:
            st.image(str(chemin), caption=chemin.name, width="stretch")
            st.download_button("Télécharger l'image d'origine",
                               data=chemin.read_bytes(),
                               file_name=chemin.name,
                               key=f"orig_{doc['hash_sha256']}_{chemin.name}")

    # --- 2. Images récupérées dans le PDF ------------------------------
    st.markdown("**Images récupérées dans le PDF**")
    chemin_pdf = chemin_du_fichier(doc)
    if chemin_pdf is None:
        st.caption("Le PDF n'est pas disponible.")
        return
    images = images_du_pdf(str(chemin_pdf))
    if images is None:
        st.caption("PDF protégé par mot de passe : images inaccessibles.")
    elif not images:
        st.caption("Aucune image dans le PDF.")
    else:
        nom_pdf = doc["file_name"].rsplit(".", 1)[0]
        for i, im in enumerate(images, start=1):
            st.image(im["octets"], width="stretch",
                     caption=f"page {im['page']} · {im['largeur']} × {im['hauteur']} pixels · {im['format'].upper()}")
            st.download_button("Télécharger cette image",
                               data=im["octets"],
                               file_name=f"{nom_pdf}_image{i}_p{im['page']}.{im['format']}",
                               key=f"pdf_{doc['hash_sha256']}_{i}")