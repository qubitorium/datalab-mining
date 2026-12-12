export interface SampleDataset {
  id: string;
  filename: string;
  format: string;
  title: string;
  description: string;
  recommended_target: string | null;
  size_kb?: number;
}

export interface ColumnInfo {
  name: string;
  dtype: string;
  kind: 'numeric' | 'categorical';
  missing_count: number;
  missing_pct: number;
  unique_count: number;
  top_freq_pct: number;
  sample_values: unknown[];
  numeric_in_text: boolean;
  is_id_like: boolean;
}

export interface TrapDiagnostic {
  kind: string;
  severity: 'warning' | 'info';
  column: string | null;
  message: string;
}

export interface EdaOverview {
  dataset_name: string;
  dataset_format: string;
  load_meta: Record<string, unknown> & { warnings?: string[]; recommended_target?: string | null };
  shape: [number, number];
  memory_kb: number;
  total_missing: number;
  duplicate_count: number;
  duplicate_indices: number[];
  duplicate_preview: Record<string, unknown>[];
  columns: ColumnInfo[];
  head_5: Record<string, unknown>[];
  traps: TrapDiagnostic[];
}

export interface NumericSummary {
  column: string;
  count: number;
  min: number | null;
  q1: number | null;
  median: number | null;
  q3: number | null;
  max: number | null;
  mean: number | null;
  std: number | null;
  bins: { x0: number; x1: number; count: number }[];
}

export interface CategoricalSummary {
  column: string;
  count: number;
  unique_count: number;
  missing_count: number;
  values: { label: string; count: number; pct: number }[];
  case_anomalies: { normalized: string; variants: string[] }[];
}

export interface EdaDistributions {
  numeric: NumericSummary[];
  categorical: CategoricalSummary[];
}

export interface CorrelationData {
  columns: string[];
  matrix: number[][];
  matrix_pct: number[][];
  high_pairs: { col_a: string; col_b: string; r: number; pct: number }[];
  threshold?: number;
  message?: string;
}

export interface BoxplotItem {
  column: string;
  count: number;
  min: number;
  q1: number;
  median: number;
  q3: number;
  max: number;
  iqr: number;
  lower_bound: number;
  upper_bound: number;
  whisker_low: number;
  whisker_high: number;
  outlier_count: number;
  outlier_pct: number;
  outlier_values: number[];
}

export interface HistoryEntry {
  id: number;
  phase: string;
  action: string;
  detail: string;
  shape_before: [number, number] | null;
  shape_after: [number, number] | null;
  timestamp: string;
}

export interface NormProofRow {
  column: string;
  train_mean: number;
  train_std: number;
  test_mean: number;
  test_std: number;
  train_min: number;
  train_max: number;
  test_min: number;
  test_max: number;
}

export interface PipelineStatus {
  dataset_loaded: boolean;
  dataset_name: string | null;
  dataset_format: string | null;
  shape: [number, number] | null;
  split_locked: boolean;
  target_col: string | null;
  test_size: number;
  stratify: boolean;
  random_state: number;
  train_shape: [number, number] | null;
  test_shape: [number, number] | null;
  pre_split_numeric: string[];
  pre_split_categorical: string[];
  post_split_numeric: string[];
  post_split_categorical: string[];
  train_nan: number;
  test_nan: number;
  missing_applied: boolean;
  outliers_applied: boolean;
  encoding_applied: boolean;
  normalization_applied: boolean;
  encoded_cols: string[];
  numeric_non_encoded_cols: string[];
  normalization_proof: NormProofRow[];
  scaler_method: string | null;
  iqr_bounds: Record<string, { q1: number; q3: number; iqr: number; lower: number; upper: number; action: string }>;
  imputers: Record<string, { kind: string; strategy: string; value: unknown }>;
  ready_for_models: boolean;
  can_undo: boolean;
  history: HistoryEntry[];
  trained_model_keys: string[];
  classes: string[];
}

export interface TreeNode {
  id: number;
  is_leaf: boolean;
  samples: number;
  impurity: number;
  criterion: string;
  counts: number[];
  predicted_class: string;
  feature?: string;
  threshold?: number;
  left?: TreeNode;
  right?: TreeNode;
}

export interface TrainedModelSummary {
  key: 'knn' | 'naive_bayes' | 'c45' | 'cart';
  name: string;
  algorithm: string;
  params: Record<string, unknown>;
  warnings: string[];
  metrics: {
    accuracy: number;
    precision: number;
    recall: number;
    f1: number;
    roc_auc: number | null;
    train_accuracy?: number;
    train_f1?: number;
    overfit_gap?: number;
  };
  per_class: { class: string; precision: number; recall: number; f1: number; support: number }[];
  confusion_matrix: {
    labels: string[];
    raw: number[][];
    normalized: number[][];
  };
  roc: {
    auc: number | null;
    mode: string | null;
    curve: { fpr: number; tpr: number }[];
    per_class: { class: string; auc: number; curve: { fpr: number; tpr: number }[] }[];
  };
  tree?: TreeNode;
  feature_importances?: { feature: string; importance: number }[];
}

export interface KnnSweepResult {
  cv: number;
  metric: string;
  weights: string;
  is_binary: boolean;
  odd_k_hint: string;
  best_k: number;
  best_accuracy: number;
  points: { k: number; accuracy: number; std: number }[];
}

export interface TreeSweepResult {
  algorithm: 'c45' | 'cart';
  criterion: string;
  max_possible_depth: number;
  best_depth: number;
  best_accuracy: number;
  points: { depth: number; accuracy: number; precision: number; recall: number; f1: number }[];
}

export interface FeatureSchema {
  name: string;
  kind: 'numeric' | 'categorical';
  is_int?: boolean;
  min?: number;
  max?: number;
  median?: number;
  options?: string[];
  default?: string;
}

export interface DecisionPathStep {
  is_leaf: boolean;
  feature?: string;
  value?: number;
  operator?: '<=' | '>';
  threshold?: number;
  samples: number;
  predicted_class?: string;
  counts?: number[];
}

export interface PredictionItem {
  key: string;
  name: string;
  algorithm: string;
  predicted_class: string;
  probabilities: { class: string; probability: number }[];
  decision_path: DecisionPathStep[] | null;
  model_accuracy: number;
}

export interface ProjectionData {
  model_key: string;
  model_name: string;
  classes: string[];
  explained_variance: [number, number, number];
  grid: {
    res: number;
    x_min: number;
    x_max: number;
    y_min: number;
    y_max: number;
    cells: number[];
    confidences: number[];
  };
  points_test: {
    x: number;
    y: number;
    z: number;
    true_idx: number;
    pred_idx: number;
    true_label: string;
    pred_label: string;
    correct: boolean;
    confidence: number;
  }[];
  points_train: {
    x: number;
    y: number;
    z: number;
    true_idx: number;
    true_label: string;
  }[];
}
