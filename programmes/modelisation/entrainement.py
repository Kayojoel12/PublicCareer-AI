"""Entraînement et évaluation du classificateur de familles professionnelles.

Protocole (cahier des charges §5.4 à §5.6) :
  1. fiches étiquetées uniquement (famille != non_determine), doublons de texte
     retirés AVANT la séparation pour éviter qu'une même fiche soit en train et test ;
  2. séparation train/test stratifiée (80/20, graine fixe) ;
  3. TF-IDF sur le texte + encodage one-hot des variables catégorielles, ajustés
     uniquement sur le train (dans un Pipeline scikit-learn, donc aussi dans chaque pli) ;
  4. comparaison par validation croisée sur le train : sans réduction, Chi²
     (SelectKBest) et TruncatedSVD, avec deux classificateurs linéaires ;
  5. déséquilibre traité par class_weight="balanced" (calculé sur le train seulement) ;
  6. la meilleure configuration (Macro-F1 en validation croisée) est évaluée UNE
     fois sur le jeu de test : Accuracy, Precision, Recall, F1, Macro-F1, matrice de confusion.

Code écrit avec l'aide d'une IA (Claude, Anthropic), relu et testé par l'équipe.
Usage : python -m programmes.modelisation.entrainement
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import SelectKBest, chi2
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score, classification_report,
                             confusion_matrix, f1_score, precision_recall_fscore_support)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.svm import LinearSVC

from programmes.modelisation import config
from programmes.modelisation.etiquetage import NON_DETERMINE, ajouter_validations, etiqueter
from programmes.modelisation.preparation import charger_fiches, preparer

COLONNES_X = ["texte_modele", "type_administration_cat", "type_recrutement_cat"]

REDUCTIONS = {
    "aucune": None,
    "chi2_k300": ("chi2", 300),
    "chi2_k1000": ("chi2", 1000),
    "svd_50": ("svd", 50),
    "svd_150": ("svd", 150),
}
CLASSIFIEURS = ["regression_logistique", "svm_lineaire"]


def construire_pipeline(reduction: str, classifieur: str) -> Pipeline:
    caracteristiques = ColumnTransformer([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True),
         "texte_modele"),
        ("categories", OneHotEncoder(handle_unknown="ignore"),
         ["type_administration_cat", "type_recrutement_cat"]),
    ])
    etapes = [("caracteristiques", caracteristiques)]
    choix = REDUCTIONS[reduction]
    if choix and choix[0] == "chi2":
        etapes.append(("reduction", SelectKBest(chi2, k=choix[1])))
    elif choix and choix[0] == "svd":
        etapes.append(("reduction", TruncatedSVD(n_components=choix[1],
                                                 random_state=config.GRAINE)))
    if classifieur == "regression_logistique":
        modele = LogisticRegression(class_weight="balanced", max_iter=3000)
    else:
        modele = LinearSVC(class_weight="balanced")
    etapes.append(("classifieur", modele))
    return Pipeline(etapes)


def jeu_etiquete() -> tuple[pd.DataFrame, int]:
    df = preparer(etiqueter(ajouter_validations(charger_fiches())))
    etiquete = df[df["famille"] != NON_DETERMINE]
    avant = len(etiquete)
    etiquete = etiquete.drop_duplicates(subset=["texte_modele", "famille"])
    return etiquete, avant - len(etiquete)


def comparer(X: pd.DataFrame, y: pd.Series) -> pd.DataFrame:
    plis = StratifiedKFold(n_splits=config.NB_PLIS_VALIDATION, shuffle=True,
                           random_state=config.GRAINE)
    lignes = []
    for reduction in REDUCTIONS:
        for classifieur in CLASSIFIEURS:
            pipe = construire_pipeline(reduction, classifieur)
            debut = time.perf_counter()
            res = cross_validate(pipe, X, y, cv=plis,
                                 scoring=["f1_macro", "accuracy"])
            duree = time.perf_counter() - debut
            dimension = _dimension(pipe.fit(X, y))
            lignes.append({
                "reduction": reduction,
                "classifieur": classifieur,
                "dimension_entree_classifieur": dimension,
                "macro_f1_cv_moyenne": res["test_f1_macro"].mean(),
                "macro_f1_cv_ecart_type": res["test_f1_macro"].std(),
                "accuracy_cv_moyenne": res["test_accuracy"].mean(),
                "duree_cv_secondes": duree,
            })
            print(f"  {reduction:<12} {classifieur:<22} dim={dimension:<6} "
                  f"Macro-F1 CV={res['test_f1_macro'].mean():.3f}")
    return pd.DataFrame(lignes).sort_values("macro_f1_cv_moyenne", ascending=False)


def _dimension(pipe: Pipeline) -> int:
    if "reduction" in pipe.named_steps:
        red = pipe.named_steps["reduction"]
        return int(red.k if isinstance(red, SelectKBest) else red.n_components)
    return int(len(pipe.named_steps["caracteristiques"].get_feature_names_out()))


def main() -> None:
    config.DOSSIER_RAPPORTS.mkdir(parents=True, exist_ok=True)
    config.DOSSIER_MODELES.mkdir(parents=True, exist_ok=True)

    df, nb_doublons = jeu_etiquete()
    X, y = df[COLONNES_X], df["famille"]
    print(f"Fiches étiquetées utilisées : {len(df)} (doublons de texte retirés : {nb_doublons})")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=config.TAILLE_TEST, stratify=y, random_state=config.GRAINE)

    print("Comparaison par validation croisée sur le train :")
    comparaison = comparer(X_train, y_train)
    comparaison.to_csv(config.DOSSIER_RAPPORTS / "comparaison_transformations.csv",
                       index=False, encoding="utf-8-sig")
    meilleure = comparaison.iloc[0]
    reduction, classifieur = meilleure["reduction"], meilleure["classifieur"]
    print(f"Configuration retenue : {reduction} + {classifieur}")

    modele = construire_pipeline(reduction, classifieur)
    if classifieur == "svm_lineaire":  # pour disposer de probabilités (confiance)
        modele = CalibratedClassifierCV(modele, cv=3)
    modele.fit(X_train, y_train)
    y_pred = modele.predict(X_test)

    classes = sorted(y.unique())
    precision, rappel, f1, _ = precision_recall_fscore_support(
        y_test, y_pred, average="weighted", zero_division=0)
    metriques = {
        "accuracy": accuracy_score(y_test, y_pred),
        "precision_ponderee": precision,
        "recall_pondere": rappel,
        "f1_pondere": f1,
        "macro_f1": f1_score(y_test, y_pred, average="macro"),
        "par_classe": classification_report(y_test, y_pred, output_dict=True,
                                            zero_division=0),
    }
    (config.DOSSIER_RAPPORTS / "rapport_classification.txt").write_text(
        classification_report(y_test, y_pred, zero_division=0, digits=3), encoding="utf-8")

    matrice = confusion_matrix(y_test, y_pred, labels=classes)
    pd.DataFrame(matrice, index=classes, columns=classes).to_csv(
        config.DOSSIER_RAPPORTS / "matrice_confusion.csv", encoding="utf-8-sig")
    fig, ax = plt.subplots(figsize=(9, 7))
    ConfusionMatrixDisplay(matrice, display_labels=classes).plot(
        ax=ax, xticks_rotation=45, cmap="Blues", colorbar=False)
    ax.set_title("Matrice de confusion – jeu de test")
    fig.tight_layout()
    fig.savefig(config.DOSSIER_RAPPORTS / "matrice_confusion.png", dpi=120)
    plt.close(fig)

    parametres = {
        "date_entrainement_utc": datetime.now(timezone.utc).isoformat(),
        "fichier_donnees": str(config.chemin_donnees().relative_to(config.RACINE)),
        "versions": {"python_sklearn": sklearn.__version__, "pandas": pd.__version__,
                     "numpy": np.__version__},
        "graine": config.GRAINE,
        "taille_test": config.TAILLE_TEST,
        "nb_plis_validation": config.NB_PLIS_VALIDATION,
        "nb_fiches_etiquetees": int(len(df)),
        "nb_doublons_texte_retires": int(nb_doublons),
        "nb_train": int(len(X_train)),
        "nb_test": int(len(X_test)),
        "repartition_classes_train": y_train.value_counts().to_dict(),
        "repartition_classes_test": y_test.value_counts().to_dict(),
        "origine_etiquettes": df["regle_famille"].value_counts().to_dict(),
        "configuration_retenue": {"reduction": reduction, "classifieur": classifieur},
        "tfidf": {"ngram_range": [1, 2], "min_df": 2, "sublinear_tf": True},
        "desequilibre": "class_weight='balanced' (poids calculés sur le train)",
    }
    (config.DOSSIER_RAPPORTS / "metriques_test.json").write_text(
        json.dumps({"metriques": metriques, "parametres": parametres},
                   ensure_ascii=False, indent=2, default=float), encoding="utf-8")

    joblib.dump({"modele": modele, "classes": classes, "colonnes": COLONNES_X,
                 "parametres": parametres}, config.CHEMIN_MODELE)

    print(f"Test – Accuracy={metriques['accuracy']:.3f}  Macro-F1={metriques['macro_f1']:.3f}")
    print(f"Modèle sauvegardé : {config.CHEMIN_MODELE}")


if __name__ == "__main__":
    main()
