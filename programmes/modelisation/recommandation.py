"""Moteur de recommandation : compare un profil (diplôme, spécialité, ville) aux concours.

Score de pertinence (entre 0 et 1), pondérations consignées ci-dessous :
  - spécialité : similarité cosinus TF-IDF (n-grammes de caractères, robuste aux
    fautes et aux variantes d'écriture) entre la spécialité saisie et le texte du concours ;
  - famille : 1 si la famille du concours est celle que le classificateur prédit
    pour la spécialité saisie ;
  - diplôme : compatibilité INDICATIVE entre le niveau saisi et l'échelle du grade
    (la colonne `diplome` est vide à la collecte, l'échelle sert d'approximation) ;
  - ville (facultative) : la ville ou sa région apparaît dans l'administration ou la région.

La pertinence ne vaut jamais confirmation d'admissibilité : l'utilisateur doit
vérifier les conditions dans l'annonce officielle.

Code écrit avec l'aide d'une IA (Claude, Anthropic), relu et testé par l'équipe.
"""
from __future__ import annotations

from dataclasses import dataclass

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from programmes.modelisation import config
from programmes.modelisation.etiquetage import FAMILLES, NON_DETERMINE
from programmes.modelisation.preparation import normaliser

POIDS = {"specialite": 0.55, "famille": 0.15, "diplome": 0.20, "ville": 0.10}

# Niveau de diplôme -> échelles habituellement accessibles (approximation indicative
# de la grille de la fonction publique ; à confirmer dans chaque annonce).
NIVEAUX_DIPLOME = {
    "Niveau inférieur au baccalauréat": {5, 6, 7},
    "Baccalauréat": {7, 8},
    "Bac+2 (DTS, BTS, DUT, DEUG…)": {8, 9},
    "Licence (Bac+3)": {10},
    "Master, diplôme d'ingénieur (Bac+5)": {11},
    "Doctorat": {11},
}
MOTS_DOCTORAT = ("maitre de conference", "maitres de conference", "professeur", "استاذ")

# Villes principales -> région (découpage en 12 régions). Liste non exhaustive.
VILLES_REGIONS = {
    "tanger": "tanger tetouan al hoceima", "tetouan": "tanger tetouan al hoceima",
    "al hoceima": "tanger tetouan al hoceima", "larache": "tanger tetouan al hoceima",
    "oujda": "oriental", "nador": "oriental", "berkane": "oriental", "taourirt": "oriental",
    "fes": "fes meknes", "meknes": "fes meknes", "taza": "fes meknes", "ifrane": "fes meknes",
    "rabat": "rabat sale kenitra", "sale": "rabat sale kenitra",
    "kenitra": "rabat sale kenitra", "temara": "rabat sale kenitra", "khemisset": "rabat sale kenitra",
    "beni mellal": "beni mellal khenifra", "khenifra": "beni mellal khenifra",
    "khouribga": "beni mellal khenifra",
    "casablanca": "casablanca settat", "mohammedia": "casablanca settat",
    "settat": "casablanca settat", "el jadida": "casablanca settat",
    "berrechid": "casablanca settat",
    "marrakech": "marrakech safi", "safi": "marrakech safi", "essaouira": "marrakech safi",
    "errachidia": "draa tafilalet", "ouarzazate": "draa tafilalet", "zagora": "draa tafilalet",
    "agadir": "souss massa", "taroudant": "souss massa", "tiznit": "souss massa",
    "ait melloul": "souss massa", "inezgane": "souss massa",
    "guelmim": "guelmim oued noun", "tan tan": "guelmim oued noun",
    "laayoune": "laayoune sakia el hamra", "boujdour": "laayoune sakia el hamra",
    "dakhla": "dakhla oued ed dahab",
}


@dataclass
class Profil:
    diplome: str
    specialite: str
    ville: str = ""

    def erreurs(self) -> list[str]:
        """Validation du formulaire : diplôme et spécialité requis, ville facultative."""
        messages = []
        if self.diplome not in NIVEAUX_DIPLOME:
            messages.append("Choisissez votre niveau de diplôme.")
        if len(normaliser(self.specialite)) < 2:
            messages.append("Indiquez votre spécialité (au moins 2 caractères).")
        return messages


def charger_modele():
    """Charge le classificateur sauvegardé, ou None s'il n'a pas encore été entraîné."""
    if not config.CHEMIN_MODELE.exists():
        return None
    return joblib.load(config.CHEMIN_MODELE)


def _entree_modele(textes: list[str]) -> pd.DataFrame:
    return pd.DataFrame({"texte_modele": textes,
                         "type_administration_cat": "inconnu",
                         "type_recrutement_cat": "inconnu"})


def classer_fiches(df: pd.DataFrame, paquet) -> pd.DataFrame:
    """Famille affichée pour chaque fiche : étiquette existante, sinon prédiction du modèle."""
    df = df.copy()
    df["famille_affichee"] = df["famille"]
    df["source_famille"] = np.where(df["regle_famille"] == "validation_manuelle",
                                    "validation", "règle provisoire")
    df["confiance"] = np.nan
    a_predire = df["famille"] == NON_DETERMINE
    if paquet is not None and a_predire.any():
        modele = paquet["modele"]
        proba = modele.predict_proba(df.loc[a_predire, paquet["colonnes"]])
        df.loc[a_predire, "famille_affichee"] = modele.classes_[proba.argmax(axis=1)]
        df.loc[a_predire, "confiance"] = proba.max(axis=1)
        df.loc[a_predire, "source_famille"] = "modèle"
    df["famille_libelle"] = df["famille_affichee"].map(FAMILLES).fillna("Non déterminée")
    df["prediction_incertaine"] = df["confiance"] < config.SEUIL_CONFIANCE
    return df


def predire_famille_profil(specialite: str, paquet) -> tuple[str | None, float]:
    if paquet is None:
        return None, float("nan")
    proba = paquet["modele"].predict_proba(_entree_modele([normaliser(specialite)]))[0]
    i = int(proba.argmax())
    return str(paquet["modele"].classes_[i]), float(proba[i])


def score_diplome(niveau: str, echelle: float, texte: str) -> float:
    if niveau == "Doctorat" and any(m in texte for m in MOTS_DOCTORAT):
        return 1.0
    if any(m in texte for m in MOTS_DOCTORAT):
        return 0.0  # postes d'enseignant-chercheur : doctorat exigé
    if np.isnan(echelle):
        return 0.5  # échelle inconnue : on ne conclut pas
    echelles = NIVEAUX_DIPLOME[niveau]
    if echelle in echelles:
        return 1.0
    return 0.3 if echelle < min(echelles) else 0.0


def score_ville(ville: str, lieu: str) -> float:
    ville = normaliser(ville)
    if not ville:
        return 0.0
    if ville in lieu:
        return 1.0
    region = VILLES_REGIONS.get(ville)
    return 0.7 if region and region in lieu else 0.0


def recommander(df: pd.DataFrame, profil: Profil, paquet, reference: pd.Timestamp | None = None,
                n: int = config.NB_RECOMMANDATIONS) -> tuple[pd.DataFrame, dict]:
    """Retourne les n concours les plus pertinents, triés, et des informations sur le calcul."""
    if profil.erreurs():
        raise ValueError(" ".join(profil.erreurs()))
    if df.empty:
        return df.assign(score=[]), {}
    reference = reference or pd.Timestamp.now()
    df = df.copy()

    texte_concours = (df["specialite"].fillna("") + " " + df["grade"].fillna("") + " "
                      + df["nom_poste"].fillna("") + " " + df["intitule"].fillna("")).map(normaliser)
    vect = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
    matrice = vect.fit_transform(texte_concours.tolist() + [normaliser(profil.specialite)])
    similarite = cosine_similarity(matrice[-1], matrice[:-1]).ravel()
    df["score_specialite"] = similarite / similarite.max() if similarite.max() > 0 else 0.0

    famille_profil, confiance_profil = predire_famille_profil(profil.specialite, paquet)
    df["score_famille"] = (df["famille_affichee"] == famille_profil).astype(float)

    df["score_diplome"] = [score_diplome(profil.diplome, e, t)
                           for e, t in zip(df["echelle"], df["texte_modele"])]

    poids = dict(POIDS)
    lieu = (df["administration"].fillna("") + " " + df["region"].fillna("") + " "
            + df.get("ville", pd.Series("", index=df.index)).fillna("")).map(normaliser)
    if normaliser(profil.ville):
        df["score_ville"] = [score_ville(profil.ville, l) for l in lieu]
    else:  # ville facultative : son poids est redistribué
        df["score_ville"] = 0.0
        poids["specialite"] += poids.pop("ville")

    df["score"] = sum(poids[k] * df[f"score_{k}"] for k in poids)
    df["date_depassee"] = df["date_limite_dt"].notna() & (df["date_limite_dt"] < reference)
    resultat = df.sort_values(["score", "date_limite_dt"], ascending=[False, False]).head(n)
    infos = {"famille_profil": famille_profil, "confiance_profil": confiance_profil,
             "poids": poids, "reference": reference}
    return resultat, infos
