import pandas as pd
import requests
from bs4 import BeautifulSoup
import time
from urllib.parse import urljoin, urlsplit

URL_LISTE = "https://www.emploi-public.ma/fr/concours-liste"
SORTIE = "donnees/brutes/liens_concours.csv"
MAX_LIENS = 2000
DELAI = 5
CATEGORIES = {
    "service_etat": "Services de l'État",
    "collec": "Collectivités territoriales",
    "etab_publics": "Établissements et entreprises publics"
}
COLONNES = ["url", "intitule", "statut", "filtre", "type_administration"]

def texte(element):
    return " ".join(element.get_text(" ", strip=True).split()) if element else ""

def nettoyer_url(href):
    u = urlsplit(urljoin(URL_LISTE, href))
    prefixe = "/fr/concours/details/"
    identifiant = u.path[len(prefixe):].removesuffix("/")
    if (u.scheme == "https" and u.netloc == "www.emploi-public.ma"
            and u.path.startswith(prefixe)
            and identifiant.replace("-", "").replace("_", "").isalnum()):
        return urljoin(URL_LISTE, prefixe + identifiant)
    return None

def requete_get(url, **parametres):
    for tentative in range(1, 4):
        try:
            return requests.get(url, **parametres)

        except requests.exceptions.SSLError as erreur:
            raise SystemExit(
                f"Erreur TLS : {url}\n{erreur}"
            ) from None

        except (
            requests.exceptions.ConnectionError,
            requests.exceptions.Timeout
        ):
            print(f"Erreur réseau ({tentative}/3) : {url}")

            if tentative == 3:
                raise SystemExit(
                    "Collecte interrompue. "
                    "Les données déjà enregistrées sont conservées. "
                    "Relancez le même programme lorsque "
                    "la connexion est rétablie."
                ) from None

            print("Nouvelle tentative dans 30 secondes...")
            time.sleep(30)

def charger_lot(categorie, index):
    parametres = {"corps": 0, "datePicker": "", "date_from": "", "date_to": "",
                  "key_word": "", "procedure": 0, "region": 0,
                  "stat": categorie, "index": index}
    time.sleep(DELAI)
    reponse = requete_get(urljoin(URL_LISTE, "/fr/loadCardsConcours"), params=parametres, timeout=20, allow_redirects=False)
    if reponse.status_code != 200:
        raise RuntimeError(f"HTTP {reponse.status_code} : {categorie}, index={index}")
    html = reponse.json()
    if not isinstance(html, str):
        raise ValueError("Réponse inattendue : chaîne HTML attendue")
    if not html.strip():
        return []
    cartes = BeautifulSoup(html, "html.parser").select("div.s-item a.card[href]")
    if not 1 <= len(cartes) <= 3:
        raise ValueError(f"Lot HTML inattendu : {categorie}, index={index}")
    lot = []
    for carte in cartes:
        url = nettoyer_url(carte["href"])
        titre = texte(carte.select_one(".card-title"))
        if not url or not titre:
            raise ValueError("Carte non reconnue")
        lot.append({"url": url, "intitule": titre,
                    "statut": texte(carte.select_one(".card-type")),
                    "filtre": categorie, "type_administration": CATEGORIES[categorie]})
    return lot

def lire_liens(fichier):
    df = pd.read_csv(fichier, dtype=str, keep_default_na=False)
    if (list(df.columns) != COLONNES or df["url"].duplicated().any()
            or not df["url"].map(lambda u: bool(u) and nettoyer_url(u) == u).all()
            or not df["filtre"].isin(CATEGORIES).all()
            or not df["type_administration"].eq(df["filtre"].map(CATEGORIES)).all()
            or df["intitule"].str.strip().eq("").any()):
        raise ValueError("CSV des liens invalide")
    return df

def main():
    if MAX_LIENS < 1 or DELAI < 3:
        raise ValueError("Vérifier le plafond et le délai")
    try:
        df = lire_liens(SORTIE)
    except FileNotFoundError:
        df = pd.DataFrame(columns=COLONNES)
        df.to_csv(SORTIE, index=False, encoding="utf-8-sig")
    vus = dict(zip(df["url"], df["filtre"]))
    indices = dict.fromkeys(CATEGORIES, 0)
    lots_vus = {c: set() for c in CATEGORIES}
    while indices and len(vus) < MAX_LIENS:
        for categorie in list(indices):
            if len(vus) >= MAX_LIENS:
                break
            index = indices[categorie]
            lot = charger_lot(categorie, index)
            if not lot:
                if index == 0:
                    raise ValueError(f"Début de pagination vide : {categorie}")
                del indices[categorie]
                continue
            urls = frozenset(ligne["url"] for ligne in lot)
            if urls in lots_vus[categorie]:
                raise ValueError(f"Lot répété : {categorie}, index={index}")
            lots_vus[categorie].add(urls)
            nouveaux = []
            for ligne in lot:
                url = ligne["url"]
                if url in vus and vus[url] != categorie:
                    raise ValueError(f"Lien dans deux catégories : {url}")
                if url not in vus and len(vus) < MAX_LIENS:
                    vus[url] = categorie
                    nouveaux.append(ligne)
            if nouveaux:
                pd.DataFrame(nouveaux, columns=COLONNES).to_csv(
                    SORTIE, mode="a", header=False, index=False, encoding="utf-8")
            print(f"{categorie} | index={index} | +{len(nouveaux)} | total={len(vus)}")
            indices[categorie] += 3
    print(f"Total : {len(vus)} liens / {MAX_LIENS} souhaités")
    print(pd.Series(list(vus.values()), dtype=str).map(CATEGORIES).value_counts())

if __name__ == "__main__":
    main()