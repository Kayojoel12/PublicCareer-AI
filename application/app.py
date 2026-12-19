"""PublicCareer AI – tableau de bord Streamlit (partie de Joël Kayo Saa).

Lancement depuis la racine du dépôt :
    streamlit run application/app.py

Code écrit avec l'aide d'une IA (Claude, Anthropic), relu et testé par l'équipe.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from programmes.modelisation import config  # noqa: E402
from programmes.modelisation.etiquetage import (FAMILLES, ajouter_validations,  # noqa: E402
                                                etiqueter)
from programmes.modelisation.preparation import charger_fiches, preparer  # noqa: E402
from programmes.modelisation.recommandation import (NIVEAUX_DIPLOME, Profil,  # noqa: E402
                                                    charger_modele, classer_fiches,
                                                    recommander)

st.set_page_config(page_title="PublicCareer AI", page_icon="🎓", layout="wide")

# Mobile : la barre latérale doit défiler au doigt et tenir dans l'écran visible
# (100dvh au lieu de 100vh, qui dépasse sous la barre d'adresse des navigateurs mobiles).
CSS_MOBILE = """
<style>
section[data-testid="stSidebar"] { height: 100dvh; max-height: 100dvh; }
section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
    height: 100%; overflow-y: auto; -webkit-overflow-scrolling: touch;
    touch-action: pan-y; overscroll-behavior: contain;
}
section[data-testid="stSidebar"] [data-baseweb="select"] > div { max-height: none; overflow: visible; }
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding-bottom: 6rem; }

/* Barre de navigation fixée en bas de l'écran (icône au-dessus du libellé). */
.st-key-barre_nav {
    position: fixed; left: 0; right: 0; bottom: 0; z-index: 100;
    padding: 2px 0 env(safe-area-inset-bottom);
    background: var(--nav-fond); border-top: 1px solid var(--nav-bord);
    box-shadow: 0 -2px 10px rgba(0, 0, 0, 0.12);
}
.st-key-barre_nav [data-testid="stElementContainer"],
.st-key-barre_nav [data-testid="stButtonGroup"] { width: 100% !important; max-width: 640px; margin: 0 auto; }
.st-key-barre_nav [role="radiogroup"] { display: flex; width: 100% !important; max-width: none !important; gap: 0; flex-wrap: nowrap; }
.st-key-barre_nav button {
    flex: 1 1 0; min-width: 0; min-height: 58px; padding: 4px 2px;
    border: none !important; border-radius: 0 !important; box-shadow: none !important;
    background: transparent !important; color: var(--nav-texte) !important;
}
.st-key-barre_nav button > div > span {
    display: flex; flex-direction: column; align-items: center; gap: 2px;
}
.st-key-barre_nav button p { font-size: 0.72rem; margin: 0; white-space: nowrap; }
.st-key-barre_nav button [data-testid="stIconMaterial"] { font-size: 1.6rem; }
.st-key-barre_nav button[data-selected="true"] { color: var(--nav-actif) !important; }
.st-key-barre_nav button[data-selected="true"] p { font-weight: 700; }
/* Le contenu ne doit pas passer sous la barre. */
[data-testid="stMainBlockContainer"] { padding-bottom: 6rem; }
</style>
"""

AVERTISSEMENT = ("La pertinence affichée ne vaut pas confirmation d'admissibilité. "
                 "Vérifiez toujours les conditions dans l'annonce officielle.")


@st.cache_resource
def modele():
    return charger_modele()


@st.cache_data
def donnees(chemin: str) -> pd.DataFrame:
    df = preparer(etiqueter(ajouter_validations(charger_fiches(Path(chemin)))))
    return classer_fiches(df, modele())


def afficher_valeur(valeur, defaut="Non renseigné") -> str:
    return defaut if valeur is None or pd.isna(valeur) or str(valeur).strip() == "" else str(valeur)


def carte_concours(rang: int, ligne: pd.Series, reference: pd.Timestamp) -> None:
    with st.container(border=True):
        titre = afficher_valeur(ligne["grade"], afficher_valeur(ligne["intitule"]))
        st.markdown(f"**{rang}. {titre}**")
        st.caption(afficher_valeur(ligne["administration"]))
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Pertinence", f"{ligne['score']:.0%}")
        c2.metric("Postes", afficher_valeur(ligne.get("nb_postes")))
        c3.metric("Échelle", "Non renseignée" if pd.isna(ligne["echelle"])
                  else int(ligne["echelle"]))
        famille = ligne["famille_libelle"]
        if ligne["source_famille"] == "modèle":
            famille += f" (prédite, confiance {ligne['confiance']:.0%})"
        c4.markdown(f"**Famille**  \n{famille}")
        if ligne.get("prediction_incertaine", False):
            st.warning("Famille prédite avec une confiance faible : à vérifier.")
        if ligne["score"] < 0.4:
            st.caption("Pertinence faible : ce concours correspond peu à votre spécialité.")
        st.write(f"**Spécialité :** {afficher_valeur(ligne['specialite'])}")
        limite = afficher_valeur(ligne.get("date_limite"))
        if ligne.get("date_depassee", False):
            st.error(f"Date limite dépassée : {limite}")
        else:
            st.write(f"**Date limite :** {limite}")
        st.write(f"**Statut :** {afficher_valeur(ligne.get('statut'))} · "
                 f"**Dépôt :** {afficher_valeur(ligne.get('type_depot'))} · "
                 f"**Collecté le :** {afficher_valeur(ligne.get('date_collecte'))[:10]}")
        liens = st.columns(3)
        liens[0].link_button("Annonce officielle", ligne["url"])
        if pd.notna(ligne.get("url_arrete")):
            liens[1].link_button("Arrêté (PDF)", ligne["url_arrete"])
        if pd.notna(ligne.get("url_depot")):
            premier = str(ligne["url_depot"]).split(" ; ")[0]
            if premier.startswith("http"):
                liens[2].link_button("Site de dépôt", premier)


def graphique_barres(serie: pd.Series, titre: str):
    fig, ax = plt.subplots(figsize=(7, max(2.5, 0.4 * len(serie))))
    serie.sort_values().plot.barh(ax=ax, color="#1f7a63")
    ax.set_title(titre)
    ax.set_xlabel("Nombre de fiches")
    for i, v in enumerate(serie.sort_values()):
        ax.text(v, i, f" {v}", va="center", fontsize=8)
    fig.tight_layout()
    return fig


# --- Chargement -----------------------------------------------------------------
chemin = config.chemin_donnees()
try:
    df = donnees(str(chemin))
except (FileNotFoundError, ValueError) as erreur:
    st.error(f"Impossible de charger les données ({chemin}) : {erreur}")
    st.stop()
paquet = modele()
reference = pd.Timestamp.now()

sombre = st.context.theme.type == "dark"
st.markdown(f"""<style>:root {{
    --nav-fond: {"#1f1d2b" if sombre else "#ffffff"};
    --nav-bord: {"#34314a" if sombre else "#e4e1f0"};
    --nav-texte: {"#a9a6bd" if sombre else "#6b6880"};
    --nav-actif: {"#a99bff" if sombre else "#3d2c9e"};
}}</style>""", unsafe_allow_html=True)
st.markdown(CSS_MOBILE, unsafe_allow_html=True)
st.title("🎓 PublicCareer AI")
st.write("Assistant de recherche et de recommandation des concours publics au Maroc.")
st.info(AVERTISSEMENT)
if paquet is None:
    st.warning("Aucun modèle entraîné : lancez `python -m programmes.modelisation.entrainement`. "
               "Les fiches sans famille resteront « Non déterminée ».")

# --- Barre latérale : profil et filtres ------------------------------------------
with st.sidebar:
    st.header("Mon profil")
    with st.form("profil"):
        diplome = st.selectbox("Diplôme *", ["— Choisir —", *NIVEAUX_DIPLOME])
        specialite = st.text_input("Spécialité *", placeholder="ex. génie civil, informatique…")
        ville = st.text_input("Ville (facultatif)", placeholder="ex. Rabat")
        envoye = st.form_submit_button("Rechercher", type="primary")
    if envoye:
        st.session_state["profil_saisi"] = Profil(diplome, specialite, ville)

    st.header("Filtres")
    statuts = sorted(df["statut"].dropna().unique())
    choix_statuts = st.multiselect("Statut de la fiche", statuts,
                                   default=["Annonce"] if "Annonce" in statuts else statuts)
    # Vide = tous : évite de longues listes de pastilles qui bloquent le défilement sur mobile.
    types = sorted(df["type_administration"].dropna().unique())
    choix_types = st.multiselect("Type d'administration", types, placeholder="Tous")
    familles = sorted(df["famille_libelle"].unique())
    choix_familles = st.multiselect("Famille professionnelle", familles, placeholder="Toutes")
    masquer_expires = st.checkbox("Masquer les dates limites dépassées", value=False)
    st.caption(f"Données : `{chemin.relative_to(config.RACINE)}` – {len(df)} fiches chargées.")

filtre = (df["statut"].isin(choix_statuts or statuts)
          & df["type_administration"].isin(choix_types or types)
          & df["famille_libelle"].isin(choix_familles or familles))
vue = df[filtre].copy()
vue["date_depassee"] = vue["date_limite_dt"].notna() & (vue["date_limite_dt"] < reference)
if masquer_expires:
    vue = vue[~vue["date_depassee"]]

# --- Barre de navigation (en bas de l'écran) -----------------------------------------
PAGES = {"Accueil": ":material/home:", "Concours": ":material/list_alt:",
         "Statistiques": ":material/bar_chart:", "Modèle": ":material/insights:"}
with st.container(key="barre_nav"):
    page = st.segmented_control("Navigation", list(PAGES), default="Accueil",
                                format_func=lambda nom: f"{PAGES[nom]} {nom}",
                                label_visibility="collapsed", key="page")
page = page or "Accueil"  # un second clic désélectionne : on reste sur l'accueil

# --- Recommandations -------------------------------------------------------------
if page == "Accueil":
    profil = st.session_state.get("profil_saisi")
    if profil is None:
        st.write("Renseignez votre **diplôme** et votre **spécialité** dans la barre latérale, "
                 "puis cliquez sur **Rechercher**.")
    elif profil.erreurs():
        for message in profil.erreurs():
            st.error(message)
    elif vue.empty:
        st.warning("Aucun concours ne correspond aux filtres choisis.")
    else:
        resultats, infos = recommander(vue, profil, paquet, reference)
        if infos.get("famille_profil"):
            st.write(f"Famille estimée pour votre spécialité : "
                     f"**{FAMILLES.get(infos['famille_profil'], infos['famille_profil'])}** "
                     f"(confiance {infos['confiance_profil']:.0%}).")
        st.write(f"{len(resultats)} concours les plus pertinents sur {len(vue)} fiches filtrées"
                 + (f", ville : {profil.ville}" if profil.ville.strip() else "") + ".")
        for rang, (_, ligne) in enumerate(resultats.iterrows(), start=1):
            carte_concours(rang, ligne, reference)
        with st.expander("Comment la pertinence est-elle calculée ?"):
            st.write("Score = somme pondérée de la similarité de spécialité (TF-IDF), de la "
                     "famille professionnelle, de la compatibilité indicative diplôme/échelle "
                     "et de la ville si elle est saisie.")
            st.json({k: round(v, 2) for k, v in infos["poids"].items()})

# --- Liste filtrée ----------------------------------------------------------------
elif page == "Concours":
    st.write(f"{len(vue)} fiches correspondent aux filtres.")
    tableau = vue[["intitule", "administration", "specialite", "famille_libelle", "nb_postes",
                   "date_limite", "date_depassee", "statut", "url"]].rename(columns={
        "intitule": "Intitulé", "administration": "Administration", "specialite": "Spécialité",
        "famille_libelle": "Famille", "nb_postes": "Postes", "date_limite": "Date limite",
        "date_depassee": "Expiré", "statut": "Statut", "url": "Lien officiel"})
    st.dataframe(tableau, hide_index=True, width="stretch",
                 column_config={"Lien officiel": st.column_config.LinkColumn(display_text="Ouvrir")})

# --- Statistiques -----------------------------------------------------------------
elif page == "Statistiques":
    st.caption("Statistiques calculées sur les fiches filtrées réellement chargées.")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Fiches", len(vue))
    c2.metric("Postes annoncés", int(vue["nb_postes_num"].sum()))
    c3.metric("Administrations", vue["administration"].nunique())
    c4.metric("Dates limites dépassées", int(vue["date_depassee"].sum()))
    if not vue.empty:
        g1, g2 = st.columns(2)
        g1.pyplot(graphique_barres(vue["famille_libelle"].value_counts(),
                                   "Fiches par famille professionnelle"))
        g2.pyplot(graphique_barres(vue["type_administration"].value_counts(),
                                   "Fiches par type d'administration"))
        g3, g4 = st.columns(2)
        echelles = vue["echelle"].dropna().astype(int).astype(str).value_counts()
        if not echelles.empty:
            g3.pyplot(graphique_barres(echelles, "Fiches par échelle"))
        g4.pyplot(graphique_barres(vue["administration"].value_counts().head(10),
                                   "10 administrations les plus présentes"))

# --- Modèle ----------------------------------------------------------------------
elif page == "Modèle":
    fichier = config.DOSSIER_RAPPORTS / "metriques_test.json"
    if not fichier.exists():
        st.warning("Le modèle n'a pas encore été évalué.")
    else:
        rapport = json.loads(fichier.read_text(encoding="utf-8"))
        m, p = rapport["metriques"], rapport["parametres"]
        st.warning("Les familles d'entraînement sont des propositions PROVISOIRES produites par "
                   "des règles de mots-clés, pas encore validées par l'équipe. Les scores "
                   "mesurent donc la capacité du modèle à reproduire ces règles.")
        cols = st.columns(5)
        for col, (nom, cle) in zip(cols, [("Accuracy", "accuracy"),
                                         ("Precision (pond.)", "precision_ponderee"),
                                         ("Recall (pond.)", "recall_pondere"),
                                         ("F1 (pond.)", "f1_pondere"), ("Macro-F1", "macro_f1")]):
            col.metric(nom, f"{m[cle]:.3f}")
        conf = p["configuration_retenue"]
        st.write(f"Configuration retenue : **{conf['reduction']} + {conf['classifieur']}** · "
                 f"train = {p['nb_train']} fiches · test = {p['nb_test']} fiches.")
        image = config.DOSSIER_RAPPORTS / "matrice_confusion.png"
        if image.exists():
            st.image(str(image), caption="Matrice de confusion (jeu de test)")
        comparaison = config.DOSSIER_RAPPORTS / "comparaison_transformations.csv"
        if comparaison.exists():
            st.subheader("Comparaison Chi² / TruncatedSVD (validation croisée sur le train)")
            st.dataframe(pd.read_csv(comparaison), hide_index=True, width="stretch")
