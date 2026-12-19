import pandas as pd
from collecter_liens import lire_liens, MAX_LIENS
from collecter_annonces import COLONNES

LIENS = "donnees/brutes/liens_concours.csv"
FICHIER = "donnees/brutes/concours_bruts.csv"

def main():
    liens = lire_liens(LIENS)
    df = pd.read_csv(FICHIER, dtype=str, keep_default_na=False)
    if list(df.columns) != COLONNES:
        raise ValueError("Colonnes inattendues")
    df = df.replace(r"^\s*$", pd.NA, regex=True)
    print(f"Liens : {len(liens)}/{MAX_LIENS}")
    print(f"Annonces : {len(df)} | Colonnes : {len(df.columns)}")
    for champ in ("concours_id", "url", "code_concours"):
        print(f"{champ} : {df[champ].isna().sum()} manquants, {df[champ].dropna().duplicated().sum()} doublons")
    non_extraits = liens.loc[~liens["url"].isin(df["url"]), "url"]
    print("Liens sans fiche :", len(non_extraits))
    if len(non_extraits):
        print("\n".join(non_extraits.head(20)))
    print("Fiches sans lien source :", (~df["url"].isin(liens["url"])).sum())
    print("ID/URL incohérents :", (~df["concours_id"].fillna("").eq(df["url"].fillna("").str.rsplit("/", n=1).str[-1])).sum())
    print("Fiches sans grade ni nom de poste :", df[["grade", "nom_poste"]].isna().all(axis=1).sum())
    print("\nRépartition des catégories :\n", df["type_administration"].value_counts(dropna=False))
    postes = pd.to_numeric(df["nb_postes"].str.replace(r"\s+", "", regex=True), errors="coerce")
    print("Nombres de postes renseignés invalides :", (df["nb_postes"].notna() & (postes.isna() | postes.le(0) | postes.mod(1).ne(0))).sum())
    print("\nValeurs manquantes :\n", pd.DataFrame({"nombre": df.isna().sum(), "pourcentage": (df.isna().mean()*100).round(2)}).to_string())
    print("\nFiches avec des champs supplémentaires non prévus :", df["autres_informations"].notna().sum())
    if len(non_extraits) or len(df) < MAX_LIENS:
        print("Objectif incomplet : examiner les liens manquants.")

if __name__ == "__main__":
    main()