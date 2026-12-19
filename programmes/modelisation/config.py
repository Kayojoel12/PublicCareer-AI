"""Chemins et paramètres partagés de la partie modélisation (Joël Saa Kayo).

Code écrit avec l'aide d'une IA (Claude, Anthropic), relu et testé par l'équipe.
"""
from __future__ import annotations

import os
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]

# Données d'entrée -------------------------------------------------------------
# Ordre de priorité :
#   1. variable d'environnement PUBLICCAREER_DONNEES (chemin d'un CSV) ;
#   2. jeu nettoyé produit par la phase nettoyage/EDA (Oussama) ;
#   3. à défaut, jeu brut de la collecte (Yassine), lu sans être modifié.
CHEMIN_BRUT = RACINE / "donnees" / "brutes" / "concours_bruts.csv"
CHEMIN_NETTOYE = RACINE / "donnees" / "nettoyees" / "concours_nettoyes.csv"


def chemin_donnees() -> Path:
    """Retourne le CSV à utiliser pour la modélisation et l'application."""
    variable = os.environ.get("PUBLICCAREER_DONNEES")
    if variable:
        return Path(variable)
    if CHEMIN_NETTOYE.exists():
        return CHEMIN_NETTOYE
    return CHEMIN_BRUT


# Sorties ----------------------------------------------------------------------
DOSSIER_ANNOTATION = RACINE / "donnees" / "annotation"
CHEMIN_FAMILLES_PROPOSEES = DOSSIER_ANNOTATION / "familles_proposees.csv"
DOSSIER_MODELES = RACINE / "modeles"
CHEMIN_MODELE = DOSSIER_MODELES / "classifieur_familles.joblib"
DOSSIER_RAPPORTS = RACINE / "rapports" / "modelisation"

# Paramètres d'expérimentation (consignés dans les rapports) --------------------
GRAINE = 42
TAILLE_TEST = 0.2
NB_PLIS_VALIDATION = 5
SEUIL_CONFIANCE = 0.5  # en dessous, la prédiction est affichée comme incertaine
NB_RECOMMANDATIONS = 10
