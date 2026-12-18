# Collecte des données

## 1. Objectif

La collecte constitue la première étape du projet PublicCareer AI. Elle vise à constituer un dataset de concours de recrutement de la fonction publique marocaine à partir du portail [Emploi Public](https://www.emploi-public.ma/fr/concours-liste).

Le périmètre couvre trois catégories :

- Services de l'État ;
- Collectivités territoriales ;
- Établissements et entreprises publics.

L'objectif retenu est de collecter 2 000 liens uniques de fiches de concours, puis d'extraire les informations disponibles sur ces fiches. La collecte est ponctuelle : les données obtenues décrivent le contenu accessible au moment de l'extraction et ne constituent pas une mise à jour permanente du portail.

## 2. Outils utilisés

Les programmes sont écrits en Python et utilisent trois bibliothèques externes.

| Bibliothèque | Utilité |
| --- | --- |
| Requests | Envoyer les requêtes HTTP au portail et récupérer ses réponses. |
| Beautiful Soup (beautifulsoup4) | Analyser le HTML et accéder aux balises contenant les informations recherchées. |
| Pandas | Lire et écrire les fichiers CSV et vérifier les données. |

Les modules Python standards `time`, `json` et `urllib.parse` permettent notamment de temporiser les requêtes, de représenter les informations structurées et de traiter les URL. Ils ne nécessitent pas d'installation supplémentaire.

### Installation avec un environnement virtuel (recommandée)

Depuis la racine du dépôt, sous Windows (PowerShell) :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install pandas requests beautifulsoup4
```

Si PowerShell n'autorise pas l'activation, il est possible d'utiliser directement l'interpréteur de l'environnement, sans modifier la politique d'exécution :

```powershell
.\.venv\Scripts\python.exe -m pip install pandas requests beautifulsoup4
```

### Installation sans environnement virtuel

```bash
python -m pip install pandas requests beautifulsoup4
```

Vérifier l'installation :

```bash
python --version
python -m pip show pandas requests beautifulsoup4
```

## 3. Méthodologie

### 3.1. Collecte des liens

Le programme `programmes/collecte/collecter_liens.py` récupère les fiches proposées sur la page des concours.

L'analyse des requêtes du portail permet d'identifier le point d'accès `/fr/loadCardsConcours` et les trois valeurs du filtre `stat` :

| Valeur du filtre | Catégorie |
| --- | --- |
| `service_etat` | Services de l'État |
| `collec` | Collectivités territoriales |
| `etab_publics` | Établissements et entreprises publics |

Les réponses contiennent des fragments HTML représentant des cartes de concours. Le programme parcourt les catégories à tour de rôle et utilise l'index de pagination, augmenté par lots de trois cartes.

Les principaux sélecteurs utilisés sont :

| Sélecteur | Information |
| --- | --- |
| `div.s-item a.card[href]` | Carte et lien vers la fiche |
| `.card-title` | Intitulé de la fiche |
| `.card-type` | Statut affiché sur la carte |

Les liens relatifs sont convertis en URL absolues et les URL sont contrôlées et dédupliquées. Les données sont enregistrées dans `donnees/brutes/liens_concours.csv`.

### 3.2. Extraction des informations

Le programme `programmes/collecte/collecter_annonces.py` lit les liens collectés et consulte chaque fiche.

Il exploite principalement les sections « Détail de l'annonce » et « Description », identifiées à partir de la structure HTML de la page.

| Sélecteur ou balise | Information recherchée |
| --- | --- |
| `div.overlay h1` | Intitulé |
| `#read_content` | Zone principale |
| `div.s-content-box:not(.s-content-result):not(.full)` | Section de détail |
| `h3.h4` et `span` | Libellés et valeurs du détail |
| `div.s-content-box.full:not(.details-contact)` | Section de description |
| `ul > li`, `span` et `strong` | Libellés et valeurs de la description |
| `.announcement-code` | Code du concours |
| `nav.nav-pills .nav-link.active` | Statut affiché sur la fiche |
| `a[href]` dans le champ de dépôt | URL de candidature |
| Liens vers `/concours/download/arrete/` | URL de l'arrêté |
| Liens vers `/concours/download/fichiers_att/` | Documents joints reconnus |

Les correspondances entre les libellés du site et les colonnes du dataset sont définies dans les dictionnaires `LIBELLES_DETAILS` et `LIBELLES_DESCRIPTION`.

Les champs inconnus rencontrés dans les éléments analysés peuvent être conservés dans `autres_informations`. Les liens des documents joints reconnus sont enregistrés sous forme de données JSON dans le CSV.

Les PDF ne sont ni téléchargés ni analysés. Les informations du dossier de candidature qui ne figurent que dans ces documents ne font donc pas partie de cette extraction.

Le résultat est enregistré dans `donnees/brutes/concours_bruts.csv`, composé de 28 colonnes. Le [dictionnaire des données](dictionnaire_donnees.md) en décrit le contenu.

### 3.3. Sauvegarde progressive et reprise

Les résultats sont enregistrés au fur et à mesure, et non uniquement à la fin du programme. Une coupure Internet a interrompu l'extraction après 1 980 fiches ; les lignes déjà écrites ont été conservées. Après le rétablissement de la connexion, le programme a repris l'extraction des liens restants, jusqu'à 2 000 fiches.

Lors d'une reprise :

1. Conserver les CSV existants et vérifier que la connexion est rétablie.
2. Relancer le programme concerné depuis la racine du dépôt.
3. Le programme lit les résultats existants et évite d'enregistrer à nouveau les URL déjà collectées.
4. Pour l'extraction des fiches, seules les URL absentes du CSV de sortie sont traitées.

La collecte des liens peut reparcourir des lots déjà consultés avant de trouver des URL nouvelles. Le délai entre les requêtes de la collecte est de cinq secondes. En cas d'erreur persistante, ne pas multiplier inutilement les requêtes.

### 3.4. Vérification

Le programme `programmes/collecte/verifier_donnees.py` contrôle notamment :

- le nombre de liens, de fiches et de colonnes ;
- les identifiants, codes et URL manquants ou dupliqués ;
- la correspondance entre les liens collectés et les fiches extraites ;
- la cohérence des identifiants dans les URL ;
- la présence d'un grade ou d'un nom de poste ;
- la répartition par catégorie ;
- la validité des nombres de postes renseignés ;
- le nombre et le pourcentage de valeurs manquantes par colonne.

Ce programme sert à établir un diagnostic. Il ne nettoie ni ne modifie les fichiers CSV.

## 4. Exécution

Les commandes doivent être lancées depuis la racine du dépôt. Pour une nouvelle collecte, le dossier `donnees/brutes/` doit exister.

```bash
python programmes/collecte/collecter_liens.py
python programmes/collecte/collecter_annonces.py
python programmes/collecte/verifier_donnees.py
```

En cas d'utilisation d'un environnement virtuel non activé sous Windows, remplacer `python` par `.\.venv\Scripts\python.exe`.

**La collecte de référence étant terminée, seule la commande de vérification est nécessaire pour contrôler à nouveau les fichiers existants.** Ne pas supprimer les CSV ou relancer une collecte pour reproduire exactement le jeu de données : le contenu du portail peut évoluer.

## 5. Résultats de la collecte de référence

Les chiffres ci-dessous correspondent au bilan de la collecte communiqué lors des vérifications du projet.

| Indicateur | Résultat |
| --- | ---: |
| Liens collectés | 2 000 |
| Colonnes du fichier des liens | 5 |
| Fiches extraites | 2 000 |
| Colonnes du dataset principal | 28 |
| Doublons d'identifiants | 0 |
| Doublons d'URL | 0 |
| Doublons de codes de concours | 0 |
| Liens sans fiche | 0 |
| Fiches sans lien source | 0 |
| Incohérences d'identifiant et d'URL | 0 |
| Fiches sans grade ni nom de poste | 0 |
| Nombres de postes renseignés invalides | 0 |

### Répartition par catégorie

| Catégorie | Nombre de fiches |
| --- | ---: |
| Services de l'État | 672 |
| Collectivités territoriales | 663 |
| Établissements et entreprises publics | 665 |
| **Total** | **2 000** |

### Répartition par statut

| Statut (libellé synthétique) | Nombre de fiches |
| --- | ---: |
| Résultat | 994 |
| Annonce | 579 |
| Convocation écrite | 220 |
| Convocation orale | 112 |
| Désistement | 50 |
| Annulé | 45 |
| **Total** | **2 000** |

La collecte porte sur les fiches de concours, quel que soit leur stade de recrutement. Les 2 000 fiches ne correspondent donc pas exclusivement à des avis initiaux de recrutement ou à des concours encore ouverts.

## 6. Valeurs manquantes et limites

Les champs absents ou non extraits restent vides dans les données brutes. Une valeur vide ne signifie pas nécessairement que l'information n'existe pas : elle peut être absente du HTML, présente dans un document PDF, ou située dans une structure non couverte par les sélecteurs.

- `diplome` et `ville` ne sont pas renseignés dans le bilan des données collectées. Le diplôme peut notamment figurer dans l'arrêté ou un autre document plutôt que dans la description HTML.
- `autres_informations` est vide dans ce même bilan ; ce constat ne garantit pas que toutes les sections possibles du site sont couvertes.
- Deux URL d'arrêtés manquantes ont été examinées manuellement. La première fiche ne proposait aucun PDF ; la seconde présentait des PDF de convocation et de résultat, mais aucun arrêté de concours. L'absence d'arrêté est donc confirmée pour ces deux fiches.
- `famille_label` reste vide et `annotation_status` est initialisé à `non_annote` : l'annotation relève d'une étape ultérieure.

Les liens de candidature et les liens des documents représentent les destinations indiquées sur les fiches. Leur disponibilité future et le contenu de leurs documents ne sont pas garantis.

Les données brutes ne doivent pas être présentées comme exhaustives à l'échelle de l'ensemble des recrutements publics marocains. L'échantillon dépend du périmètre, de la pagination et de l'état du portail pendant la collecte.

## 7. Transmission à la phase suivante

Les deux CSV de référence sont conservés sans transformation. Le nettoyage, le traitement des valeurs manquantes, l'harmonisation des libellés et des dates, la sélection des statuts utiles et l'analyse exploratoire relèvent de la phase suivante.

Les traitements ultérieurs doivent être réalisés sur une copie ou un nouveau fichier, afin de préserver les données brutes et leur traçabilité. Avant de partager les CSV, vérifier les conditions de redistribution du portail et l'absence de données personnelles à exclure.
