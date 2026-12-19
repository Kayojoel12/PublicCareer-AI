"""Chargement et préparation technique des fiches pour le Machine Learning.

Ce module ne remplace pas le nettoyage de la phase EDA : il ne modifie aucun
fichier, n'invente aucune valeur et se limite à ce dont le modèle et
l'application ont besoin (texte d'entrée, dates lisibles, échelle).

Code écrit avec l'aide d'une IA (Claude, Anthropic), relu et testé par l'équipe.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from pathlib import Path

import pandas as pd

from programmes.modelisation import config

COLONNES_TEXTE = ["intitule", "grade", "nom_poste", "specialite", "administration"]
COLONNES_CATEGORIELLES = ["type_administration", "type_recrutement"]

MOIS = {
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
    "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11,
    "decembre": 12,
}


def normaliser(texte: object) -> str:
    """Minuscules, sans accents ni ponctuation superflue (pour comparer des textes)."""
    if texte is None or (isinstance(texte, float) and pd.isna(texte)) or texte is pd.NA:
        return ""
    texte = unicodedata.normalize("NFKD", str(texte))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    texte = texte.lower().replace("’", "'")
    texte = re.sub(r"[^\w']+", " ", texte)
    return re.sub(r"\s+", " ", texte).strip()


def lire_date(texte: object) -> pd.Timestamp | None:
    """Convertit '18 Décembre 2026 - 16:30' ou '1 Décembre 2026' en date.

    Retourne None si le format n'est pas reconnu (la valeur n'est pas devinée).
    """
    morceaux = normaliser(texte).split()
    if len(morceaux) < 3 or morceaux[1] not in MOIS:
        return None
    try:
        jour, annee = int(morceaux[0]), int(morceaux[2])
        heure, minute = 23, 59
        if len(morceaux) >= 5 and morceaux[3].isdigit() and morceaux[4].isdigit():
            heure, minute = int(morceaux[3]), int(morceaux[4])
        return pd.Timestamp(datetime(annee, MOIS[morceaux[1]], jour, heure, minute))
    except ValueError:
        return None


def extraire_echelle(*textes: object) -> float:
    """Échelle de rémunération mentionnée dans le grade (ex. 'echelle 10')."""
    for texte in textes:
        trouve = re.search(r"echelle\s*(\d{1,2})", normaliser(texte))
        if trouve:
            return float(trouve.group(1))
    return float("nan")


def charger_fiches(chemin: Path | None = None) -> pd.DataFrame:
    """Lit le CSV (brut ou nettoyé) en texte, sans modifier le fichier."""
    chemin = Path(chemin) if chemin else config.chemin_donnees()
    df = pd.read_csv(chemin, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    df = df.replace({"": pd.NA})
    manquantes = {"concours_id", "url", *COLONNES_TEXTE, *COLONNES_CATEGORIELLES} - set(df.columns)
    if manquantes:
        raise ValueError(f"Colonnes absentes du fichier {chemin}: {sorted(manquantes)}")
    return df


def preparer(df: pd.DataFrame) -> pd.DataFrame:
    """Ajoute les colonnes dérivées utilisées par le modèle et l'application."""
    df = df.copy()
    for col in COLONNES_TEXTE + COLONNES_CATEGORIELLES:
        df[col] = df[col].astype("string")
    df["texte_modele"] = (
        df[COLONNES_TEXTE].fillna("").agg(" ".join, axis=1).map(normaliser)
    )
    for col in COLONNES_CATEGORIELLES:
        df[col + "_cat"] = df[col].fillna("inconnu")
    df["echelle"] = [extraire_echelle(g, p, i) for g, p, i in
                     zip(df["grade"], df["nom_poste"], df["intitule"])]
    df["date_limite_dt"] = df.get("date_limite", pd.Series(pd.NA, index=df.index)).map(lire_date)
    df["date_limite_dt"] = pd.to_datetime(df["date_limite_dt"])
    if "nb_postes" in df:
        df["nb_postes_num"] = pd.to_numeric(df["nb_postes"], errors="coerce")
    return df
