// ============================================================================
// DataLab — Monographie Technique & Rapport de Projet Final Data Mining
// Master 1 High Performance Computing (HPC) — USTHB (2025–2026)
// Compilé avec Typst 0.15 (--font-path rapport/fonts)
// ============================================================================

// --- Design Tokens (Swiss Archival Glass Light — matching DataLab Light Theme) ---
#let navy      = rgb("#0A192F")
#let ink-sec   = rgb("#4B5D73")
#let ink-muted = rgb("#6B7C93")
#let cobalt    = rgb("#1D5BFF")
#let teal      = rgb("#0D9488")
#let amber     = rgb("#D97706")
#let crimson   = rgb("#DC2626")
#let rule-c    = rgb("#D5DDE6")
#let wash      = rgb("#F3F5F8")
#let recessed  = rgb("#EBF0F5")
#let soft-blue = rgb("#EEF4FF")
#let soft-teal = rgb("#ECFDF5")

#set document(
  title: "DataLab — IHM pour le Prétraitement et la Classification des Données",
  author: "Boubaha Abdelmalek (222231371007) — Master 1 HPC Groupe 02, USTHB",
  keywords: ("Data Mining", "DataLab", "Anti-Data-Leakage", "Flask", "Astro", "KNN", "Naïve Bayes", "C4.5", "CART", "PCA"),
)

#set page(
  paper: "a4",
  margin: (top: 25mm, bottom: 23mm, left: 20mm, right: 20mm),
  header: context {
    if counter(page).get().first() > 1 [
      #set text(font: "IBM Plex Mono", size: 7.2pt, fill: ink-muted)
      #grid(
        columns: (1fr, auto),
        [DATALAB — PROJET FINAL DATA MINING (M1 HPC / USTHB)],
        [MODÉLISATION & SIMULATION · 2025–2026],
      )
      #v(4.5pt)
      #line(length: 100%, stroke: 0.6pt + rule-c)
    ]
  },
  footer: context {
    if counter(page).get().first() > 1 [
      #line(length: 100%, stroke: 0.6pt + rule-c)
      #v(4.5pt)
      #set text(font: "IBM Plex Mono", size: 7.2pt, fill: ink-muted)
      #grid(
        columns: (1fr, auto),
        [FACULTÉ D'INFORMATIQUE — USTHB · REMIS LE 12 DÉCEMBRE 2026],
        [PAGE #counter(page).display("01 / 01", both: true)],
      )
    ]
  },
)

#set text(
  font: ("IBM Plex Sans", "Noto Sans"),
  size: 9.5pt,
  fill: navy,
  lang: "fr",
  number-width: "tabular",
)

#set par(
  justify: true,
  leading: 0.72em,
  spacing: 1.15em,
)

#set list(indent: 12pt, body-indent: 7pt, spacing: 0.8em)
#set enum(indent: 12pt, body-indent: 7pt, spacing: 0.8em)

// --- Typographic Hierarchy ---
#set heading(numbering: "1.1")

#show heading.where(level: 1): it => {
  v(10pt)
  block(breakable: false, width: 100%)[
    #if it.numbering != none {
      let n = counter(heading).get().first()
      let pad = if n < 10 { "0" + str(n) } else { str(n) }
      grid(
        columns: (auto, 1fr),
        gutter: 8pt,
        align: horizon,
        box(
          fill: soft-blue,
          stroke: 0.6pt + cobalt,
          inset: (x: 6.5pt, y: 2.5pt),
          radius: 2pt,
          text(font: "IBM Plex Mono", size: 7.6pt, fill: cobalt, weight: "bold")[#pad],
        ),
        text(font: "IBM Plex Mono", size: 7.8pt, fill: ink-muted, weight: "semibold", tracking: 0.1em)[SECTION #pad],
      )
      v(6pt)
    }
    #text(font: ("Archivo", "IBM Plex Sans"), size: 16pt, fill: navy, weight: "bold", tracking: -0.02em)[#it.body]
    #v(6pt)
    #line(length: 100%, stroke: 1.1pt + navy)
    #v(8pt)
  ]
}

#show heading.where(level: 2): it => {
  v(12pt)
  block(breakable: false, width: 100%)[
    #text(font: ("Archivo", "IBM Plex Sans"), size: 11.4pt, fill: navy, weight: "bold", tracking: -0.01em)[
      #if it.numbering != none {
        text(font: "IBM Plex Mono", size: 9.6pt, fill: cobalt)[#counter(heading).display("1.1")  ]
      }
      #it.body
    ]
    #v(4pt)
  ]
}

#show heading.where(level: 3): it => {
  v(9pt)
  block(breakable: false)[
    #text(font: "IBM Plex Mono", size: 8.7pt, fill: ink-sec, weight: "bold")[#it.body]
    #v(3.5pt)
  ]
}

// --- Inline & Block Code (Light Archival Aesthetic) ---
#show raw.where(block: false): it => box(
  fill: rgb("#EEF2F7"),
  inset: (x: 3.2pt, y: 1pt),
  radius: 2pt,
  text(font: "IBM Plex Mono", size: 8.1pt, fill: navy, it),
)

#show raw.where(block: true): it => block(
  width: 100%,
  fill: wash,
  inset: (x: 13pt, y: 11pt),
  radius: (right: 3pt),
  stroke: (left: 2.6pt + cobalt, top: 0.5pt + rule-c, right: 0.5pt + rule-c, bottom: 0.5pt + rule-c),
  breakable: false,
  text(font: "IBM Plex Mono", size: 7.9pt, fill: navy, it),
)

// --- Editorial Components ---
#let callout(title, body, accent: cobalt, bg: wash) = block(
  width: 100%,
  fill: bg,
  inset: (x: 13pt, y: 11pt),
  radius: (right: 3pt),
  stroke: (left: 2.8pt + accent, top: 0.5pt + rule-c, right: 0.5pt + rule-c, bottom: 0.5pt + rule-c),
  breakable: false,
)[
  #text(font: "IBM Plex Mono", size: 7.7pt, weight: "bold", fill: accent, tracking: 0.07em)[#title]
  #v(5pt)
  #set text(size: 9pt, fill: navy)
  #set par(leading: 0.70em, spacing: 0.9em)
  #body
]

#let eq-box(label, eq) = block(
  width: 100%,
  fill: wash,
  inset: (x: 14pt, y: 10pt),
  radius: 3pt,
  stroke: 0.5pt + rule-c,
  breakable: false,
)[
  #grid(
    columns: (1fr, auto),
    align: (center + horizon, right + horizon),
    [#set text(size: 9.6pt, fill: navy); #eq],
    text(font: "IBM Plex Mono", size: 7.5pt, fill: ink-muted)[(#label)],
  )
]

// Airy Swiss print table — strips raw pill boxes completely via it.text for crisp typography!
#let data-table(columns: auto, align: left, ..args) = {
  v(4pt)
  block(width: 100%)[
    #set text(size: 8.3pt)
    #set par(leading: 0.65em, justify: false)
    #show raw.where(block: false): it => text(font: "IBM Plex Mono", size: 7.7pt, fill: navy, it.text)
    #table(
      columns: columns,
      align: align,
      stroke: (x, y) => (
        bottom: if y == 0 { 1.1pt + navy } else { 0.45pt + rule-c },
        top: if y == 0 { 0.6pt + rule-c } else { none },
      ),
      fill: (x, y) => if y == 0 { wash } else if calc.rem(y, 2) == 0 { rgb("#FAFBFC") } else { white },
      inset: (x: 7pt, y: 5.5pt),
      ..args
    )
  ]
  v(4pt)
}

#let kpi-card(label, value, sub, accent: cobalt) = box(
  width: 100%,
  fill: white,
  inset: (x: 9pt, y: 8.5pt),
  radius: 3pt,
  stroke: (top: 2pt + accent, left: 0.5pt + rule-c, right: 0.5pt + rule-c, bottom: 0.5pt + rule-c),
)[
  #text(font: "IBM Plex Mono", size: 6.8pt, fill: ink-muted, tracking: 0.06em)[#label]
  #v(3pt)
  #text(font: ("Archivo", "IBM Plex Sans"), size: 14pt, weight: "bold", fill: navy)[#value]
  #v(2pt)
  #text(size: 7.4pt, fill: ink-sec)[#sub]
]

#let ui-frame(path, caption, width: 100%) = {
  v(4pt)
  figure(
    block(
      width: width,
      radius: 4pt,
      clip: true,
      stroke: 0.7pt + rule-c,
      image(path, width: 100%),
    ),
    caption: text(size: 8.2pt, fill: ink-sec)[#caption],
    supplement: [Figure],
  )
  v(4pt)
}

#let vec-figure(path, caption, width: 100%) = {
  v(4pt)
  figure(
    block(
      width: width,
      radius: 4pt,
      clip: true,
      stroke: 0.6pt + rule-c,
      image(path, width: 100%),
    ),
    caption: text(size: 8.2pt, fill: ink-sec)[#caption],
    supplement: [Figure],
  )
  v(4pt)
}

#show figure.caption: it => {
  v(5pt)
  align(left)[
    #set par(leading: 0.64em)
    #text(font: "IBM Plex Mono", size: 7.6pt, weight: "bold", fill: cobalt)[
      #it.supplement #context it.counter.display(it.numbering) —
    ]
    #text(size: 8.2pt, fill: ink-sec)[#it.body]
  ]
}

// ============================================================================
// PAGE DE GARDE — SWISS ARCHIVAL GLASS LIGHT (1 PAGE EXACTE)
// ============================================================================
#page(margin: 0mm, header: none, footer: none)[
  // Liseré supérieur Cobalt / Teal
  #grid(
    columns: (3fr, 1fr),
    rect(width: 100%, height: 3pt, fill: cobalt),
    rect(width: 100%, height: 3pt, fill: teal),
  )

  // Bandeau architectural supérieur Swiss Archival Light
  #block(
    width: 100%,
    fill: wash,
    inset: (top: 10mm, bottom: 9.5mm, left: 20mm, right: 20mm),
    stroke: (bottom: 0.7pt + rule-c),
  )[
    #grid(
      columns: (1fr, auto),
      align: (left, right),
      [
        #text(font: "IBM Plex Mono", size: 7.3pt, fill: ink-sec, tracking: 0.08em)[
          UNIVERSITÉ DES SCIENCES ET DE LA TECHNOLOGIE HOUARI BOUMEDIÈNE\
          FACULTÉ D'INFORMATIQUE · MASTER 1 HIGH PERFORMANCE COMPUTING (HPC)
        ]
      ],
      [
        #box(
          fill: white,
          stroke: 0.6pt + rule-c,
          inset: (x: 9pt, y: 3.5pt),
          radius: 2pt,
          text(font: "IBM Plex Mono", size: 7.3pt, fill: cobalt, weight: "bold")[ANNÉE 2025–2026],
        )
      ],
    )
    #v(9pt)
    #line(length: 100%, stroke: 0.6pt + rule-c)
    #v(11pt)

    #text(font: "IBM Plex Mono", size: 7.8pt, fill: cobalt, weight: "bold", tracking: 0.14em)[
      RAPPORT DE PROJET FINAL · MODÉLISATION & SIMULATION (DATA MINING)
    ]
    #v(6pt)
    #text(font: ("Archivo", "IBM Plex Sans"), size: 29pt, weight: "bold", fill: navy, tracking: -0.03em)[
      DataLab
    ]
    #v(3pt)
    #text(font: ("Archivo", "IBM Plex Sans"), size: 14.8pt, weight: "semibold", fill: navy, tracking: -0.015em)[
      Interface Homme-Machine pour le Prétraitement\
      et la Classification Supervisée des Données
    ]
    #v(7pt)
    #set par(leading: 0.66em)
    #text(size: 9pt, fill: ink-sec)[
      Atelier scientifique full-stack à architecture modulaire imposant une séparation stricte Pré-Split / Post-Split (_Zero Data Leakage_), une exploration visuelle interactive, quatre moteurs de classification supervisée, une projection latente ACP 2D/3D et une inférence temps réel.
    ]
  ]

  // Corps de la couverture
  #pad(x: 20mm, top: 8mm, bottom: 9mm)[
    // Bandeau KPI du projet
    #grid(
      columns: (1fr, 1fr, 1fr, 1fr, 1fr),
      gutter: 6.5pt,
      kpi-card("PIPELINE", "06", "Étapes guidées", accent: cobalt),
      kpi-card("MODÈLES", "04", "KNN · NB · C4.5 · CART", accent: teal),
      kpi-card("FORMATS", "08", "CSV · XLSX · ARFF · ZIP", accent: amber),
      kpi-card("DATA LEAKAGE", "0%", "Fit Train exclusif", accent: teal),
      kpi-card("API REST", "24", "Routes Flask testées", accent: navy),
    )

    #v(9pt)

    // Aperçu visuel centré — Thème Swiss Archival Light
    #align(center)[
      #block(
        width: 73%,
        radius: 4pt,
        clip: true,
        stroke: 0.8pt + rule-c,
        image("assets/screenshots/ui_landing_light.jpg", width: 100%),
      )
      #v(4pt)
      #text(font: "IBM Plex Mono", size: 6.8pt, fill: ink-muted)[
        CAPTURE RÉELLE — PORTAIL DATALAB (SWISS ARCHIVAL GLASS LIGHT · HTTP:\/\/127.0.0.1:5000)
      ]
    ]

    #v(9pt)
    #line(length: 100%, stroke: 0.6pt + rule-c)
    #v(8pt)

    // Bloc Auteur & Périmètre Technique (sans boîtes parasites, aéré)
    #grid(
      columns: (1fr, 1.15fr),
      gutter: 18pt,
      [
        #text(font: "IBM Plex Mono", size: 7.4pt, fill: cobalt, weight: "bold", tracking: 0.08em)[
          AUTEUR DU PROJET — M1 HPC · GROUPE 02
        ]
        #v(5pt)
        #set text(size: 8.5pt, fill: navy)
        #show raw.where(block: false): it => text(font: "IBM Plex Mono", size: 7.9pt, fill: navy, it.text)
        #table(
          columns: (auto, 1fr),
          stroke: (x, y) => (bottom: 0.4pt + rule-c, top: none, left: none, right: none),
          inset: (x: 3pt, y: 4pt),
          text(font: "IBM Plex Mono", size: 7.4pt, fill: ink-muted)[Étudiant], [*Boubaha Abdelmalek*],
          text(font: "IBM Plex Mono", size: 7.4pt, fill: ink-muted)[Matricule], [`222231371007`],
          text(font: "IBM Plex Mono", size: 7.4pt, fill: ink-muted)[Formation], [Master 1 HPC — Groupe 02],
          text(font: "IBM Plex Mono", size: 7.4pt, fill: ink-muted)[Établiss.], [USTHB · Faculté d'Informatique],
        )
      ],
      [
        #text(font: "IBM Plex Mono", size: 7.4pt, fill: cobalt, weight: "bold", tracking: 0.08em)[
          PÉRIMÈTRE TECHNOLOGIQUE & LIVRABLES
        ]
        #v(5pt)
        #set text(size: 8pt, fill: navy)
        #show raw.where(block: false): it => text(font: "IBM Plex Mono", size: 7.5pt, fill: navy, it.text)
        #table(
          columns: (auto, 1fr),
          stroke: (x, y) => (bottom: 0.4pt + rule-c, top: none, left: none, right: none),
          inset: (x: 3pt, y: 4pt),
          text(font: "IBM Plex Mono", size: 7.3pt, fill: ink-muted)[Backend], [Python 3.12 (`uv`), Flask, Scikit-Learn, Pandas, SciPy],
          text(font: "IBM Plex Mono", size: 7.3pt, fill: ink-muted)[Frontend], [Astro 5, Preact Islands, Tailwind v4, SVG/Canvas],
          text(font: "IBM Plex Mono", size: 7.3pt, fill: ink-muted)[Qualité], [Suite `pytest` (5/5), `astro check`, 4 benchmarks],
          text(font: "IBM Plex Mono", size: 7.3pt, fill: ink-muted)[Soutenance], [Dépôt GitHub *12/12/2026* · Oral *13/12/2026*],
        )
      ],
    )
  ]
]

// ============================================================================
// SYNTHÈSE EXÉCUTIVE & SOMMAIRE AÉRÉ
// ============================================================================
#callout(
  "SYNTHÈSE EXÉCUTIVE DU PROJET",
  [
    *DataLab* est un atelier web de fouille de données conçu pour unifier, industrialiser et rendre auditables toutes les étapes de la chaîne d'apprentissage supervisé étudiées en Master 1 HPC (TP1, TP2 et TP3). Servi sur un port unique (`http://127.0.0.1:5000`), il associe un moteur scientifique *Python 3.12 / Flask* à une interface réactive *Astro + Preact* dotée d'un double thème (*Swiss Archival Glass Light* & *Obsidian Atelier Dark*) et de visualisations vectorielles SVG/Canvas sans dépendance graphique lourde.

    Son apport méthodologique central est un *Bouclier Anti-Data-Leakage* implémenté par machine à états : aucune statistique (médiane, moyenne, mode, bornes IQR, encodeur, scaler ou composantes ACP) ne peut être estimée avant le verrouillage de la séparation stratifiée `Train/Test`. L'application a été validée par une suite de tests automatisés (`5/5` tests bout-en-bout) et évaluée sur quatre jeux de données réels hétérogènes (`housing_data2.csv`, `vote.arff`, `diabete.csv` et `iris.data`), atteignant jusqu'à *90.7% d'exactitude* (`AUC = 0.956`) sur `vote.arff` et *89.7%* (`AUC = 0.961`) sur `iris.data`.
  ],
  accent: cobalt,
  bg: soft-blue,
)

#v(14pt)

// Sommaire généreusement espacé (sans effet tassé)
#block(width: 100%)[
  #set par(leading: 0.95em, spacing: 0.6em)
  #show outline.entry.where(level: 1): it => {
    v(9pt, weak: true)
    text(font: ("Archivo", "IBM Plex Sans"), size: 9.8pt, weight: "semibold", fill: navy)[#it]
  }
  #show outline.entry.where(level: 2): it => {
    v(3.5pt, weak: true)
    text(size: 8.8pt, fill: ink-sec)[#it]
  }
  #show raw.where(block: false): it => text(font: "IBM Plex Mono", size: 8pt, fill: ink-sec, it.text)
  #outline(title: [Sommaire], indent: 1.6em, depth: 2)
]

#v(16pt)
#callout(
  "ORGANISATION DES PREUVES & REPRODUCTIBILITÉ",
  [
    L'ensemble des tableaux chiffrés, courbes ROC, matrices de confusion, études d'ablation et captures d'écran de cette monographie ont été produits directement par l'exécution réelle du moteur `backend/core/` et du serveur compilé `frontend/dist` sur les jeux de données du cours (`seed = 42`). Le script de reproductibilité (`rapport/scripts/generate_figures.py`) permet au jury de régénérer intégralement les résultats en quelques secondes.
  ],
  accent: teal,
  bg: soft-teal,
)

#pagebreak()

// ============================================================================
// SECTION 01 — CONTEXTE, PROBLÉMATIQUE & CAHIER DES CHARGES
// ============================================================================
= Contexte Académique, Problématique et Cahier des Charges

La fouille de données (_Data Mining_) et l'apprentissage automatique supervisé reposent sur une discipline expérimentale stricte : la qualité prédictive d'un classifieur dépend tout autant de la rigueur du prétraitement que du choix algorithmique. Dans la pratique des travaux pratiques sous notebooks (TP1 sur le nettoyage et la préparation, TP2 sur KNN et Naïve Bayes, TP3 sur les arbres C4.5 et CART), l'exécution manuelle et non ordonnée de cellules expose les analystes à trois écueils majeurs :

#block[
  #set enum(spacing: 0.55em)
  #set par(spacing: 0.85em)
+ *La fuite de données silencieuse (_Data Leakage_)* : calculer une médiane d'imputation, des bornes d'outliers IQR ou une moyenne/écart-type Z-Score sur l'ensemble du jeu avant la séparation `Train/Test` contamine l'évaluation en injectant de l'information future dans le modèle.
+ *L'incohérence entre entraînement et inférence* : appliquer des transformations manuelles successives (suppression de guillemets, plafonnement IQR, encodage catégoriel, normalisation partielle) sans conserver les artefacts appris rend impossible la prédiction fiable sur de nouvelles observations brutes.
+ *L'opacité des décisions et du surapprentissage* : juger un modèle sur une unique valeur d'exactitude masque les déséquilibres de classes, la divergence entre `Train` et `Test`, et l'effet des hyperparamètres ($k$ pour KNN, profondeur maximale $d$ pour C4.5 et CART).
]

*DataLab* répond à cette problématique en transformant le protocole méthodologique du module _Modélisation & Simulation_ en une Interface Homme-Machine guidée, auditable et mécaniquement protégée contre les erreurs de pipeline.

== Matrice de conformité au cahier des charges et extensions réalisées

#block[
  #set table(inset: (x: 6.5pt, y: 4.5pt))
#data-table(
  columns: (0.82fr, 1.48fr, 1.38fr, 1.32fr),
  [*Domaine*], [*Exigence du cahier des charges*], [*Implémentation DataLab*], [*Extensions Pro*],
  [*01 / Import*],
  [CSV, Excel `.xlsx` (strictement 1 feuille), ARFF (`.arff`).],
  [`io_loader.py` : auto-encodage, détection séparateur, rejet Excel multi-feuilles, `scipy` + `liac-arff`.],
  [Support `.txt`, `.data`, `.tsv`,\ `.json`, `.zip`, détection sans en-tête & renommage inline.],

  [*02 / EDA*],
  [`head(5)`, `shape`, types, doublons, NaN, histogrammes, catégories, corrélation (chiffres & %), boxplots.],
  [`eda.py` + `StepExplore.tsx` : explorateur paginé, 5 nombres, matrice double mode, boxplots IQR.],
  [Détecteur auto de pièges : nombres en texte (`"7420"`), index cachés, fautes de casse.],

  [*03 / Prétraite.*],
  [Types/RAM, colonnes non significatives, doublons, casse, split `70–80%`, NaN/Outliers/Encodage/Norm. sans fuite.],
  [`preprocessing.py` : barrière `split_locked`, outliers avant scaling, exclusion colonnes encodées.],
  [Macro TP1 1-clic, Undo 20 états, tableau preuve Train/Test, export CSV nettoyé.],

  [*04 / Modèles*],
  [KNN (courbe $k$, $k$ impair binaire), Naïve Bayes, Arbre C4.5 (entropie), Arbre CART (Gini).],
  [`classifiers.py` : balayage CV=5 pour KNN, 3 variantes NB, balayage profondeur & SVG zoomable.],
  [Garde-fou `MultinomialNB` post-Z-Score, importances de variables, alerte normalisation.],

  [*05 / Évaluation*],
  [Exactitude, Précision, Rappel, F1, matrice de confusion, courbe ROC / AUC, comparaison.],
  [Matrice double (brut + %), ROC binaire & micro-moyenne + OvR, arène comparative 4 modèles.],
  [Score `Train` vs `Test` (`overfit_gap`), projection *ACP 2D & Orbite 3D*, export HTML/JSON.],

  [*06 / Prédiction*],
  [Tester le modèle sur de nouvelles données brutes saisies par l'utilisateur.],
  [`transform_single_row()` rejouant capping IQR, encodage et scaling appris sur Train.],
  [Comparaison simultanée 4 modèles, chemin de règles C4.5/CART, *Prédiction par Lots*.],
)
]

#pagebreak()

// ============================================================================
// SECTION 02 — ARCHITECTURE LOGICIELLE & DESIGN SYSTEM
// ============================================================================
= Architecture Logicielle, Design System et Ingénierie Full-Stack

== Architecture modulaire et séparation des responsabilités

Contrairement à une application monolithique où la logique métier et le rendu s'entremêlent, DataLab adopte une architecture *client-serveur découplée* tout en demeurant déployable par une seule commande (`./start.sh`) sur le port `5000`. Le serveur Flask sert à la fois les 24 routes REST sous `/api/*` et le bundle statique précompilé d'Astro (`frontend/dist/`), éliminant tout problème de CORS ou de double serveur en soutenance.

#align(center)[
  #vec-figure(
    "assets/figures/fig_architecture.svg",
    [Architecture full-stack de DataLab et machine à états anti-data-leakage séparant le nettoyage structurel (Phase A), la barrière de séparation stratifiée (Phase B), les transformations apprises sur Train uniquement (Phase C) et l'inférence réplicable.],
    width: 92%,
  )
]

=== Décomposition du moteur scientifique (`backend/`)
Le backend est géré par `uv` sur *Python 3.12* (`pyproject.toml` + `uv.lock`) pour garantir une reproductibilité déterministe des dépendances (`flask`, `pandas`, `numpy`, `scikit-learn`, `scipy`, `openpyxl`, `liac-arff`). Il s'organise en cinq modules cohésifs :

- `core/state.py` (`SessionState`, `SessionStore`) : conteneur isolé par en-tête `X-Session-Id` permettant à plusieurs onglets d'expérimenter en parallèle sans collision. Maintient une pile d'annulation (`undo_stack`, 20 snapshots complets par copie profonde), un journal d'audit horodaté (`history`), le schéma brut pré-encodage (`original_feature_schema`) et l'invalidation automatique des modèles entraînés dès qu'une étape amont est modifiée.
- `core/io_loader.py` : moteur d'ingestion universel par inspection de contenu (_content-sniffing_) et détection heuristique de séparateur et d'en-tête.
- `core/eda.py` : calcul des statistiques descriptives, histogrammes adaptatifs ($N_"bins" = "clip"(floor(sqrt(n)), 5, 20)$), corrélation de Pearson en décimal et pourcentage, boîtes à moustaches IQR et détection automatisée des pièges.
- `core/preprocessing.py` : implémentation des Phases A, B et C, vérification mécanique des invariants anti-fuite, macro TP1 complète et rejeu fidèle `transform_single_row()`.
- `core/classifiers.py` : balayages hyperparamétriques, entraînement des 4 classifieurs, sérialisation récursive des arbres de décision en JSON pour rendu SVG, calcul des courbes ROC (binaire et multiclasse), projection ACP 2D/3D et inférence par lots.

#pagebreak()
== Catalogue complet de l'API REST (`/api/*`)

#data-table(
  columns: (0.68fr, 0.44fr, 1.72fr, 1.76fr),
  [*Étape*], [*Verbe*], [*Routes REST*], [*Rôle fonctionnel & garantie*],
  [Système], [`GET`], [`/api/health`, `/api/samples`, `/api/pipeline/status`], [Santé serveur, catalogue des 4 jeux d'essai et télémétrie temps réel.],
  [01 Import], [`POST`], [`/api/dataset/upload`, `/api/dataset/load-sample`], [Ingestion multipart 8 formats (max 50 Mo) ou chargement 1-clic.],
  [02 EDA], [`GET`], [`/api/eda/overview`, `/api/eda/rows`, `/api/eda/distributions`, `/api/eda/correlation`, `/api/eda/boxplots`], [Aperçu, pièges, pagination, 5 nombres, corrélation et boxplots Avant/Après.],
  [03 Phase A], [`POST`], [`/api/preprocess/rename-columns`, `/api/preprocess/types`, `/api/preprocess/drop-columns`, `/api/preprocess/duplicates`, `/api/preprocess/standardize-cat`], [Nettoyage structurel Pré-Split bloqué automatiquement après split.],
  [03 Phase B], [`POST`], [`/api/preprocess/split`], [Verrouillage cible $y$, split stratifié `70–80%`, capture schéma brut.],
  [03 Phase C], [`POST`], [`/api/preprocess/missing`, `/api/preprocess/outliers`, `/api/preprocess/encode`, `/api/preprocess/normalize`, `/api/preprocess/quick-macro`], [Transformations strictement `fit(X_train)` ; bloque outliers post-scaling.],
  [03 Contrôle], [`POST/GET`], [`/api/preprocess/undo`, `/api/preprocess/reset`, `/api/preprocess/export`], [Annulation snapshot, réinitialisation brute et téléchargement CSV nettoyé.],
  [04 Modèles], [`POST`], [`/api/models/knn/sweep`, `/api/models/knn/train`, `/api/models/naive-bayes/train`, `/api/models/tree/sweep`, `/api/models/tree/train`], [Balayages CV/profondeur et entraînement des 4 classifieurs supervisés.],
  [05 Éval.], [`GET/POST`], [`/api/models/comparison`, `/api/models/projection`, `/api/report/export`], [Arène multi-modèles, grille décisionnelle ACP 2D/3D et export HTML/JSON.],
  [06 Prédict.], [`GET/POST`], [`/api/predict/schema`, `/api/predict`, `/api/predict/batch`], [Formulaire dynamique brut, inférence multi-modèles et scoring par lots.],
)

== Système de design bi-thème et visualisations vectorielles natives

Le frontend (`frontend/`) repose sur *Astro 5* (génération statique instantanée), *Preact Islands* (interactivité légère `~4 Ko`) et *Tailwind CSS v4*. Afin d'offrir une lisibilité irréprochable en démonstration sur vidéoprojecteur comme sur écran sombre, DataLab implémente deux thèmes cohérents basculables à chaud :

- *Obsidian Atelier Dark* (défaut) : fond carbone `#080A09`, surfaces en verre fumé (`backdrop-filter: blur(20px)`), encre ivoire `#F4F2EC` et accent chartreuse `#C8F169` réservé aux actions primaires et indicateurs clés ($<= 5%$ de surface).
- *Swiss Archival Glass Light* : papier technique `#F3F5F8`, plaques verre albâtre, encre bleu nuit `#0A192F` et accent bleu cobalt `#1D5BFF` adapté à l'impression et aux amphithéâtres lumineux.
- *Zéro dépendance graphique lourde* : les neuf composants visuels (`HistogramChart`, `BoxplotChart`, `CorrelationMatrix`, `DecisionTreeSvg`, `LineMetricChart`, `ConfusionMatrix`, `RocCurveChart`, `BarCompareChart` et `ProjectionViewport` 2D/3D) sont écrits en *SVG natif* et *Canvas 2D HiDPI*, garantissant un rendu instantané et une adaptation chromatique exacte au thème actif.

#pagebreak()

// ============================================================================
// SECTION 03 — IMPORTATION UNIVERSELLE & EDA
// ============================================================================
= Importation Universelle et Analyse Exploratoire Automatisée

== Parseur multi-format tolérant et validation stricte (`io_loader.py`)

Les jeux de données réels rencontrés en fouille de données présentent de nombreuses anomalies syntaxiques : encodages Windows hérités (`CP1252`), marqueurs manquants hétérogènes (`?`, `NA`, `N/A`, `null`, chaînes vides), fichiers UCI dépourvus d'en-tête (`iris.data`), séparateurs atypiques (`;`, `\t`, `|`, espaces multiples) ou classeurs Excel multi-feuilles. L'algorithme d'ingestion procède selon une cascade déterministe :

+ *Validation binaire et archives `.zip`* : les archives sont inspectées en mémoire ; les métadonnées parasites (`__MACOSX`, `.names`, `README`, images) sont filtrées afin d'extraire automatiquement le fichier de données prioritaire selon l'ordre `.csv > .xlsx > .arff > .tsv > .data > .txt > .json`.
+ *Garde-fou Excel mono-feuille (`.xlsx`)* : `openpyxl` inspecte le classeur en mode `read_only=True`. Si `len(wb.sheetnames) != 1`, le chargement est immédiatement rejeté (`HTTP 400`) avec un message listant les feuilles détectées, garantissant le respect strict du cahier des charges.
+ *Inspection par contenu (_Content-Sniffing_)* : après décodage en cascade (`utf-8-sig` $->$ `utf-8` $->$ `cp1252` $->$ `latin-1`), le moteur recherche les directives `@relation`, `@attribute` et `@data` pour reconnaître un fichier ARFF même renommé en `.txt`, puis utilise `scipy.io.arff` avec bascule automatique sur `liac-arff` en cas de syntaxe nominale complexe (espaces ou guillemets).
+ *Détection heuristique de séparateur et d'absence d'en-tête* : sur les 20 premières lignes non commentées (`#`, `%`), le parseur mesure la constance de largeur de colonne pour `,`, `;`, `TAB`, `|` et `\s+`. La fonction `_detect_has_header` classe la ligne 0 comme données (et non en-tête) si $>= 40%$ de ses cellules sont numériques, si elle contient des valeurs dupliquées ou si sa signature de types est identique à la ligne 1. Les colonnes sont alors nommées `col_1..col_N` avec un outil de renommage inline immédiat.

== Détection automatique des pièges et audit exploratoire (EDA)

L'étape *02 / Visualisation* matérialise l'ensemble des vérifications du TP1 tout en automatisant le diagnostic des pièges classiques observés sur `housing_data2.csv` (`549 × 15`) et `diabete.csv` (`768 × 9`) :

- *Nombres piégés en chaînes de caractères (`numeric_as_text`)* : si $>= 85%$ des valeurs d'une colonne `object`/`string` deviennent numériques après retrait des guillemets et conversion de la virgule décimale, une alerte ciblée s'affiche (ex. `area` stocké sous la forme `"7420"` dans `housing_data2.csv`).
- *Colonnes d'index masquant des doublons (`index_column`)* : toute colonne nommée `Unnamed: 0`, `id`, `index` ou strictement monotone à cardinalité égale à $n$ est signalée. Dans `housing_data2.csv`, l'indicateur affiche `0` doublon tant que `Unnamed: 0` est présent, mais révèle immédiatement *3 doublons exacts* dès sa suppression.
- *Colonnes quasi vides ($>= 50%$ de `NaN`) et quasi constantes ($>= 95%$ sur une modalité)* : identifiées dans le schéma pour guider la sélection d'attributs (ex. `hotwaterheating` concentré à `95.45%` sur `no`).
- *Anomalies de casse et d'espaces* : regroupement par clé normalisée `strip().lower()` détectant automatiquement la variante `FUrnished` coexistant avec `furnished` dans `furnishingstatus`.
- *Corrélation de Pearson en chiffres et en pourcentages* : calcul de $r_(i j) in [-1, +1]$ et $100 dot r_(i j)%$ avec encadrement automatique de toute paire redondante vérifiant $|r_(i j)| >= 0.90$ (détectant `price` $times$ `price_annuel` à `r = 1.000 / 100%`).

#grid(
  columns: (1fr, 1fr),
  gutter: 10pt,
  ui-frame(
    "assets/screenshots/ui_explore_light.jpg",
    [Étape `02 / Visualisation` (thème Clair) : schéma, dimensions (`549 × 15`), valeurs manquantes et alertes automatiques sur `Unnamed: 0` et `area`.],
  ),
  ui-frame(
    "assets/screenshots/ui_explore_corr_light.jpg",
    [Matrice de corrélation interactive en pourcentages (`-100%..+100%`) encadrant la redondance parfaite `price × price_annuel = 100%`.],
  ),
)

#v(4pt)
#vec-figure(
  "assets/figures/fig_eda_housing.svg",
  [Audit exploratoire quantitatif généré depuis `eda.py` sur `housing_data2.csv` : (A) Matrice de corrélation de Pearson en chiffres et pourcentages ; (B) Impact visuel du plafonnement IQR appris sur `X_train` pour `price` et `area` (élimination totale des valeurs extrêmes au-delà de $B_"sup"$).],
)

#pagebreak()

// ============================================================================
// SECTION 04 — PRÉTRAITEMENT & GARANTIE ZÉRO DATA LEAKAGE
// ============================================================================
= Moteur de Prétraitement et Garantie Mathématique Zéro Fuite

En apprentissage supervisé, toute transformation dépendant de la distribution des données doit être estimée comme un opérateur paramétrique $hat(T)_(cal(D)_"train")$ appris *exclusivement* sur l'ensemble d'entraînement $cal(D)_"train"$, puis appliqué sans réajustement à $cal(D)_"test"$ et aux observations futures $x_"new"$. DataLab impose ce principe au niveau du backend (`preprocessing.py`) par deux gardes non contournables : `_require_pre_split()` et `_require_post_split()`.

#callout(
  "INVARIANT ARCHITECTURAL — BOUCLIER ANTI-DATA-LEAKAGE",
  [
    Tant que `state.split_locked == False`, toute requête vers les routes post-split (`missing`, `outliers`, `encode`, `normalize`) est rejetée avec le code `HTTP 400`. Réciproquement, une fois la séparation stratifiée verrouillée, les opérations globales de Phase A sont désactivées afin d'empêcher toute altération asymétrique de la structure, et le traitement des _outliers_ est mécaniquement bloqué après la normalisation (`normalization_applied == True`) pour garantir l'ordre méthodologique du cours : *Outliers $->$ Normalisation*.
  ],
  accent: teal,
  bg: soft-teal,
)

== Phase A — Nettoyage structurel Pré-Split (zéro statistique globale)

Les opérations de Phase A ne dépendent d'aucun paramètre appris entre lignes et peuvent donc être exécutées sans risque de fuite avant la séparation :

+ *Typage et optimisation mémoire* : nettoyage des guillemets et virgules décimales, conversion sécurisée (`Int64` nullable lorsque des `NaN` subsistent, évitant tout crash Pandas) et _downcasting_ automatique des entiers/flottants (`int64 -> int16/int8`, `float64 -> float32`) réduisant l'empreinte RAM.
+ *Élimination d'attributs non significatifs* : suppression manuelle ou automatisée selon trois critères configurables : quasi-vides ($>= 50%$ de `NaN`), quasi-constants ($>= 95%$ sur la modalité dominante) et colinéaires ($|r| >= 0.90$ ou $0.95$).
+ *Dédoublonnage raisonné* : suppression des lignes strictement identiques *après* retrait des colonnes d'index, tout en laissant le choix à l'utilisateur lorsqu'un doublon représente deux individus distincts légitimes.
+ *Standardisation catégorielle* : suppression des espaces périphériques (`strip`), mise en minuscules (`lower`) et table de fusion manuelle des fautes de frappe (`replacements`).

== Phase B — Barrière de séparation stratifiée (`70%–80%`)

L'utilisateur choisit la variable cible $y$, la proportion de test (`20%–30%` recommandés, bornée à `[5%, 50%]`), la graine aléatoire (`random_state = 42`) et l'option de stratification (`stratify = y`). Le moteur vérifie que $y$ comporte entre 2 et 25 classes distinctes (prévenant le choix accidentel d'une variable continue de régression), supprime les lignes à cible manquante, désactive proprement la stratification si une classe rare ne compte qu'un seul exemple, et capture immédiatement le schéma brut `original_feature_schema` nécessaire au formulaire de prédiction de l'étape 06.

== Phase C — Transformations apprises sur `X_train` uniquement

+ *Imputation des valeurs manquantes* : pour chaque variable numérique $j$, la statistique $hat(c)_j$ (médiane recommandée en présence d'_outliers_, ou moyenne) est calculée sur $X_"train"^((j))$ ; pour chaque variable catégorielle, le mode dominant de $X_"train"$ est retenu. Les mêmes constantes $hat(c)_j$ imputent ensuite `X_test` et toute future requête.
+ *Traitement des Outliers (impérativement AVANT normalisation)* : à partir des premier et troisième quartiles $(Q_(1,"train"), Q_(3,"train"))$ de $X_"train"$, l'écart interquartile $"IQR" = Q_(3,"train") - Q_(1,"train")$ définit les bornes de Tukey :
  #eq-box("1", $ B_"inf" = Q_(1,"train") - 1.5 dot "IQR", quad B_"sup" = Q_(3,"train") + 1.5 dot "IQR", quad tilde(x) = min(max(x, B_"inf"), B_"sup") $)
  L'utilisateur sélectionne parmi trois stratégies du cours : *Conserver* (attributs discrets valides tels que `bedrooms`), *Plafonnement IQR (_clipping_)* aux bornes de Train (préserve la taille d'échantillon ; sur `housing_data2.csv`, $B_"sup" ("price") = 9 thin 205 thin 000$ et $B_"sup" ("area") = 10 thin 518$), ou *Suppression* sur Train uniquement (avec avertissement de perte de données).
+ *Encodage catégoriel isolé* : DataLab supporte l'encodage binaire sémantique (`yes/no`, `oui/non`, `true/false` $|-> {1, 0}$), l'encodage ordinal (`OrdinalEncoder` avec `handle_unknown="use_encoded_value", unknown_value=-1`) et le _One-Hot Encoding_ (`OneHotEncoder(handle_unknown="ignore")`). Toutes les colonnes produites sont enregistrées dans `pipeline["encoded_cols"]` afin d'être *automatiquement exclues* de la normalisation.
+ *Normalisation sélective (numériques non encodées uniquement)* : appliquée exclusivement aux variables continues non encodées et non cibles, selon deux opérateurs ajustés sur Train :
  #eq-box("2", $ x_"minmax" = (x - min_"train") / (max_"train" - min_"train") in [0, 1], quad x_"zscore" = (x - mu_"train") / sigma_"train" $)
  Un avertissement explicite est déclenché si l'utilisateur choisit *Min-Max* alors que des _outliers_ non plafonnés subsistent dans `X_train`, conformément à la règle du cours.

#align(center)[
  #ui-frame(
    "assets/screenshots/ui_preprocess_light.jpg",
    [Étape `03 / Prétraitement` (Swiss Archival Light) : verrouillage automatique de la Phase A après séparation (`TRAIN 434 | TEST 109 | CIBLE: furnishingstatus`) et télémétrie latérale confirmant le bouclier anti-fuite actif.],
    width: 92%,
  )
]

#pagebreak()

== Preuve mathématique et étude d'ablation Anti-Data-Leakage

Après normalisation Z-Score apprise sur `X_train`, l'ensemble d'entraînement vérifie par construction $mu_"train" = 0.0000$ et $sigma_"train" = 1.0000$, tandis que l'ensemble de test conserve une légère dérive naturelle $(mu_"test" != 0, sigma_"test" != 1)$ prouvant qu'aucune statistique de test n'a fuité dans le scaler. Le tableau suivant rapporte les valeurs exactes mesurées sur `housing_data2.csv` (`434` Train / `109` Test) :

#data-table(
  columns: (1.2fr, 0.85fr, 0.85fr, 0.85fr, 0.85fr, 0.9fr, 0.9fr),
  align: (left, right, right, right, right, right, right),
  [*Attribut numérique*], [*$mu_"train"$*], [*$sigma_"train"$*], [*$mu_"test"$*], [*$sigma_"test"$*], [*$max_"train"$*], [*$max_"test"$*],
  [`price` (clip IQR)], [`0.0000`], [`1.0000`], [`+0.0219`], [`0.9906`], [`2.5854`], [`2.5854`],
  [`area` (clip IQR)], [`0.0000`], [`1.0000`], [`-0.0366`], [`0.9451`], [`2.6655`], [`2.6655`],
  [`bedrooms`], [`0.0000`], [`1.0000`], [`+0.0938`], [`0.9912`], [`4.1468`], [`2.7875`],
  [`bathrooms`], [`0.0000`], [`1.0000`], [`+0.2098`], [`1.1376`], [`3.5697`], [`5.6271`],
  [`stories`], [`0.0000`], [`1.0000`], [`+0.1119`], [`1.1018`], [`2.6071`], [`2.6071`],
  [`parking`], [`0.0000`], [`1.0000`], [`+0.0839`], [`1.1345`], [`2.7690`], [`2.7690`],
)

*Observation critique* : sur `bathrooms` (non plafonné car discret), le maximum sur Test atteint `5.6271` contre `3.5697` sur Train, et $sigma_"test" = 1.1376$. Sur l'ablation multi-seeds (`diabete.csv` avec `12%` de valeurs manquantes simulées, 6 graines aléatoires), un prétraitement naïf global réduit artificiellement le décalage moyen $|mu_"test"|$ d'environ `20%` sur *toutes* les graines (par exemple `0.0804` au lieu de `0.1002` pour `seed = 21`), confirmant la contamination directe des coordonnées de test lorsque le scaler observe `X_test`.

#vec-figure(
  "assets/figures/fig_leakage_ablation.svg",
  [Preuve empirique Zéro Data Leakage : (A) Décalages naturels $(mu_"test", sigma_"test")$ sur `housing_data2.csv` après Z-Score appris exclusivement sur `X_train` ; (B) Étude d'ablation sur 6 graines (`diabete.csv`) comparant le biais de recentrage artificiel d'un fit global (rouge) à l'isolation stricte DataLab (vert).],
)

#pagebreak()

// ============================================================================
// SECTION 05 — FONDEMENTS MATHÉMATIQUES, CLASSIFIEURS & ACP 2D/3D
// ============================================================================
= Fondements Mathématiques des Classifieurs, Évaluation et Espace Latent ACP 2D/3D

== Formulation des quatre algorithmes de classification supervisée

=== 1. K-Plus Proches Voisins (KNN)
Classifieur non paramétrique basé sur les instances, KNN classe une nouvelle observation $x$ par vote majoritaire (uniforme ou pondéré par l'inverse de la distance $w_i = 1 / d(x, x_i)$) parmi son voisinage $cal(N)_k (x)$ selon la distance de Minkowski d'ordre $p$ ($p=2$ Euclidienne, $p=1$ Manhattan) :
#eq-box("3", $ d_p (x, x_i) = (sum_(j=1)^m |x_j - x_(i,j)|^p)^(1\/p), quad hat(y)(x) = limits("argmax")_(c in cal(C)) sum_(i in cal(N)_k (x)) w_i dot bb(1)(y_i = c) $)

DataLab exécute un balayage par validation croisée stratifiée $5$-fold *uniquement sur `X_train`* pour $k in [1, 20]$ afin d'éviter toute sélection sur le jeu de test. En classification binaire ($|cal(C)| = 2$), l'outil recommande automatiquement un $k$ impair pour éliminer les égalités de vote (`odd_k_hint`), et émet une alerte pédagogique si les attributs continus n'ont pas été normalisés au préalable.

=== 2. Classifieur Naïve Bayes (Gaussien, Multinomial et Bernoulli)
Fondé sur le théorème de Bayes sous l'hypothèse d'indépendance conditionnelle des attributs sachant la classe $c$, la règle du Maximum A Posteriori (MAP) s'écrit :
#eq-box("4", $ hat(y)(x) = limits("argmax")_(c in cal(C)) [ log P(Y = c) + sum_(j=1)^m log P(X_j = x_j | Y = c) ] $)

DataLab expose les trois distributions adaptées à la nature des données :
- *`GaussianNB`* : modélise chaque attribut continu par une loi normale $cal(N)(mu_(c,j), sigma_(c,j)^2)$ — idéal après normalisation Z-Score.
- *`BernoulliNB`* : adapté aux vecteurs d'indicateurs binaires ${0, 1}$ (ex. `vote.arff` encodé).
- *`MultinomialNB`* : adapté aux comptages positifs, protégé par un *garde-fou explicite* bloquant son exécution si la matrice contient des valeurs négatives issues d'un Z-Score (orientant alors vers `GaussianNB` ou `MinMaxScaler`).

=== 3. Arbres de Décision C4.5 (Entropie) et CART (Gini)
Les arbres partitionnent récursivement l'espace des attributs en sélectionnant à chaque nœud interne la coupure $(j, t)$ maximisant la réduction d'impureté sur l'échantillon $S$ (divisé en $S_L = {x_j <= t}$ et $S_R = {x_j > t}$) :
#eq-box("5", $ H_"C4.5" (S) = - sum_(c in cal(C)) p_c log_2 (p_c), quad G_"CART" (S) = 1 - sum_(c in cal(C)) p_c^2 $)
#eq-box("6", $ Delta I(S, j, t) = I(S) - (|S_L|)/(|S|) I(S_L) - (|S_R|)/(|S|) I(S_R) $)

Conformément au TP3, DataLab trace automatiquement les quatre métriques sur Test ainsi que l'exactitude sur Train pour chaque profondeur $d in [1, min(d_max, 20)]$, rendant immédiatement visible le seuil où l'arbre mémorise le bruit (`Train -> 100%`) au détriment de la généralisation. L'arbre entraîné est sérialisé en JSON avec conversion exacte des effectifs par classe (`_node_class_counts`) puis affiché en *SVG interactif zoomable* (`DecisionTreeSvg.tsx`).

#align(center)[
  #ui-frame(
    "assets/screenshots/ui_classify_tree.jpg",
    [Étape `04 / Classification` (thème Clair) : visualisation interactive SVG zoomable de l'arbre C4.5 (`prof = 3`, `criterion = entropy`) sur `housing_data2.csv`, affichant seuils Z-Score, entropie, effectifs par classe et feuilles encadrées.],
    width: 80%,
  )
]

== Métriques d'évaluation, courbes ROC / AUC et espace latent ACP 2D/3D

Chaque modèle est évalué de manière homogène sur le même jeu de test isolé :
#eq-box("7", $ "Exactitude" = (sum_c "TP"_c) / N, quad "Précision"_c = ("TP"_c)/("TP"_c + "FP"_c), quad "Rappel"_c = ("TP"_c)/("TP"_c + "FN"_c), quad F_(1,c) = (2 dot P_c dot R_c)/(P_c + R_c) $)

Les métriques globales utilisent la *moyenne pondérée par support* (`average="weighted"`) complétée par le rapport détaillé par classe, la *matrice de confusion double* (effectifs bruts + proportions normalisées par ligne) et l'écart de surapprentissage $Delta_"overfit" = "Acc"_"train" - "Acc"_"test"$. Pour les probabilités prédites, la courbe ROC relie le taux de faux positifs $"FPR" = "FP"\/("FP"+"TN")$ au taux de vrais positifs $"TPR" = "TP"\/("TP"+"FN")$ : directe en binaire, et agrégée par *Micro-moyenne* (`label_binarize`) avec courbes _One-vs-Rest_ en multiclasse.

*Projection ACP 2D/3D sans fuite (`compute_pca_projection`)* : pour visualiser des jeux comportant jusqu'à 16 dimensions, une Analyse en Composantes Principales `PCA(n_components=3)` est ajustée *exclusivement sur `X_train`*. En mode 2D, une grille régulière (`56 × 56`) dans le plan $("PC"_1, "PC"_2)$ est projetée dans l'espace original via `pca2.inverse_transform()` afin d'interroger le classifieur réel et peindre ses frontières de décision avec l'intensité de confiance. En mode *Orbite 3D*, un moteur de projection perspective en Canvas HiDPI permet de faire pivoter le nuage $("PC"_1, "PC"_2, "PC"_3)$ à la souris en entourant de rouge chaque erreur de prédiction sur `Test`.

#pagebreak()

#align(center)[
  #ui-frame(
    "assets/screenshots/ui_evaluate_light.jpg",
    [Étape `05 / Évaluation` (Swiss Archival Light) : arène comparative des 4 modèles (`housing_data2.csv`), tableau Train vs Test avec écart de généralisation et export HTML/JSON.],
    width: 82%,
  )
  #v(10pt)
  #ui-frame(
    "assets/screenshots/ui_pca_3d_light.jpg",
    [Moteur de projection *Orbite 3D ACP* (`diabete.csv`, variance expliquée `61.4%` sur 3 composantes) en thème Clair, mettant en évidence en rouge les observations Test mal classées.],
    width: 82%,
  )
]

#pagebreak()

// ============================================================================
// SECTION 06 — PROTOCOLE EXPÉRIMENTAL & RÉSULTATS COMPARATIFS
// ============================================================================
= Protocole Expérimental, Résultats Comparatifs et Analyse Critique

Afin d'éprouver la polyvalence et la rigueur de DataLab, nous avons exécuté le pipeline complet anti-data-leakage (`random_state = 42`, imputation médiane/mode sur Train, plafonnement IQR sur variables continues $> 10$ valeurs uniques, encodage automatique et normalisation Z-Score hors colonnes encodées) sur *quatre jeux de données réels aux profils complémentaires* :

#data-table(
  columns: (1.1fr, 0.55fr, 0.72fr, 0.78fr, 0.78fr, 1.45fr),
  [*Jeu de données*], [*Format*], [*Brut*], [*Nettoyé*], [*Split Tr/Te*], [*Spécificités & anomalies traitées*],
  [`housing_data2.csv`], [`CSV`], [`549 × 15`], [`546 × 12`], [`434 / 109` (`80/20`)], [Guillemets `"7420"`, `Unnamed: 0`, `price_annuel` ($r=1$), `hotwaterheating` quasi-const., casse `FUrnished`, 3 doublons, 3 cibles `NaN`.],
  [`vote.arff`], [`ARFF`], [`435 × 17`], [`342 × 17`], [`256 / 86` (`75/25`)], [Purement catégoriel binaire (`y/n`), 392 valeurs `?` converties en `NaN`, 93 profils dupliqués retirés, scaling sauté.],
  [`diabete.csv`], [`CSV`], [`768 × 9`], [`768 × 9`], [`614 / 154` (`80/20`)], [Clinique 100% numérique, en-têtes avec espaces (`" class "`) nettoyés, classes déséquilibrées (`65% / 35%`).],
  [`iris.data` (UCI)], [`DATA`], [`150 × 5`], [`143 × 4`], [`114 / 29` (`80/20`)], [Sans en-tête (auto-détecté + renommé), `petal_wid` retiré par colinéarité ($r = 0.963 >= 0.95$), doublons purgés.],
)

== Résultats détaillés par jeu de données

#block(breakable: false)[
=== Jeu 1 — Immobilier `housing_data2.csv` (3 classes : `furnished`, `semi-furnished`, `unfurnished`)
#data-table(
  columns: (1.75fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr),
  align: (left, right, right, right, right, right, right, right),
  [*Classifieur*], [*Train*], [*Test*], [*Écart*], [*Préc.*], [*Rappel*], [*F1*], [*ROC AUC*],
  [`KNN (k=19, CV=5)`], [53.5%], [*50.5%*], [+3.0%], [*52.0%*], [*50.5%*], [49.1%], [0.643],
  [`Naïve Bayes (GaussianNB)`], [47.2%], [42.2%], [+5.0%], [42.8%], [42.2%], [42.0%], [0.608],
  [`Arbre C4.5 (prof=3)`], [58.8%], [48.6%], [+10.1%], [49.4%], [48.6%], [48.4%], [0.645],
  [`Arbre CART (prof=3)`], [59.2%], [49.5%], [+9.7%], [50.4%], [49.5%], [*49.4%*], [*0.653*],
)
]

#block(breakable: false)[
=== Jeu 2 — Congrès US `vote.arff` (Binaire : `democrat` vs `republican`, sans normalisation)
#data-table(
  columns: (1.75fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr),
  align: (left, right, right, right, right, right, right, right),
  [*Classifieur*], [*Train*], [*Test*], [*Écart*], [*Préc.*], [*Rappel*], [*F1*], [*ROC AUC*],
  [`KNN (k=9, CV=5)`], [93.0%], [*90.7%*], [*+2.3%*], [*91.4%*], [*90.7%*], [*90.8%*], [0.951],
  [`Naïve Bayes (GaussianNB)`], [94.1%], [89.5%], [+4.6%], [90.5%], [89.5%], [89.7%], [0.938],
  [`Arbre C4.5 (prof=3)`], [96.9%], [*90.7%*], [+6.2%], [*91.4%*], [*90.7%*], [*90.8%*], [*0.956*],
  [`Arbre CART (prof=3)`], [96.9%], [*90.7%*], [+6.2%], [*91.4%*], [*90.7%*], [*90.8%*], [*0.956*],
)
]

#block(breakable: false)[
=== Jeu 3 — Diabète Pima `diabete.csv` (Binaire : `tested_negative` vs `tested_positive`)
#data-table(
  columns: (1.75fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr),
  align: (left, right, right, right, right, right, right, right),
  [*Classifieur*], [*Train*], [*Test*], [*Écart*], [*Préc.*], [*Rappel*], [*F1*], [*ROC AUC*],
  [`KNN (k=17, CV=5)`], [78.8%], [*75.3%*], [*+3.5%*], [*74.7%*], [*75.3%*], [*74.5%*], [*0.801*],
  [`Naïve Bayes (GaussianNB)`], [76.2%], [69.5%], [+6.7%], [70.5%], [69.5%], [69.9%], [0.769],
  [`Arbre C4.5 (prof=3)`], [76.4%], [69.5%], [+6.9%], [68.5%], [69.5%], [65.4%], [0.794],
  [`Arbre CART (prof=3)`], [76.5%], [69.5%], [+7.1%], [68.5%], [69.5%], [65.4%], [0.784],
)
]

#block(breakable: false)[
=== Jeu 4 — UCI Iris `iris.data` (3 espèces florales, fichier sans en-tête)
#data-table(
  columns: (1.75fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr, 0.72fr),
  align: (left, right, right, right, right, right, right, right),
  [*Classifieur*], [*Train*], [*Test*], [*Écart*], [*Préc.*], [*Rappel*], [*F1*], [*ROC AUC*],
  [`KNN (k=1, CV=5)`], [100.0%], [82.8%], [+17.2%], [83.7%], [82.8%], [82.8%], [0.871],
  [`KNN (k=5, contrôle)`], [92.1%], [82.8%], [+9.4%], [83.7%], [82.8%], [83.1%], [0.955],
  [`Naïve Bayes (GaussianNB)`], [88.6%], [86.2%], [*+2.4%*], [86.2%], [86.2%], [86.2%], [*0.975*],
  [`Arbre C4.5 (prof=3)`], [95.6%], [*89.7%*], [+6.0%], [*89.9%*], [*89.7%*], [*89.6%*], [0.961],
  [`Arbre CART (prof=3)`], [95.6%], [*89.7%*], [+6.0%], [*89.9%*], [*89.7%*], [*89.6%*], [0.961],
)
]

#pagebreak()

== Visualisations comparatives et diagnostic de généralisation

#vec-figure(
  "assets/figures/fig_benchmark_summary.svg",
  [Synthèse comparative multi-jeux : (A) Exactitude sur le jeu de Test et (B) Aire sous la courbe ROC (AUC) des quatre classifieurs sur les quatre benchmarks évalués sous DataLab.],
)

#v(5pt)
#vec-figure(
  "assets/figures/fig_roc_comparison.svg",
  [Courbes ROC superposées des quatre modèles sur `vote.arff` (binaire, AUC jusqu'à `0.956`), `diabete.csv` (binaire, AUC jusqu'à `0.801`) et `housing_data2.csv` (micro-moyenne multiclasse, AUC jusqu'à `0.653`).],
)

#v(5pt)
#vec-figure(
  "assets/figures/fig_confusion_matrices.svg",
  [Matrices de confusion doubles (effectifs bruts + pourcentages normalisés par ligne) des meilleurs modèles sur `vote.arff`, `diabete.csv` et `housing_data2.csv`.],
)

#pagebreak()

#vec-figure(
  "assets/figures/fig_sweeps_overfit.svg",
  [Courbes de diagnostic hyperparamétrique et de surapprentissage : (A–B) Validation croisée 5-fold vs Exactitude Train pour KNN sur `diabete.csv` et `housing_data2.csv` ; (C–D) Divergence Train vs Test en fonction de `max_depth` pour C4.5 et CART.],
)

== Analyse critique des phénomènes observés

Quatre enseignements scientifiques majeurs ressortent directement des courbes et matrices générées :

+ *Compromis biais-variance et surapprentissage manifeste* : sur `iris.data`, `KNN (k=1)` atteint `100.0%` sur Train mais plafonne à `82.8%` sur Test (écart `+17.2%`, `AUC = 0.871`). Augmenter le voisinage à `k=5` divise l'écart de généralisation par deux (`+9.4%`) et fait bondir l'AUC à `0.955`. De façon symétrique, les panneaux C et D de la figure précédente montrent que les arbres non élagués (`prof >= 10`) atteignent `>95%` sur Train tandis que le score Test stagne ou régresse : borner `max_depth` à `3` préserve à la fois la généralisation et l'interprétabilité.
+ *Impact du déséquilibre de classes en contexte médical (`diabete.csv`)* : bien que `KNN (k=17)` obtienne `75.3%` d'exactitude globale et `AUC = 0.801`, l'inspection par classe révèle un rappel de `87.0%` sur `tested_negative` ($n=100$) contre `53.7%` sur `tested_positive` ($n=54$). Dans un contexte de dépistage clinique, la matrice de confusion normalisée et la courbe ROC (permettant d'ajuster le seuil décisionnel) s'avèrent indispensables par rapport à la seule exactitude. Les variables dominantes de C4.5 confirment le consensus médical : glucose plasmatique `plas` (`54.4%`), IMC `mass` (`25.9%`) et `age` (`13.2%`).
+ *Pouvoir discriminant d'un attribut dominant (`vote.arff`)* : les arbres C4.5 et CART identifient que le vote `physician-fee-freeze` explique à lui seul *90.1%* du gain d'information, suivi de `synfuels-corporation-cutback` (`5.1%`). L'absence de normalisation n'affecte aucunement les performances (`90.7%` Test, `AUC = 0.956`), validant la règle du cours consistant à ne pas normaliser les attributs binaires encodés.
+ *Limite intrinsèque du signal et effet du seuil de colinéarité* : sur `housing_data2.csv`, les quatre familles d'algorithmes plafonnent entre `42.2%` et `50.5%` (`AUC ~ 0.65`) car l'état d'ameublement (`furnishingstatus`) reste faiblement déterminé par la surface et le prix seuls (`price` `76.2%` et `area` `18.9%` d'importance C4.5). Sur `iris.data`, la macro TP1 a automatiquement retiré `petal_wid` car sa corrélation avec `petal_len` atteint `r = 0.963 >= 0.95` : si cette élimination est souhaitable pour les modèles linéaires sensibles à la multicolinéarité, le mode manuel de DataLab permet à l'analyste de conserver une paire corrélée lorsqu'elle porte une information fine de séparation.

#pagebreak()

// ============================================================================
// SECTION 07 — INFÉRENCE TEMPS RÉEL, LOTS & QUALITÉ LOGICIELLE
// ============================================================================
= Inférence Temps Réel, Prédiction par Lots et Qualité Logicielle

== Rejeu fidèle du pipeline (`transform_single_row`) et trace décisionnelle

À l'étape *06 / Prédiction*, l'utilisateur ne manipule jamais de valeurs Z-Score ou de vecteurs One-Hot : le formulaire est généré dynamiquement à partir de `state.original_feature_schema` (capturé avant tout encodage). Lors de la soumission, `transform_single_row()` rejoue dans l'ordre exact les artefacts figés sur `X_train` :

+ *Imputation de secours* : tout champ laissé vide reçoit la médiane ou le mode appris sur Train (avec notification).
+ *Plafonnement IQR* : toute valeur continue excédant $[B_"inf", B_"sup"]$ est écrêtée aux bornes de Train.
+ *Encodage strict* : réapplication des encodeurs binaire, `OrdinalEncoder` (avec `unknown_value = -1`) et `OneHotEncoder` (`handle_unknown = "ignore"`).
+ *Normalisation sélective* : `.transform()` via le `StandardScaler`/`MinMaxScaler` entraîné sur Train, suivi d'un réalignement strict des colonnes (`reindex(columns=final_feature_columns)`).

=== Exemple tracé sur un bien immobilier neuf (`housing_data2.csv`)
Pour une maison de caractéristiques brutes `price = 7 500 000`, `area = 6 000`, `bedrooms = 3`, `bathrooms = 2`, `stories = 2`, `parking = 2`, `mainroad = yes`, `basement = yes`, `airconditioning = yes`, `prefarea = yes`, les quatre modèles convergent à l'unanimité vers la classe *`furnished`* :

#data-table(
  columns: (1.5fr, 0.9fr, 0.85fr, 0.85fr, 0.85fr, 1.55fr),
  align: (left, left, right, right, right, left),
  [*Modèle*], [*Classe prédite*], [*P(furn.)*], [*P(semi)*], [*P(unfurn.)*], [*Justification / Règle*],
  [`KNN (k=19)`], [*`furnished`*], [*52.6%*], [26.3%], [21.1%], [Vote des 19 voisins les plus proches],
  [`GaussianNB`], [*`furnished`*], [*86.4%*], [13.3%], [0.3%], [Densité gaussienne haute gamme],
  [`Arbre C4.5`], [*`furnished`*], [*36.6%*], [35.4%], [28.1%], [Feuille `[30, 29, 23]` ($n=82$)],
  [`Arbre CART`], [*`furnished`*], [*36.6%*], [35.4%], [28.1%], [Feuille `[30, 29, 23]` ($n=82$)],
)

Chemin de décision exact extrait par `extract_decision_path()` sur l'arbre C4.5 (coordonnées standardisées) :
`price (1.6044) > -0.6669` $->$ `price (1.6044) > 0.6481` $->$ `area (0.4357) <= 1.4351` $->$ *Feuille `furnished`* (`n = 82`).

Le mode *Prédiction par Lots* (`/api/predict/batch`) accepte un fichier complet (`.csv`, `.xlsx`, `.arff`, `.txt`, jusqu'à `5 000` lignes), écarte automatiquement la colonne cible si elle est présente, applique `transform_single_row()` sur chaque enregistrement, ajoute les colonnes `prediction_datalab` et `confiance`, et propose l'export CSV enrichi.

#ui-frame(
  "assets/screenshots/ui_predict_live.jpg",
  [Étape `06 / Prédiction` (thème Clair) : formulaire généré à partir du schéma brut avec bornes Train affichées sous chaque champ et comparaison simultanée des probabilités des quatre classifieurs.],
)

== Vérification automatisée et assurance qualité

L'intégrité du moteur Flask et du frontend Astro est verrouillée par une double chaîne de vérification exécutable avant chaque déploiement :

```bash
$ cd backend && uv run pytest -v
tests/test_pipeline.py::test_import_formats_and_multisheet_rejection        PASSED [ 20%]
tests/test_pipeline.py::test_full_housing_pipeline_anti_leakage_and_models  PASSED [ 40%]
tests/test_pipeline.py::test_arff_vote_end_to_end                           PASSED [ 60%]
tests/test_pipeline.py::test_universal_formats_iris_txt_zip_json_and_rename PASSED [ 80%]
tests/test_pipeline.py::test_pro_upgrades_macro_projection_batch_and_report PASSED [100%]
============================== 5 passed in 2.43s ===============================
```

Ces cinq scénarios bout-en-bout valident formellement : (1) le rejet des classeurs Excel multi-feuilles (`HTTP 400`), (2) le blocage anti-data-leakage avant split et le blocage outliers post-normalisation, (3) la vérification mathématique $|mu_"train"| < 10^(-3)$ et $|sigma_"train" - 1| < 10^(-3)$ avec exclusion effective des attributs encodés, (4) la cohérence des arbres sérialisés et des chemins de décision, et (5) la projection ACP 2D/3D, le scoring par lots et l'export de rapports HTML/JSON. Côté interface, `npm run check` (`astro check` + TypeScript 5.8) et `npm run build` confirment zéro erreur de typage.

#pagebreak()

// ============================================================================
// SECTION 08 — CONCLUSION GÉNÉRALE & PERSPECTIVES
// ============================================================================
= Conclusion Générale et Perspectives d'Évolution

Ce projet nous a permis de dépasser la simple exécution de notebooks académiques pour bâtir *DataLab*, une véritable plateforme logicielle de fouille de données conjuguant *rigueur scientifique*, *ergonomie éditoriale* et *qualité industrielle*.

Sur le plan méthodologique, l'application traduit chaque règle du module _Modélisation & Simulation_ en contrainte logicielle vérifiable : détection automatique des pièges d'importation et d'exploration, séparation impérative Pré-Split / Post-Split, apprentissage exclusif des statistiques sur `X_train`, priorité stricte du traitement des _outliers_ avant la normalisation, exclusion des variables encodées du scaling, et traçabilité complète des transformations jusque dans l'inférence temps réel.

Sur le plan expérimental, l'évaluation croisée sur quatre jeux de données réels (`housing_data2.csv`, `vote.arff`, `diabete.csv` et `iris.data`) a permis d'illustrer concrètement les mécanismes fondamentaux de l'apprentissage supervisé : compromis biais-variance (KNN $k=1$ vs $k=5$, élagage des arbres C4.5/CART), impact du déséquilibre de classes sur le rappel médical, domination d'attributs informatifs (`physician-fee-freeze` à `90.1%`) et preuve empirique du Zéro Data Leakage.

== Perspectives d'évolution (Feuille de route v2)

Dans une optique Master 1 *High Performance Computing*, plusieurs prolongements naturels s'inscrivent dans la continuité directe de l'architecture modulaire actuelle :

+ *Validation croisée imbriquée (_Nested Cross-Validation_)* : encapsuler l'intégralité de la Phase C dans un `sklearn.pipeline.Pipeline` évalué en $k$-fold stratifié afin d'estimer des intervalles de confiance sur l'exactitude et l'AUC plutôt qu'un unique découpage.
+ *Élargissement du catalogue de modèles et parallélisation HPC* : intégrer des méthodes ensemblistes (*Random Forest*, *Gradient Boosting*) et les *SVM à noyau*, avec parallélisation multi-cœurs (`joblib` / `n_jobs=-1`) pour les recherches sur grille (_GridSearchCV_).
+ *Explicabilité locale avancée* : compléter les chemins de règles des arbres par des valeurs de *Shapley (SHAP)* permettant d'expliquer également les prédictions individuelles de KNN et de Naïve Bayes.
+ *Persistance et passage à l'échelle* : substituer le stockage mémoire `SessionStore` par une persistance *DuckDB / Parquet* afin de traiter des jeux de données volumineux ($> 10^6$ lignes) et de sauvegarder des projets reproductibles d'une session à l'autre.

#v(12pt)
#callout(
  "DÉMARRAGE RAPIDE POUR LA SOUTENANCE",
  [
    Depuis la racine du dépôt GitHub, l'environnement complet (API Flask + interface compilée Astro) se lance sur `http://127.0.0.1:5000` par une commande unique :
    ```bash
    ./start.sh
    ```
    Les quatre jeux de données de démonstration (`housing_data2.csv`, `housing_data2.xlsx`, `vote.arff`, `diabete.csv`) sont accessibles en un clic dès l'ouverture de l'Atelier.
  ],
  accent: navy,
  bg: wash,
)
