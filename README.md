# PublicCareer AI

## Description

PublicCareer AI est un projet universitaire de Data Science et d'intelligence artificielle consacré aux concours de recrutement de la fonction publique marocaine.

Le projet vise à exploiter les données du portail Emploi Public afin de mieux structurer et analyser les opportunités de recrutement, puis de développer des fonctionnalités de classification et de recommandation.

## Objectifs

- Constituer un jeu de données à partir des trois catégories d'administration du portail Emploi Public.
- Nettoyer, structurer et analyser les données collectées afin d'identifier les caractéristiques des concours et des recrutements publics.
- Classer les concours selon leurs familles professionnelles.
- Développer une approche de recommandation de concours adaptée aux profils et aux besoins des utilisateurs.

## Équipe

Le projet est réalisé par une équipe de trois membres.

| Membre | Responsabilités |
| --- | --- |
| Yassine Laariche | Collecte des liens, extraction des informations, vérification des données et documentation de la collecte. |
| Oussama Elbai | Nettoyage, prétraitement et analyse exploratoire des données. |
| Joël Kayo Saa | Modélisation, classification des concours, recommandation et évaluation. |

## Technologies

| Technologie | Utilisation |
| --- | --- |
| Python | Langage de programmation principal. |
| Requests | Requêtes HTTP et récupération des pages. |
| Beautiful Soup | Analyse du HTML et extraction des informations. |
| Pandas | Manipulation, vérification et préparation des données. |
| CSV | Stockage et échange des données. |
| Git et GitHub | Gestion des versions et collaboration. |
| scikit-learn | TF-IDF, Chi², TruncatedSVD, classificateurs et métriques. |
| NumPy | Calculs numériques. |
| Matplotlib | Graphiques et matrice de confusion. |
| Streamlit | Tableau de bord et recommandations. |
| pytest | Tests automatiques. |

## Durée

- Durée totale du projet : 4 semaines

## État du projet

Le projet est en cours de réalisation.

| Phase | État |
| --- | --- |
| Collecte des liens et extraction des informations | Terminée |
| Vérification des données brutes | Terminée |
| Intégration de la documentation et soumission sur GitHub | Terminé |
| Nettoyage, prétraitement et analyse exploratoire | Étape suivante |
| Modélisation, classification et recommandation | Première version réalisée (familles provisoires à valider) |
| Évaluation et intégration des résultats | Application Streamlit fonctionnelle ; métriques à recalculer sur le jeu nettoyé |

## Sources de données

- **Source principale :** portail marocain de l'emploi public — [Emploi Public](https://www.emploi-public.ma/).
- **Page de collecte :** [Liste des concours](https://www.emploi-public.ma/fr/concours-liste).
- **Données exploitées :** informations accessibles dans les cartes et fiches de concours, ainsi que les liens vers les documents identifiés.
- **Périmètre :** Services de l'État, Collectivités territoriales, Établissements et entreprises publics.

La collecte est ponctuelle. Les fichiers bruts reflètent les informations accessibles au moment de leur extraction ; ils ne constituent pas une base constamment actualisée.

## Collecte des données

Le dataset de référence contient 2 000 fiches de concours et 28 colonnes. Il couvre les trois catégories d'administration.

| Catégorie | Nombre de fiches |
| --- | ---: |
| Services de l'État | 672 |
| Collectivités territoriales | 663 |
| Établissements et entreprises publics | 665 |
| **Total** | **2 000** |

Les fiches correspondent à différents statuts du recrutement (annonce, convocation, résultat, etc.). Les CSV bruts sont conservés sans nettoyage afin de garantir la traçabilité de la collecte.

## Structure de la partie collecte

```text
publiccareer-ai/
├── donnees/
│   └── brutes/
│       ├── liens_concours.csv
│       └── concours_bruts.csv
├── programmes/
│   └── collecte/
│       ├── collecter_liens.py
│       ├── collecter_annonces.py
│       └── verifier_donnees.py
├── documentation/
│   ├── collecte_donnees.md
│   └── dictionnaire_donnees.md
└── README.md
```

## Installation

Python et les bibliothèques Pandas, Requests et Beautiful Soup sont nécessaires.

### Avec un environnement virtuel (recommandé)

Depuis la racine du dépôt, sous Windows (PowerShell) :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install pandas requests beautifulsoup4
```

### Sans environnement virtuel

```bash
python -m pip install pandas requests beautifulsoup4
```

## Exécution des programmes

Depuis la racine du dépôt :

```bash
python programmes/collecte/collecter_liens.py
python programmes/collecte/collecter_annonces.py
python programmes/collecte/verifier_donnees.py
```

| Programme | Rôle |
| --- | --- |
| `collecter_liens.py` | Récupérer les liens des concours des trois catégories d'administration. |
| `collecter_annonces.py` | Extraire les informations disponibles sur les fiches et sauvegarder progressivement le dataset. |
| `verifier_donnees.py` | Contrôler la complétude, les doublons, les valeurs manquantes et la cohérence des données sans modifier les CSV. |

La collecte de référence est déjà réalisée. Pour vérifier les fichiers existants, exécuter uniquement :

```bash
python programmes/collecte/verifier_donnees.py
```

En cas d'interruption d'une collecte, conserver les CSV et relancer le programme concerné pour reprendre le travail sans réenregistrer les URL déjà traitées.

## Modélisation et application

Installation complète des dépendances :

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Exécution depuis la racine du dépôt :

```powershell
.\.venv\Scripts\python.exe -m programmes.modelisation.etiquetage
.\.venv\Scripts\python.exe -m programmes.modelisation.entrainement
.\.venv\Scripts\python.exe -m streamlit run application/app.py
.\.venv\Scripts\python.exe -m pytest
```

| Programme | Rôle |
| --- | --- |
| `etiquetage.py` | Proposer une famille professionnelle par fiche (provisoire, à valider dans `donnees/annotation/familles_proposees.csv`). |
| `entrainement.py` | TF-IDF, encodage, séparation train/test, comparaison Chi² / TruncatedSVD, évaluation et sauvegarde du modèle. |
| `recommandation.py` | Score de pertinence d'un concours pour un profil (diplôme, spécialité, ville facultative). |
| `application/app.py` | Tableau de bord Streamlit : profil, filtres, 10 recommandations, liens officiels, statistiques, métriques. |

Le jeu nettoyé `donnees/nettoyees/concours_nettoyes.csv` est utilisé automatiquement dès qu'il existe ; sinon, le jeu brut est lu sans modification. Le code de cette partie a été écrit avec l'aide d'une IA (Claude, Anthropic), puis relu et testé.

## Documentation

- [Méthodologie de collecte](documentation/collecte_donnees.md)
- [Dictionnaire des données](documentation/dictionnaire_donnees.md)
- [Modélisation, recommandation et application](documentation/modelisation.md)

## Limites et suite du projet

Les informations absentes de la structure HTML analysée sont laissées vides. Les PDF ne sont pas analysés ; seules les URL de certains documents identifiés sur les fiches sont enregistrées.

Les traitements de nettoyage, de préparation des données, d'analyse et de modélisation s'effectuent sur des données dérivées en conservant les CSV bruts. La redistribution des données est soumise aux conditions applicables à la source.