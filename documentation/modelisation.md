# Modélisation, classification, recommandation et application

Partie réalisée par **Joël Kayo Saa** (plan de répartition, §4.3).
Le code a été écrit avec l'aide d'une IA (Claude, Anthropic), puis relu, exécuté et testé.

## 1. Rôle dans le projet

| Entrée | Fournie par | Utilisation |
| --- | --- | --- |
| `donnees/brutes/concours_bruts.csv` | Yassine (collecte) | Lu sans modification tant que le jeu nettoyé n'existe pas. |
| `donnees/nettoyees/concours_nettoyes.csv` | Oussama (nettoyage/EDA) | Utilisé **automatiquement** dès qu'il existe (mêmes noms de colonnes que le jeu brut). |
| `donnees/annotation/familles_proposees.csv` | Équipe (validation) | Colonne `famille_validee` à remplir pour corriger les familles proposées. |

Un autre fichier peut être choisi avec la variable d'environnement `PUBLICCAREER_DONNEES` :

```powershell
$env:PUBLICCAREER_DONNEES = "donnees\nettoyees\mon_fichier.csv"
```

Colonnes minimales attendues : `concours_id`, `url`, `intitule`, `grade`, `nom_poste`,
`specialite`, `administration`, `type_administration`, `type_recrutement`
(et, pour l'application, `date_limite`, `statut`, `nb_postes`, `region`).

## 2. Organisation des fichiers

```text
programmes/modelisation/
├── config.py          # chemins et paramètres (graine, taille du test, seuils)
├── preparation.py     # lecture, texte d'entrée du modèle, dates, échelle
├── etiquetage.py      # familles professionnelles proposées par règles (provisoires)
├── entrainement.py    # TF-IDF, Chi², TruncatedSVD, classificateurs, évaluation
└── recommandation.py  # profil, score de pertinence, top 10
application/app.py     # tableau de bord Streamlit
tests/                 # tests automatiques (pytest)
notebooks/modelisation.ipynb   # parcours pas à pas du pipeline
modeles/classifieur_familles.joblib
rapports/modelisation/  # métriques, matrice de confusion, comparaison Chi²/SVD
```

## 3. Installation

Depuis la racine du dépôt (PowerShell, Python 3.12) :

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Dans VS Code : *Ctrl+Maj+P → Python: Select Interpreter* → `.venv`.

## 4. Exécution

```powershell
# 1. Proposer les familles professionnelles (n'écrase pas une validation déjà saisie)
.\.venv\Scripts\python.exe -m programmes.modelisation.etiquetage
# 2. Entraîner, comparer et évaluer ; sauvegarde le modèle et les rapports
.\.venv\Scripts\python.exe -m programmes.modelisation.entrainement
# 3. Lancer l'application (http://localhost:8501)
.\.venv\Scripts\python.exe -m streamlit run application/app.py
# 4. Lancer les tests
.\.venv\Scripts\python.exe -m pytest
```

## 5. Classes cibles : familles professionnelles

La colonne `famille_label` est vide à la collecte. Six familles sont **proposées** :

| Code | Famille |
| --- | --- |
| `administration_gestion` | Administration, gestion, finance et droit |
| `enseignement_recherche` | Enseignement supérieur et recherche |
| `informatique` | Informatique et numérique |
| `ingenierie_technique` | Ingénierie, BTP et métiers techniques |
| `justice_securite` | Justice, sécurité et ordre public |
| `sante` | Santé |

Règles appliquées dans cet ordre (`etiquetage.py`) :

1. grade déterminant (maître de conférences, infirmier, médecin, police, justice…) ;
2. domaine de la spécialité (génie civil, informatique, gestion…) ;
3. grade générique (ingénieur, administrateur, rédacteur…) ;
4. domaine cité dans l'intitulé du poste ;
5. sinon `non_determine` : la fiche ne sert pas à l'entraînement et c'est le modèle qui la classe.

Résultat sur les 2 000 fiches : 1 758 familles proposées, 242 `non_determine`.

**À faire par l'équipe** : vérifier un échantillon dans `familles_proposees.csv` et remplir
`famille_validee` si une proposition est fausse, puis relancer l'entraînement.
Une validation manuelle est toujours prioritaire sur la règle.

## 6. Protocole d'apprentissage

| Étape | Choix | Justification |
| --- | --- | --- |
| Données | Fiches étiquetées, doublons de texte retirés avant la séparation (173) | Une même fiche ne peut pas être à la fois en train et en test. |
| Séparation | 80 % train / 20 % test, stratifiée, graine 42 | Reproductible ; respecte la proportion des classes. |
| Texte | TF-IDF (mots et bigrammes, `min_df=2`, `sublinear_tf`) sur intitulé + grade + poste + spécialité + administration | Demandé par le cahier des charges. |
| Encodage | One-hot de `type_administration` et `type_recrutement` | Variables catégorielles utiles. |
| Réduction | aucune / Chi² (k = 300, 1 000) / TruncatedSVD (50, 150 composantes) | Comparaison demandée (§5.5). |
| Modèles | Régression logistique, SVM linéaire | Simples, adaptés au texte creux. |
| Déséquilibre | `class_weight="balanced"` | Poids calculés sur le train uniquement. |
| Sélection | Macro-F1 moyen en validation croisée à 5 plis **sur le train** | Le test n'est utilisé qu'une fois. |

Toutes les transformations sont dans un `Pipeline` scikit-learn : elles sont ajustées sur
le train seulement (et sur chaque pli en validation croisée). Un test automatique le vérifie.

## 7. Résultats (exécution du 19/12/2026)

Comparaison en validation croisée (train, 1 268 fiches) — `comparaison_transformations.csv` :

| Réduction | Dimension | Rég. logistique | SVM linéaire |
| --- | ---: | ---: | ---: |
| Aucune | 2 303 | 0,905 | 0,940 |
| Chi² k=300 | 300 | 0,890 | 0,936 |
| **Chi² k=1000** | 1 000 | 0,907 | **0,943** |
| SVD 50 | 50 | 0,863 | 0,895 |
| SVD 150 | 150 | 0,893 | 0,916 |

(Macro-F1 moyen.) Chi² garde les performances avec 2,3 fois moins de variables ; la SVD
compresse beaucoup plus mais perd 3 à 5 points.

Évaluation finale du modèle retenu (Chi² k=1000 + SVM linéaire calibré) sur le **test (317 fiches)** :

| Accuracy | Precision (pond.) | Recall (pond.) | F1 (pond.) | Macro-F1 |
| ---: | ---: | ---: | ---: | ---: |
| 0,937 | 0,938 | 0,937 | 0,937 | 0,954 |

Matrice de confusion : `rapports/modelisation/matrice_confusion.png`. Les confusions
principales sont entre *administration_gestion*, *informatique* et *ingenierie_technique*
(par exemple « gestion de l'informatique », « statistiques » pour un ingénieur).

### Limite importante

Les étiquettes sont produites par des règles de mots-clés appliquées au même texte que
celui lu par le modèle. Ces scores mesurent donc la capacité du modèle à **reproduire
les règles**, pas sa justesse par rapport à une annotation humaine. Ils ne doivent pas
être présentés autrement. Les vrais scores seront obtenus après validation des familles
par l'équipe et un nouvel entraînement.

## 8. Recommandation

Profil : diplôme (obligatoire), spécialité (obligatoire), ville (facultative).

| Composante | Poids | Calcul |
| --- | ---: | --- |
| Spécialité | 0,55 (0,65 sans ville) | Similarité cosinus TF-IDF en n-grammes de caractères (tolère fautes et variantes). |
| Famille | 0,15 | Famille prédite pour la spécialité saisie = famille du concours. |
| Diplôme | 0,20 | Compatibilité **indicative** niveau ↔ échelle du grade (la colonne `diplome` est vide). |
| Ville | 0,10 | Ville trouvée dans l'administration/région (1) ou ville de la même région (0,7). |

Correspondance indicative diplôme → échelles : < Bac : 5-7 ; Bac : 7-8 ; Bac+2 : 8-9 ;
Licence : 10 ; Master/Ingénieur : 11 ; Doctorat : 11 et postes de maître de conférences.
Cette grille est une approximation : seule l'annonce officielle fait foi.

Les 10 meilleurs résultats sont affichés, avec : lien de l'annonce officielle, arrêté,
site de dépôt, date limite (signalée si dépassée), date de collecte, famille (et
confiance si elle est prédite) et un avertissement si la pertinence est faible.

## 9. Application Streamlit

- **Navigation** : barre fixée en bas de l'écran, avec icône et libellé (Accueil, Concours,
  Statistiques, Modèle), aux couleurs du thème clair ou sombre.
- **Accueil (recommandations)** : formulaire de profil validé, top 10 trié.
- **Concours** : tableau des fiches filtrées avec lien officiel.
- **Statistiques** : chiffres et graphiques (Matplotlib) calculés sur les fiches filtrées.
- **Modèle** : métriques, matrice de confusion, comparaison Chi²/SVD et avertissement.
- **Filtres** : statut (par défaut « Annonce »), type d'administration, famille
  (un filtre vide = toutes les valeurs), masquer les dates dépassées.
- **Mobile** : la barre latérale défile au doigt (CSS `100dvh`, `touch-action: pan-y`) et les
  filtres vides par défaut évitent de longues listes qui bloquaient le défilement.

## 10. Tests (19 tests, tous réussis)

`tests/test_modelisation.py` couvre la recette du cahier des charges (§10) pour cette partie :
dates et échelles, fichier brut non modifié, règles de familles, priorité de la validation
manuelle, absence de doublons et de fuite train/test, modèle et métriques sauvegardés,
profil (diplôme et spécialité requis, ville facultative), tri, URL, dates dépassées,
prise en compte du diplôme et de la ville.

Tests manuels de l'interface (navigateur) : formulaire vide refusé ; profil
« Bac+2 / développement informatique / Agadir » → postes de technicien en informatique ;
filtre « masquer les dates dépassées » → 19 annonces ouvertes ; onglets Statistiques et
Modèle affichés sans erreur.

## 11. Limites et suite

- Familles provisoires à valider (voir §5 et §7).
- `diplome` et `ville` sont vides dans la collecte : diplôme approché par l'échelle,
  ville recherchée dans le nom de l'administration et la région.
- Les données datent du 2 décembre 2026 : beaucoup de dates limites sont dépassées.
- Une fois le jeu nettoyé d'Oussama disponible, relancer les étapes 1 et 2 du §4 et mettre
  à jour les chiffres du §7.
