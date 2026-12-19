"""Tests de la partie modélisation et recommandation (recette du cahier des charges §10).

Code écrit avec l'aide d'une IA (Claude, Anthropic), relu et testé par l'équipe.
Lancement : python -m pytest
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from programmes.modelisation import config
from programmes.modelisation.entrainement import COLONNES_X, construire_pipeline, jeu_etiquete
from programmes.modelisation.etiquetage import NON_DETERMINE, etiqueter, proposer_famille
from programmes.modelisation.preparation import (charger_fiches, extraire_echelle, lire_date,
                                                 normaliser, preparer)
from programmes.modelisation.recommandation import (Profil, charger_modele, classer_fiches,
                                                    recommander, score_diplome, score_ville)

DIPLOME_BAC2 = "Bac+2 (DTS, BTS, DUT, DEUG…)"


def fiche(**valeurs) -> dict:
    base = {"concours_id": "x", "url": "https://www.emploi-public.ma/fr/concours/details/x",
            "intitule": "Concours de recrutement", "grade": pd.NA, "nom_poste": pd.NA,
            "specialite": pd.NA, "administration": "Ministère", "type_administration":
            "Services de l'État", "type_recrutement": "Recrutement régulier", "region": pd.NA,
            "date_limite": "30 Décembre 2026 - 16:30", "statut": "Annonce", "nb_postes": "1"}
    base.update(valeurs)
    return base


@pytest.fixture(scope="module")
def petit_jeu() -> pd.DataFrame:
    lignes = [
        fiche(concours_id="1", url="u1", grade="Technicien de 3ème grade - echelle 9",
              specialite="- Développement informatique", administration="Commune d'Agadir",
              date_limite="10 Décembre 2026 - 16:30"),
        fiche(concours_id="2", url="u2", grade="Ingénieur d'Etat 1er grade - echelle 11",
              specialite="- Génie civil", administration="Province de Taza"),
        fiche(concours_id="3", url="u3", grade="Infirmier de premier grade - echelle 10",
              specialite="- Infirmier polyvalent", administration="Préfecture de Rabat"),
        fiche(concours_id="4", url="u4", grade="Administrateur 2ème grade - echelle 11",
              specialite="- Audit et contrôle de gestion"),
    ]
    df = preparer(etiqueter(pd.DataFrame(lignes)))
    return classer_fiches(df, None)


# --- Préparation ----------------------------------------------------------------
def test_normaliser_retire_accents_et_majuscules():
    assert normaliser("  Génie CIVIL – Électricité ") == "genie civil electricite"
    assert normaliser(pd.NA) == ""


def test_lire_date_formats_et_valeur_inconnue():
    assert lire_date("18 Décembre 2026 - 16:30") == pd.Timestamp(2026, 12, 18, 16, 30)
    assert lire_date("1 Décembre 2026") == pd.Timestamp(2026, 12, 1, 23, 59)
    assert lire_date("bientôt") is None  # pas de date inventée


def test_extraire_echelle():
    assert extraire_echelle("Administrateur 3ème grade - echelle 10") == 10
    assert np.isnan(extraire_echelle("Maître de conférences"))


def test_le_fichier_brut_n_est_pas_modifie():
    avant = config.CHEMIN_BRUT.read_bytes()
    preparer(charger_fiches(config.CHEMIN_BRUT))
    assert config.CHEMIN_BRUT.read_bytes() == avant


# --- Étiquetage ------------------------------------------------------------------
@pytest.mark.parametrize("grade, specialite, attendu", [
    ("Infirmier de premier grade", "inf polyvalent", "sante"),
    ("Technicien de 3ème grade", "Développement informatique", "informatique"),
    ("Technicien de 3ème grade", "Génie civil", "ingenierie_technique"),
    ("Administrateur 2ème grade", "Audit et contrôle de gestion", "administration_gestion"),
    ("Maître de conférences grade A", "Informatique", "enseignement_recherche"),
    ("Inspecteur de police", "", "justice_securite"),
    ("Technicien de 3ème grade", "diverses spécialités", NON_DETERMINE),
])
def test_proposer_famille(grade, specialite, attendu):
    assert proposer_famille(grade, None, None, specialite)[0] == attendu


def test_validation_manuelle_prioritaire():
    df = etiqueter(pd.DataFrame([fiche(grade="Technicien", specialite="génie civil",
                                       famille_validee="informatique")]))
    assert df.loc[0, "famille"] == "informatique"
    assert df.loc[0, "regle_famille"] == "validation_manuelle"


# --- Entraînement : pas de fuite train/test ------------------------------------------
def test_jeu_etiquete_sans_doublon_ni_non_determine():
    df, _ = jeu_etiquete()
    assert NON_DETERMINE not in set(df["famille"])
    assert not df.duplicated(subset=["texte_modele", "famille"]).any()


def test_transformations_ajustees_sur_le_train_uniquement():
    df, _ = jeu_etiquete()
    train, test = df.iloc[:400], df.iloc[400:500]
    pipe = construire_pipeline("chi2_k300", "regression_logistique").fit(
        train[COLONNES_X], train["famille"])
    vocabulaire = pipe.named_steps["caracteristiques"].named_transformers_["tfidf"].vocabulary_
    mots_test_seulement = (set(" ".join(test["texte_modele"]).split())
                           - set(" ".join(train["texte_modele"]).split()))
    assert not (mots_test_seulement & set(vocabulaire))


def test_modele_sauvegarde_et_metriques():
    paquet = charger_modele()
    if paquet is None:
        pytest.skip("modèle non entraîné")
    assert (config.DOSSIER_RAPPORTS / "metriques_test.json").exists()
    assert (config.DOSSIER_RAPPORTS / "matrice_confusion.png").exists()
    proba = paquet["modele"].predict_proba(pd.DataFrame({
        "texte_modele": ["developpement informatique"], "type_administration_cat": ["inconnu"],
        "type_recrutement_cat": ["inconnu"]}))
    assert proba.shape[1] == len(paquet["classes"])


# --- Profil et recommandation ----------------------------------------------------------
def test_profil_diplome_et_specialite_requis_ville_facultative():
    assert Profil("— Choisir —", "").erreurs() == [
        "Choisissez votre niveau de diplôme.",
        "Indiquez votre spécialité (au moins 2 caractères)."]
    assert Profil(DIPLOME_BAC2, "informatique").erreurs() == []
    with pytest.raises(ValueError):
        recommander(pd.DataFrame(), Profil("", ""), None)


def test_recommandation_triee_avec_url_et_date_depassee(petit_jeu):
    resultat, _ = recommander(petit_jeu, Profil(DIPLOME_BAC2, "developpement informatique"),
                              None, reference=pd.Timestamp(2026, 12, 19))
    assert resultat.iloc[0]["concours_id"] == "1"
    assert resultat["score"].is_monotonic_decreasing
    assert resultat["url"].notna().all()
    assert bool(resultat.iloc[0]["date_depassee"])  # 10 décembre < 19 décembre
    assert len(resultat) <= config.NB_RECOMMANDATIONS


def test_diplome_pris_en_compte(petit_jeu):
    master = Profil("Master, diplôme d'ingénieur (Bac+5)", "génie civil")
    resultat, _ = recommander(petit_jeu, master, None)
    assert resultat.iloc[0]["concours_id"] == "2"
    assert score_diplome("Licence (Bac+3)", 10.0, "") == 1.0
    assert score_diplome("Licence (Bac+3)", 11.0, "") == 0.0
    assert score_diplome("Master, diplôme d'ingénieur (Bac+5)", 11.0, "maitre de conference") == 0.0


def test_ville_facultative_et_bonus(petit_jeu):
    sans_ville, infos = recommander(petit_jeu, Profil("Licence (Bac+3)", "infirmier"), None)
    assert "ville" not in infos["poids"]
    avec_ville, _ = recommander(petit_jeu, Profil("Licence (Bac+3)", "infirmier", "Rabat"), None)
    assert avec_ville.iloc[0]["score_ville"] == 1.0
    assert score_ville("sale", "region rabat sale kenitra") == 1.0
    assert score_ville("kenitra", "rabat sale kenitra") == 1.0
    assert score_ville("", "rabat") == 0.0
