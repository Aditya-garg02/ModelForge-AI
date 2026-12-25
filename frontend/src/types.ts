export type Scalar = string | number | boolean | null
export type Column = { name: string; kind: 'number' | 'category'; missing: number; unique: number }
export type Dataset = {
  id: string; version_id: string; version: number; name: string; target: string | null; demo: boolean
  source: string | null; created_at: string
  profile: { rows: number; column_count: number; missing: number; duplicates: number; memory_bytes: number;
    columns: Column[]; preview: Record<string, Scalar>[] }
}
export type Metric = Record<string, number | null>
export type Candidate = { algorithm: string; validation?: number; cv?: number; train?: number;
  selector?: string; candidate_id?: string;
  cv_std?: number; baseline?: number | null; error?: string; duration?: number; cv_scores?: number[];
  generalization_gap?: number; transformed_features?: number }
export type Experiment = {
  id: string; name: string; task: string; algorithm: string; demo: boolean; created_at: string; duration: number
  dataset_version_id: string; metrics: Metric; schema: Record<string, Column['kind']>
  supports_prediction: boolean; basis: string; primary_metric?: string; splits: Record<string, number>
  leaderboard?: Candidate[]; selected_candidate?: string; selector?: string; calibration?: string; calibration_rows?: number;
  detail: { labels?: string[]; confusion?: number[][]; points?: Record<string, number>[];
    confidence_interval?: {metric: string; low: number; high: number; method: string; level: number};
    calibration_curve?: {predicted: number; observed: number; count: number}[];
    roc?: { x: number; y: number }[]; pr?: { x: number; y: number }[];
    positive_class?: string;
    threshold_analysis?: { threshold: number; precision: number; recall: number; f1: number; confusion: number[][] }[];
    probability_curves?: { label: string; roc_auc: number; average_precision: number;
      roc: { x: number; y: number }[]; pr: { x: number; y: number }[] }[];
    classification?: Record<string, Scalar>[]; groups?: { name: string; count: number }[] }
  permutation?: { feature: string; importance: number }[]
  classes?: string[]
  learning_curve?: { rows: number; train: number; validation: number }[]
  optimization?: { algorithm: string; score: number; params: Record<string, Scalar>; importance?: Metric }[]
  config?: Record<string, Scalar>; logs?: string[]
}
export type Activity = { id: string; subject: string; action: string; time: string; demo: boolean }
export type Overview = {
  counts: Record<'datasets' | 'experiments' | 'models' | 'predictions' | 'jobs' | 'deployed', number>
  history: Pick<Experiment, 'id' | 'name' | 'task' | 'metrics' | 'created_at' | 'demo'>[]
  activity: Activity[]; duration: number
}
export type Job = { id: string; status: string; progress: number; logs: string[]; error: string | null;
  experiment_id: string | null; created_at: string; started_at: string | null; finished_at: string | null }
export type Account = { id: string; name: string; guest: boolean; email?: string; token?: string; actor_id?: string | null;
  role?: 'owner' | 'editor' | 'reviewer'; require_approval?: boolean }
export type Prediction = { id: string; prediction: Scalar | number[]; probabilities?: Record<string, number>;
  explanation?: { feature: string; effect: number }[] }
export type PredictionResult = { rows: Prediction[]; count: number; latency_ms: number }
export type ModelVersion = { id: string; version: number; alias: string | null; experiment_id: string; task: string;
  metrics: Metric; schema: Experiment['schema']; dataset: string; dataset_version: number; deployable: boolean;
  limitation: string }
export type RegisteredModel = { id: string; name: string; intended_use: string; demo: boolean; versions: ModelVersion[] }
