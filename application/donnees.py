import json
from pathlib import Path

CODE = Path(__file__).parent 
BDD = CODE.parent           


def charger():
    """Lit corpus.json et renvoie la liste des documents."""
    texte = (BDD / "base" / "corpus.json").read_text(encoding="utf-8")
    return json.loads(texte)["documents"]


def index_par_hash(docs):
    """Dictionnaire hash -> document, pour retrouver un document par son hash."""
    return {d["hash_sha256"]: d for d in docs}


def chemin_du_fichier(doc):
    """Chemin complet du PDF sur le disque, ou None s'il n'existe pas."""
    if not doc.get("file_path"):
        return None
    chemin = BDD / doc["file_path"]
    return chemin if chemin.exists() else None

def modifications_de(hash_original, docs):
    """Tous les documents modifiés à partir de l'original dont on donne le hash."""
    return [d for d in docs
            if d["status"] == "modified" and d["modified"]["original_hash"] == hash_original]

def chemin_dans_la_base(chemin_relatif):
    """Chemin complet d'un fichier de la base (image déposée…), ou None s'il n'existe pas."""
    if not chemin_relatif:
        return None
    chemin = BDD / chemin_relatif
    return chemin if chemin.exists() else None