# DataLab

**Plateforme interactive de prétraitement anti-data-leakage, de classification supervisée et d'évaluation de modèles.**

Développée dans le cadre du projet de **Data Mining** — Master 1 High Performance Computing (Modélisation & Simulation), USTHB.

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?style=flat-square&logo=flask&logoColor=white)
![Astro](https://img.shields.io/badge/Astro-5.7-BC52EE?style=flat-square&logo=astro&logoColor=white)
![Preact](https://img.shields.io/badge/Preact-10.26-673AB8?style=flat-square&logo=preact&logoColor=white)
![TailwindCSS](https://img.shields.io/badge/Tailwind_CSS-v4-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.6-F7931E?style=flat-square&logo=scikitlearn&logoColor=white)

---

## Aperçu

DataLab unifie l'ensemble du cycle de vie d'un pipeline de Data Mining dans une interface web monoposte servie sur un port unique (`http://127.0.0.1:5000`). L'architecture garantit une séparation stricte entre l'exploration pré-split et l'apprentissage des transformations sur le jeu d'entraînement afin d'éliminer toute fuite de données (*data leakage*).

<p align="center">
  <img src="rapport/assets/screenshots/ui_landing_light.jpg" alt="DataLab — Accueil" width="49%" />
  <img src="rapport/assets/screenshots/ui_explore_light.jpg" alt="DataLab — Exploration" width="49%" />
</p>
<p align="center">
  <img src="rapport/assets/screenshots/ui_classify_tree.jpg" alt="DataLab — Arbre de décision C4.5 / CART" width="49%" />
  <img src="rapport/assets/screenshots/ui_evaluate_light.jpg" alt="DataLab — Évaluation & Courbes ROC" width="49%" />
</p>

---

## Pipeline en 6 étapes

| Étape | Module | Fonctionnalités principales |
| :--- | :--- | :--- |
| **01 / Import** | `io_loader.py` | Import CSV (détection auto d'encodage UTF-8/Latin-1 et séparateur `,`, `;`, `\t`, `\|`), Excel `.xlsx` (validation stricte feuille unique), ARFF (`.arff`, gestion des `?`). Jeux d'essai intégrés (`housing_data2`, `vote.arff`, `diabete.csv`). |
| **02 / Visualisation** | `eda.py` | Aperçu tabulaire paginé, empreinte mémoire, détection automatique d'anomalies (nombres en texte, colonnes d'index, incohérences de casse), résumé des 5 nombres, histogrammes, matrice de corrélation, boxplots IQR et projection PCA 3D. |
| **03 / Prétraitement** | `preprocessing.py` | **Phase A (Pré-Split)** : typage, suppression d'attributs non significatifs (quasi-vides, quasi-constants, colinéaires), déduplication, standardisation catégorielle. **Phase B (Split)** : ratio configurable et stratification. **Phase C (Fit sur Train uniquement)** : imputation, gestion des outliers (IQR/suppression avec boxplots Avant/Après), encodage (`yes/no → 1/0`, Label, One-Hot), normalisation Min-Max / Z-Score sur les variables numériques non encodées. Undo et export CSV. |
| **04 / Classification** | `classifiers.py` | **KNN** (balayage CV=5 de `k`, courbe précision vs `k`), **Naïve Bayes** (`GaussianNB`, `MultinomialNB`, `BernoulliNB`), **C4.5** (`entropy`) et **CART** (`gini`) avec balayage de profondeur et rendu SVG interactif de l'arbre. |
| **05 / Évaluation** | `classifiers.py` | Exactitude, Précision, Rappel, F1-Score, ROC AUC globale et par classe, matrices de confusion brute et normalisée, courbes ROC OvR et tableau comparatif des modèles. |
| **06 / Prédiction** | `app.py` | Formulaire dynamique sur les attributs bruts rejouant automatiquement tout le pipeline appris sur `Train`, avec comparaison multi-modèles, probabilités et tracé du chemin de décision (C4.5 / CART). |

---

## Architecture technique

```text
datalab-mining/
├── backend/
│   ├── app.py                  # Serveur Flask REST (/api/*) + distribution du build statique
│   ├── pyproject.toml          # Dépendances Python 3.12+ gérées via uv
│   ├── core/
│   │   ├── io_loader.py        # Chargement multi-format (CSV, XLSX, ARFF)
│   │   ├── eda.py              # Statistiques descriptives, corrélations et diagnostics
│   │   ├── preprocessing.py    # Pipeline anti-data-leakage (Pré-Split / Split / Fit-Train)
│   │   ├── classifiers.py      # KNN, Naïve Bayes, C4.5, CART, métriques & export SVG
│   │   └── state.py            # Gestion de session et historique Undo
│   ├── samples/                # Jeux de données de référence
│   └── tests/
│       └── test_pipeline.py    # Suite de tests unitaires et d'intégration (pytest)
├── frontend/
│   ├── astro.config.mjs        # Configuration Astro + Preact + Tailwind CSS v4
│   ├── package.json
│   └── src/                    # Composants Islands, thèmes Sombre / Clair, visualisations SVG
├── rapport/
│   ├── rapport.typ             # Source Typst du rapport technique
│   ├── rapport.pdf             # Rapport compilé
│   └── assets/                 # Figures, benchmarks et captures d'écran
└── start.sh                    # Script de lancement unifié
```

---

## Installation et démarrage rapide

### Prérequis

- **Python** ≥ 3.12 avec [`uv`](https://docs.astral.sh/uv/)
- **Node.js** ≥ 20 et `npm`

### Lancement

```bash
# 1. Cloner le dépôt
git clone git@github.com:qubitorium/datalab-mining.git
cd datalab-mining

# 2. Installer les dépendances backend
cd backend && uv sync --python 3.12

# 3. Installer et compiler l'interface Astro
cd ../frontend && npm install && npm run build

# 4. Démarrer l'application (http://127.0.0.1:5000)
cd .. && chmod +x start.sh && ./start.sh
```

---

## Tests et vérifications

```bash
# Tests backend (pipeline de prétraitement, anti-leakage, classifieurs)
cd backend && uv run pytest -v

# Vérification TypeScript / Astro et build de production
cd frontend && npm run check && npm run build
```

---

## Documentation

Le rapport complet d'architecture, de méthodologie et d'expérimentation est disponible dans [`rapport/rapport.pdf`](rapport/rapport.pdf).
