# Dictionnaire des données

Le projet PublicCareer AI utilise deux fichiers CSV bruts, issus du portail marocain de l'emploi public. Les fichiers sont enregistrés en UTF-8 avec marqueur BOM lors de leur création. Une ligne représente un lien de fiche dans le premier fichier et une fiche extraite dans le second.

Les types indiqués ci-dessous décrivent la nature logique des valeurs, un fichier CSV ne stocke pas de types Python. Pendant la lecture des données brutes, les programmes peuvent les traiter comme des chaînes de caractères avant toute conversion.

## 1. Fichier des liens

Chemin : `donnees/brutes/liens_concours.csv`

Dimensions de référence : 2 000 lignes de données × 5 colonnes, hors en-tête.

| Colonne | Type logique | Description |
| --- | --- | --- |
| `url` | Texte / URL | Adresse absolue de la fiche de concours. Unique dans le fichier. |
| `intitule` | Texte | Intitulé affiché sur la carte de concours. |
| `statut` | Texte | Statut affiché sur la carte au moment de la collecte. |
| `filtre` | Catégorie | Valeur du filtre du site : `service_etat`, `collec` ou `etab_publics`. |
| `type_administration` | Catégorie | Catégorie d'administration correspondant au filtre utilisé. |

La colonne `url` permet de relier ce fichier au dataset principal.

## 2. Dataset principal

Chemin : `donnees/brutes/concours_bruts.csv`

Dimensions de référence : 2 000 lignes de données × 28 colonnes, hors en-tête.

Les colonnes sont présentées dans l'ordre de création du CSV.

| Nº | Colonne | Type logique | Description |
| ---: | --- | --- | --- |
| 1 | `concours_id` | Texte | Identifiant de la fiche, extrait de la dernière partie de son URL. |
| 2 | `code_concours` | Texte | Référence officielle du concours, telle qu'affichée sur le portail. |
| 3 | `url` | Texte / URL | Adresse absolue de la fiche source. |
| 4 | `source` | Texte | Site d'origine : `emploi-public.ma`. |
| 5 | `type_administration` | Catégorie | Services de l'État, Collectivités territoriales ou Établissements et entreprises publics. |
| 6 | `administration` | Texte | Nom de l'organisme qui recrute. |
| 7 | `intitule` | Texte | Intitulé de la fiche, avec recours à l'intitulé de la carte si nécessaire. |
| 8 | `grade` | Texte | Grade ou échelle de recrutement lorsque renseigné. |
| 9 | `nom_poste` | Texte | Nom du poste à pourvoir lorsque cette information est présentée séparément du grade. |
| 10 | `specialite` | Texte | Spécialité ou spécialités indiquées pour le concours. |
| 11 | `diplome` | Texte | Diplôme requis, uniquement lorsqu'il est identifiable dans les champs HTML analysés. |
| 12 | `nb_postes` | Entier positif | Nombre de postes annoncé ; conservé au format brut dans le CSV. |
| 13 | `type_recrutement` | Catégorie | Type de procédure de recrutement renseigné sur la fiche. |
| 14 | `region` | Texte | Région ou régions d'affectation indiquées. |
| 15 | `ville` | Texte | Ville ou villes d'affectation indiquées. |
| 16 | `date_publication` | Date (texte brut) | Date de publication affichée sur le portail. |
| 17 | `date_limite` | Date / heure (texte brut) | Date limite de dépôt des candidatures, éventuellement accompagnée d'une heure. |
| 18 | `date_concours` | Date (texte brut) | Date du concours ou de l'examen indiquée. |
| 19 | `statut` | Catégorie | Statut affiché sur la fiche ou, à défaut, statut récupéré depuis la carte. |
| 20 | `type_depot` | Catégorie | Modalité de dépôt de candidature : par exemple dépôt papier ou en ligne. |
| 21 | `url_depot` | Texte / URL | Adresse ou adresses du site de dépôt de candidature reconnues. |
| 22 | `url_arrete` | Texte / URL | Adresse du fichier d'arrêté de concours lorsque son lien est présent et reconnu. |
| 23 | `informations_supplementaires` | Texte | Informations complémentaires explicitement renseignées dans la description. |
| 24 | `documents_joints` | JSON (texte) | Liste des documents joints reconnus, avec leur titre et leur URL. |
| 25 | `autres_informations` | JSON (texte) | Champs ou textes non associés à une colonne prédéfinie, rencontrés dans les éléments HTML analysés. |
| 26 | `date_collecte` | Date / heure ISO 8601 | Horodatage UTC de l'extraction de la fiche. |
| 27 | `famille_label` | Catégorie | Famille professionnelle destinée à l'annotation et à la classification ultérieures. Vide à la collecte. |
| 28 | `annotation_status` | Catégorie | État de l'annotation, initialisé à `non_annote`. |

## 3. Conventions de stockage

- Les valeurs manquantes sont conservées sous forme de cellules vides dans le CSV brut. Lors d'une analyse avec Pandas, elles peuvent être représentées par `NaN` ou `pd.NA`.
- Les dates textuelles provenant du portail et les libellés métiers ne sont pas normalisés à cette étape.
- Lorsqu'un champ accepte plusieurs valeurs distinctes, celles-ci peuvent être séparées par ` ; `.
- Les champs JSON restent des chaînes de caractères dans le CSV. Ils peuvent être interprétés ultérieurement à l'aide de `json.loads`, uniquement si la cellule est renseignée.
- Les URL des documents ne contiennent pas le texte des PDF. Seul le lien est enregistré.
- Les identifiants et les codes de concours doivent être traités comme du texte, et non comme des nombres.
- Une cellule vide ne doit pas être remplacée par une information déduite ou inventée dans le fichier brut.

### Exemple de structure de documents joints

Exemple illustratif, sans URL réelle :

```json
[
  {"titre": "Document complémentaire", "url": "https://example.org/document.pdf"}
]
```

### Exemple de structure des autres informations

Exemple illustratif :

```json
[
  {"section": "Description", "libelle": "Autre champ", "valeur": "Valeur affichée"}
]
```

Un élément peut également contenir les clés `section` et `texte` lorsqu'aucun libellé distinct n'a été identifié.

## 4. Règles de cohérence

- `concours_id` et `url` identifient une fiche de manière unique dans le dataset de référence.
- Chaque URL du dataset principal correspond à une URL du fichier des liens.
- L'identifiant doit correspondre à la dernière partie de l'URL.
- Le type d'administration doit être cohérent avec la catégorie collectée.
- Lorsqu'il est renseigné, le nombre de postes doit représenter un entier strictement positif.
- Une fiche peut disposer d'un nom de poste à la place d'un grade.
- Les statuts peuvent correspondre à plusieurs étapes du recrutement, pas uniquement aux avis initiaux.

## 5. Utilisation pour la phase suivante

Les données brutes constituent une référence à conserver. Les transformations (conversion des dates, traitement des valeurs manquantes, harmonisation, filtrage des statuts, annotation et sélection des variables) sont effectuées dans des fichiers dérivés, sans écraser les CSV d'origine.

Les colonnes `diplome`, `ville`, `autres_informations` et `famille_label` sont entièrement vides dans le bilan de la collecte. Leur traitement ou leur éventuelle exclusion des analyses doit être justifié selon les besoins du projet.
