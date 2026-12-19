import pandas as pd
from bs4 import BeautifulSoup
import time
import json
from urllib.parse import urljoin, urlsplit
from collecter_liens import lire_liens, texte, requete_get

LIENS = "donnees/brutes/liens_concours.csv"
SORTIE = "donnees/brutes/concours_bruts.csv"
DELAI = 5
COLONNES = ["concours_id", "code_concours", "url", "source", "type_administration",
            "administration", "intitule", "grade", "nom_poste", "specialite", "diplome",
            "nb_postes", "type_recrutement", "region", "ville", "date_publication",
            "date_limite", "date_concours", "statut", "type_depot", "url_depot",
            "url_arrete", "informations_supplementaires", "documents_joints",
            "autres_informations", "date_collecte", "famille_label", "annotation_status"]

LIBELLES_DETAILS = {
    "administration qui recrute": "administration",
    "date de publication": "date_publication",
    "délai de dépôt des candidatures": "date_limite",
    "date du concours": "date_concours"
}
LIBELLES_DESCRIPTION = {
    "grade": "grade", "nom du poste": "nom_poste",
    "spécialité": "specialite", "spécialités": "specialite",
    "diplôme": "diplome", "diplôme requis": "diplome", "diplômes requis": "diplome",
    "nombre de postes": "nb_postes", "type de recrutement": "type_recrutement",
    "région": "region", "régions": "region", "région d'affectation": "region",
    "ville": "ville", "ville d'affectation": "ville",
    "type de dépôt": "type_depot", "site de dépôt": "url_depot",
    "code du concours": "code_concours",
    "informations supplémentaires": "informations_supplementaires"
}

def normaliser(libelle):
    return libelle.replace("’", "'").strip().rstrip(":").strip().casefold()

def url_http(base, href):
    if not href or href.startswith("#"):
        return ""
    url = urljoin(base, href)
    u = urlsplit(url)
    return url if u.scheme in ("http", "https") and u.hostname and not u.username and not u.password else ""

def extraire_annonce(html, lien):
    soup = BeautifulSoup(html, "html.parser")
    zone = soup.select_one("#read_content")
    if zone is None:
        raise ValueError("Zone principale de la fiche introuvable")
    detail = zone.select_one("div.s-content-box:not(.s-content-result):not(.full)")
    description = zone.select_one("div.s-content-box.full:not(.details-contact)")
    if (detail is None or description is None
            or normaliser(texte(detail.find("h2", recursive=False))) != "détail de l'annonce"
            or normaliser(texte(description.find("h2", recursive=False))) != "description"):
        raise ValueError("Sections de la fiche introuvables")
    identifiant = lien["url"].rsplit("/", 1)[-1]
    ligne = dict.fromkeys(COLONNES, "")
    ligne.update(concours_id=identifiant, url=lien["url"], source="emploi-public.ma",
                 type_administration=lien["type_administration"],
                 intitule=texte(soup.select_one("div.overlay h1")) or lien["intitule"],
                 statut=texte(zone.select_one("nav.nav-pills .nav-link.active")) or lien["statut"],
                 date_collecte=pd.Timestamp.now(tz="UTC").isoformat(), annotation_status="non_annote")

    autres = []
    valeurs = {}

    for item in detail.select("h3.h4"):
        libelle = item.find("span", recursive=False)
        if libelle is None:
            autres.append({"section": "Détail", "texte": texte(item)})
            continue
        nom = texte(libelle)
        valeur = texte(item)[len(nom):].strip()
        champ = LIBELLES_DETAILS.get(normaliser(nom))
        if champ:
            valeurs.setdefault(champ, []).append(valeur)
        else:
            autres.append({"section": "Détail", "libelle": nom, "valeur": valeur})

    for item in description.select("ul > li"):
        if item.find_parent("li") is not None:
            continue
        libelle = item.find("span", recursive=False)
        if libelle is None:
            autres.append({"section": "Description", "texte": texte(item)})
            continue
        nom = texte(libelle)
        champ = LIBELLES_DESCRIPTION.get(normaliser(nom))
        bloc = item.find("strong", recursive=False)
        valeur = texte(bloc) if bloc else texte(item)[len(nom):].strip()
        if champ == "code_concours":
            valeur = texte(item.select_one(".announcement-code")) or valeur
        elif champ == "url_depot":
            urls = [url_http(lien["url"], a["href"]) for a in item.select("a[href]")]
            urls = list(dict.fromkeys(u for u in urls if u))
            if urls:
                valeurs.setdefault(champ, []).extend(urls)
            elif valeur:
                autres.append({"section": "Description", "libelle": nom, "valeur": valeur})
            continue
        if champ:
            valeurs.setdefault(champ, []).append(valeur)
        else:
            autres.append({"section": "Description", "libelle": nom, "valeur": valeur})

    multiples = {"region", "ville", "specialite", "diplome", "url_depot", "informations_supplementaires"}
    for champ, liste in valeurs.items():
        liste = list(dict.fromkeys(v for v in liste if v))
        if len(liste) > 1 and champ not in multiples:
            raise ValueError(f"Valeurs contradictoires : {champ} : {liste}")
        ligne[champ] = " ; ".join(liste)

    documents = []
    prefixe = f"/fr/concours/download/fichiers_att/{identifiant}/"
    for a in zone.select('a[href*="/concours/download/arrete/"], a[href*="/concours/download/fichiers_att/"]'):
        url = url_http(lien["url"], a["href"])
        u = urlsplit(url)
        if u.netloc != "www.emploi-public.ma" or u.scheme != "https":
            continue
        if u.path == f"/fr/concours/download/arrete/{identifiant}":
            ligne["url_arrete"] = url
        elif u.path.startswith(prefixe):
            document = {"titre": texte(a), "url": url}
            if document not in documents:
                documents.append(document)
        else:
            raise ValueError("Document associé à un autre identifiant")
    if documents:
        ligne["documents_joints"] = json.dumps(documents, ensure_ascii=False)
    if autres:
        ligne["autres_informations"] = json.dumps(autres, ensure_ascii=False)
    if not ligne["administration"] or not any(ligne[c] for c in ("grade", "nom_poste", "code_concours", "nb_postes")):
        raise ValueError("Fiche non reconnue")
    return ligne

def main():
    if DELAI < 3:
        raise ValueError("Délai trop court")
    liens = lire_liens(LIENS)
    try:
        deja = pd.read_csv(SORTIE, dtype=str, keep_default_na=False)
        if (list(deja.columns) != COLONNES or deja["url"].duplicated().any()
                or not deja["url"].isin(liens["url"]).all()):
            raise ValueError("Ancien CSV incompatible : le sauvegarder avant de recommencer")
    except FileNotFoundError:
        deja = pd.DataFrame(columns=COLONNES)
        deja.to_csv(SORTIE, index=False, encoding="utf-8-sig")
    vus = set(deja["url"])
    for lien in liens.to_dict("records"):
        url = lien["url"]
        if url in vus:
            continue
        time.sleep(DELAI)
        r = requete_get(url, timeout=20, allow_redirects=False)
        if r.status_code in (404, 410):
            print(f"Fiche indisponible HTTP {r.status_code} : {url}")
            continue
        if r.status_code != 200 or "text/html" not in r.headers.get("Content-Type", "").lower():
            raise RuntimeError(f"Réponse inattendue HTTP {r.status_code} : {url}")
        try:
            ligne = extraire_annonce(r.content.decode("utf-8-sig"), lien)
        except ValueError as erreur:
            raise ValueError(f"{url} : {erreur}") from erreur
        pd.DataFrame([ligne], columns=COLONNES).to_csv(
            SORTIE, mode="a", header=False, index=False, encoding="utf-8")
        vus.add(url)
        print(f"Fiches extraites : {len(vus)}/{len(liens)}")
    print(f"Total : {len(vus)}/{len(liens)} fiches disponibles extraites")


if __name__ == "__main__":
    main()