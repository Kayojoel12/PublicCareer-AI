"""Proposition PROVISOIRE de familles professionnelles par règles de mots-clés.

Pourquoi : la colonne `famille_label` est vide à la collecte. Pour entraîner un
premier classificateur, ce module propose une famille à partir du grade, du nom
de poste et de la spécialité. Ces propositions doivent être vérifiées par
l'équipe (validation des familles prévue au plan de travail) : le fichier
produit contient une colonne `famille_validee` à remplir à la main.

Si `famille_validee` (ou `famille_label` dans le jeu nettoyé) est renseignée,
elle est prioritaire sur la règle. Les fiches qu'aucune règle ne couvre restent
`non_determine` : elles ne servent pas à l'entraînement, et c'est le modèle qui
leur attribue ensuite une famille.

Code écrit avec l'aide d'une IA (Claude, Anthropic), relu et testé par l'équipe.
Usage : python -m programmes.modelisation.etiquetage
"""
from __future__ import annotations

import re

import pandas as pd

from programmes.modelisation import config
from programmes.modelisation.preparation import charger_fiches, normaliser

NON_DETERMINE = "non_determine"

FAMILLES = {
    "enseignement_recherche": "Enseignement supérieur et recherche",
    "sante": "Santé",
    "justice_securite": "Justice, sécurité et ordre public",
    "informatique": "Informatique et numérique",
    "ingenierie_technique": "Ingénierie, BTP et métiers techniques",
    "administration_gestion": "Administration, gestion, finance et droit",
}

# 1) Grades qui déterminent à eux seuls la famille (prioritaires).
GRADES_DETERMINANTS = [
    ("enseignement_recherche", r"maitres? de conference|professeur|enseignant|استاذ"),
    ("sante", r"infirmier|medecin|pharmacien|dentiste|sage femme|kinesitherap"
              r"|technicien de sante|medico social|veterinaire|psychologue|orthophon"),
    ("justice_securite", r"justice|judiciaire|greff|police|gardien de la paix"
                         r"|penitentiaire|douane|officier|eleves? officiers?|pompier"
                         r"|protection civile|forces auxiliaires|gendarm|militaire"),
]

# 2) Spécialités (domaine du poste), testées dans cet ordre.
SPECIALITES = [
    ("informatique", r"informati|reseau|systemes? d'information|cloud|donnees|data"
                     r"|digital|numerique|cyber|logiciel|developpement web|\bdsi\b|المعلوميات"),
    ("sante", r"medecine|infirm|pharmac|dentaire|dentiste|sage femme|kine|radiolog"
              r"|laborat|anesthes|sante"),
    ("ingenierie_technique", r"genie|architect|urbanis|topograph|electri|mecani"
                             r"|hydraul|gros (oeuvre|travaux)|btp|batiment|voirie"
                             r"|assainissement|agronom|agricol|forest|chimi|industri"
                             r"|energ|environnement|geolog|construction|travaux"
                             r"|maintenance|froid|climatisation|automobile|plomberie"
                             r"|menuiserie|soudure|electronique|chantier|engins|infographie|metrologie"
                             r"|horticol|technicien de maintenance|الهندسة"),
    ("administration_gestion", r"gestion|financ|comptab|econom|audit|droit|juridique"
                               r"|ressources humaines|administrati|commerce|marketing"
                               r"|statisti|communication|secretar|fiscal|banque"
                               r"|management|sciences politiques|relations internationales"
                               r"|langue|traduction|lettres|sociolog|achats?|approvisionnement"
                               r"|controle permanent|affaires|social|كتابة|الادارة|القانون"),
]

# 3) Grades génériques, utilisés seulement si la spécialité ne tranche pas.
GRADES_GENERIQUES = [
    ("ingenierie_technique", r"ingenieur|architecte|adjoint technique"),
    ("administration_gestion", r"administrateur|redacteur|adjoint administratif"
                               r"|secretaire|assistante? de direction|teleconseiller"
                               r"|affaires etrangeres|inspecteur du travail"
                               r"|cadre de gestion|responsable administratif"
                               r"|attache d'administration|economiste"),
]


def _chercher(regles: list[tuple[str, str]], texte: str) -> str | None:
    for famille, motif in regles:
        if re.search(motif, texte):
            return famille
    return None


def proposer_famille(grade: object, nom_poste: object, intitule: object,
                     specialite: object) -> tuple[str, str]:
    """Retourne (famille, règle appliquée). Ne devine rien hors des règles."""
    texte_grade = " ".join(normaliser(t) for t in (grade, nom_poste, intitule))
    texte_specialite = normaliser(specialite)

    famille = _chercher(GRADES_DETERMINANTS, texte_grade)
    if famille:
        return famille, "grade_determinant"
    famille = _chercher(SPECIALITES, texte_specialite)
    if famille:
        return famille, "specialite"
    famille = _chercher(GRADES_GENERIQUES, texte_grade)
    if famille:
        return famille, "grade_generique"
    famille = _chercher(SPECIALITES, texte_grade)  # domaine cité dans l'intitulé du poste
    if famille:
        return famille, "intitule_poste"
    return NON_DETERMINE, "aucune_regle"


def etiqueter(df: pd.DataFrame) -> pd.DataFrame:
    """Ajoute `famille_proposee`, `regle_famille` et `famille` (cible du modèle)."""
    df = df.copy()
    propositions = [
        proposer_famille(g, p, i, s)
        for g, p, i, s in zip(df["grade"], df["nom_poste"], df["intitule"], df["specialite"])
    ]
    df["famille_proposee"] = [f for f, _ in propositions]
    df["regle_famille"] = [r for _, r in propositions]

    famille = df["famille_proposee"].copy()
    for colonne in ("famille_label", "famille_validee"):  # validation humaine prioritaire
        if colonne in df:
            valide = df[colonne].notna() & df[colonne].astype("string").str.strip().ne("")
            famille[valide] = df.loc[valide, colonne].astype(str).str.strip()
            df.loc[valide, "regle_famille"] = "validation_manuelle"
    df["famille"] = famille
    return df


def exporter_propositions(df: pd.DataFrame) -> None:
    """Écrit le fichier à faire valider par l'équipe (ne touche pas aux données brutes)."""
    config.DOSSIER_ANNOTATION.mkdir(parents=True, exist_ok=True)
    existantes = None
    if config.CHEMIN_FAMILLES_PROPOSEES.exists():  # ne pas écraser une validation déjà saisie
        existantes = pd.read_csv(config.CHEMIN_FAMILLES_PROPOSEES, dtype=str,
                                 encoding="utf-8-sig", keep_default_na=False)
    sortie = df[["concours_id", "url", "intitule", "grade", "nom_poste", "specialite",
                 "famille_proposee", "regle_famille"]].copy()
    sortie["famille_validee"] = ""
    if existantes is not None and "famille_validee" in existantes:
        deja = existantes.set_index("concours_id")["famille_validee"]
        sortie["famille_validee"] = sortie["concours_id"].map(deja).fillna("")
    sortie.to_csv(config.CHEMIN_FAMILLES_PROPOSEES, index=False, encoding="utf-8-sig")


def ajouter_validations(df: pd.DataFrame) -> pd.DataFrame:
    """Récupère la colonne `famille_validee` saisie par l'équipe, si elle existe."""
    if not config.CHEMIN_FAMILLES_PROPOSEES.exists():
        return df
    validees = pd.read_csv(config.CHEMIN_FAMILLES_PROPOSEES, dtype=str,
                           encoding="utf-8-sig", keep_default_na=False)
    validees = validees[validees["famille_validee"].str.strip().ne("")]
    df = df.copy()
    df["famille_validee"] = df["concours_id"].map(
        validees.set_index("concours_id")["famille_validee"])
    return df


def main() -> None:
    df = etiqueter(ajouter_validations(charger_fiches()))
    exporter_propositions(df)
    print(f"Fichier écrit : {config.CHEMIN_FAMILLES_PROPOSEES}")
    print(df["famille"].value_counts().to_string())
    print(df["regle_famille"].value_counts().to_string())


if __name__ == "__main__":
    main()
