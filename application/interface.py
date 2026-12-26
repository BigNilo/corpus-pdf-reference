import streamlit as st

import donnees
import filtres
from affichage_fiche import afficher_fiche, CATEGORIE, CREATION, ELEMENT
from affichage_pdf import afficher_pdf
from affichage_liens import afficher_liens
from affichage_images import afficher_images

# --- Réglages de la page -------------------------------------------
st.set_page_config(page_title="Corpus PDF", layout="wide")
st.title("Corpus")
st.write("Consultation des PDF originaux et modifiés, avec leurs caractéristiques.")


# --- Données (mises en cache) --------------------------------------
@st.cache_data
def charger():
    return donnees.charger()


docs = charger()
docs_par_hash = donnees.index_par_hash(docs)

# --- Chiffres ------------------------------------------------------
originaux = [d for d in docs if d["status"] == "original"]
modifies = [d for d in docs if d["status"] == "modified"]
c1, c2, c3 = st.columns(3)
c1.metric("Documents", len(docs))
c2.metric("Originaux", len(originaux))
c3.metric("Modifiés", len(modifies))


# --- Étiquettes et navigation --------------------------------------
def etiquette(d):
    if d["status"] == "original":
        return f"{d['file_name']}  (original)"
    else:
        return f"{d['file_name']}  (modifié)"


def aller_a(d):
    """Appelée par les boutons « Ouvrir » : change le fichier choisi."""
    st.session_state["fichier"] = etiquette(d)
    st.session_state["ouvert_par_bouton"] = etiquette(d)
    st.session_state["navigation"] = st.session_state.get("navigation", 0) + 1


# --- Filtres (barre latérale) -------------------------------------
st.sidebar.header("Filtres")
valeurs = filtres.valeurs_possibles(docs, docs_par_hash)

f_statuts = st.sidebar.multiselect("Statut", ["original", "modified"],
                                   format_func=lambda v: "Original" if v == "original" else "Modifié")
f_categories = st.sidebar.multiselect("Type de document", valeurs["categories"],
                                      format_func=lambda v: CATEGORIE.get(v, v))
f_creations = st.sidebar.multiselect("Création", ["digital", "scanned"],
                                     format_func=lambda v: CREATION[v])
f_outils_crea = st.sidebar.multiselect("Outil de création", valeurs["outils_creation"])
f_outils_mod = st.sidebar.multiselect("Outil de modification", valeurs["outils_modification"])
f_elements = st.sidebar.multiselect("Élément modifié", valeurs["elements"],
                                    format_func=lambda v: ELEMENT.get(v, v))
f_recherche = st.sidebar.text_input("Rechercher (nom ou début du hash)")

visibles = filtres.filtrer(docs, docs_par_hash, f_statuts, f_categories, f_creations,
                           f_outils_crea, f_outils_mod, f_elements, f_recherche)

# --- Choix du fichier parmi les documents filtrés ------------------
st.sidebar.header("Choisir un fichier")
st.sidebar.caption(f"{len(visibles)} fichier(s) sur {len(docs)}")

if not visibles:
    st.warning("Aucun fichier ne correspond aux filtres choisis.")
    st.stop()

par_etiquette = {etiquette(d): d for d in docs}
options = sorted(etiquette(d) for d in visibles)

fichier = st.session_state.get("fichier")

# un fichier ouvert avec un bouton « Ouvrir » reste dans la liste même s'il ne passe pas les filtres
if fichier is not None and fichier == st.session_state.get("ouvert_par_bouton") and fichier not in options:
    options.insert(0, fichier)
# si le fichier retenu n'est plus dans la liste (filtres), on prend le premier
if fichier not in options:
    fichier = options[0]

choix = st.sidebar.selectbox("Fichier", options, index=options.index(fichier),
                             key=f"liste_{st.session_state.get('navigation', 0)}")
st.session_state["fichier"] = choix
if choix != st.session_state.get("ouvert_par_bouton"):     # choisi dans la liste : on oublie le bouton
    st.session_state.pop("ouvert_par_bouton", None)
doc = par_etiquette[choix]

# --- Le fichier et ses caractéristiques ----------------------------
st.divider()
st.header(doc["file_name"])
st.caption(f"SHA-256 : {doc['hash_sha256']}")

gauche, droite = st.columns([3, 2])
with gauche:
    afficher_pdf(doc)
with droite:
    st.subheader("Ses caractéristiques")
    afficher_fiche(doc, docs_par_hash)
    afficher_images(doc, docs_par_hash)

st.divider()
afficher_liens(doc, docs, docs_par_hash, aller_a)