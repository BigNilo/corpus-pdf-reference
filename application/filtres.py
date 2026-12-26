def original_de(d, docs_par_hash):
    """Pour un original : lui-même. Pour un modifié : son original (ou None)."""
    if d["status"] == "original":
        return d
    return docs_par_hash.get(d["modified"]["original_hash"])


def categorie(d, docs_par_hash):
    o = original_de(d, docs_par_hash)
    return o["original"]["category"] if o else None


def type_creation(d, docs_par_hash):
    o = original_de(d, docs_par_hash)
    return o["original"]["creation_type"] if o else None


def outil_creation(d, docs_par_hash):
    o = original_de(d, docs_par_hash)
    if o and o["original"]["creation_type"] == "digital":
        return o["original"]["digitally_created"]["software"]
    return None


def outils_modification(d):
    if d["status"] != "modified":
        return []
    return [t["software"] for t in d["modified"]["tools"]]


def elements_modifies(d):
    if d["status"] != "modified":
        return []
    return [x["element_type"] for x in d["modified"]["nature_of_modification"]["details"]]


def valeurs_possibles(docs, docs_par_hash):
    """Toutes les valeurs présentes dans le corpus, pour remplir les listes de filtres."""
    categories, outils_crea, outils_mod, elements = set(), set(), set(), set()
    for d in docs:
        categories.add(categorie(d, docs_par_hash))
        outils_crea.add(outil_creation(d, docs_par_hash))
        outils_mod.update(outils_modification(d))
        elements.update(elements_modifies(d))
    return {
        "categories": sorted(categories - {None}),
        "outils_creation": sorted(outils_crea - {None}),
        "outils_modification": sorted(outils_mod),
        "elements": sorted(elements),
    }


def filtrer(docs, docs_par_hash, statuts, categories, creations, outils_crea, outils_mod, elements, recherche):
    """Garde les documents qui respectent TOUS les filtres. Un filtre vide = pas de filtre."""
    resultat = []
    for d in docs:
        if statuts and d["status"] not in statuts:
            continue
        if categories and categorie(d, docs_par_hash) not in categories:
            continue
        if creations and type_creation(d, docs_par_hash) not in creations:
            continue
        if outils_crea and outil_creation(d, docs_par_hash) not in outils_crea:
            continue
        if outils_mod and not set(outils_modification(d)) & set(outils_mod):
            continue
        if elements and not set(elements_modifies(d)) & set(elements):
            continue
        if recherche and recherche.lower() not in d["file_name"].lower() \
                and not d["hash_sha256"].startswith(recherche.lower()):
            continue
        resultat.append(d)
    return resultat