export interface Snapshot {
  reference_day: string;
  score: number | null;
  status: 'optimal' | 'moderate' | 'low' | 'unknown';
  headline: string;
  readiness_advice: string;
  sleep_component: number | null;
  rhr_component: number | null;
  load_component: number | null;
  acwr: number | null;
  score_coverage: number;
  score_method: string;
  sleep_hours_latest: number | null;
  nap_minutes_latest?: number | null;
  sleep_score_latest: number | null;
  sleep_baseline: number | null;
  rhr_latest: number | null;
  rhr_baseline: number | null;
  hrv_latest: number | null;
  hrv_baseline: number | null;
  steps_latest: number | null;
  steps_avg_7d: number | null;
  acute_load: number;
  chronic_load: number;
  week_strength_load: number;
  week_cardio_load: number;
  week_cardio_km: number;
  week_volume_kg: number;
  latest_weight_kg: number | null;
  weight_delta_14d: number | null;
  calories_latest?: number | null;
  protein_latest_g?: number | null;
  carbs_latest_g?: number | null;
  fat_latest_g?: number | null;
  water_latest_ml?: number | null;
  calories_avg_7d?: number | null;
  protein_avg_7d?: number | null;
  carbs_avg_7d?: number | null;
  fat_avg_7d?: number | null;
  protein_g_per_kg?: number | null;
}

export interface AIInsight {
  provider: string;
  summary: string;
  recommendations: string[];
  risks: string[];
  wins: string[];
  generated_at?: string;
}

export interface RecoveryPoint {
  day: string;
  score: number | null;
  status: string;
  acwr: number | null;
  strength_load: number;
  cardio_load: number;
  total_load: number;
  sleep_hours: number | null;
  nap_minutes?: number | null;
  resting_hr: number | null;
  steps: number | null;
  hrv_ms: number | null;
}

export interface TimelineItem {
  id: string;
  kind: 'workout' | 'cardio' | 'weight';
  source: string;
  title: string;
  subtitle: string;
  timestamp: string;
}

export interface OverviewResponse {
  last_mobile_sync_at?: string | null;
  snapshot: Snapshot;
  insight: AIInsight;
  recovery_series: RecoveryPoint[];
  recent_timeline: TimelineItem[];
  has_demo_data: boolean;
  counts: {
    workouts: number;
    cardio: number;
    weights: number;
    biometrics: number;
    nutrition?: number;
  };
}

export interface WorkoutSet {
  id: number;
  exercise_name: string;
  muscle_group: string;
  set_index: number;
  set_type: string;
  weight_kg: number;
  reps: number;
  rpe: number | null;
  is_pr: boolean;
}

export interface Workout {
  id: number;
  source: string;
  title: string;
  started_at: string;
  duration_minutes: number;
  total_volume_kg: number;
  total_sets: number;
  avg_rpe: number | null;
  muscle_groups: string[];
  notes: string | null;
  workout_url?: string | null;
  is_demo: boolean;
  sets: WorkoutSet[];
}

export interface WorkoutSummary {
  total_workouts: number;
  total_volume_kg: number;
  volume_trend: { date: string; title: string; volume_kg: number; duration_min: number; avg_rpe: number | null }[];
  muscle_breakdown: { muscle: string; volume_kg: number }[];
  personal_records: { exercise: string; muscle_group: string; weight_kg: number; reps: number; est_1rm: number; date: string }[];
}

export interface CardioActivity {
  id: number;
  source: string;
  name: string;
  activity_type: string;
  started_at: string;
  duration_minutes: number;
  distance_km: number;
  elevation_m: number;
  avg_hr: number | null;
  max_hr: number | null;
  avg_pace_min_km: number | null;
  calories: number | null;
  suffer_score: number | null;
}

export interface CardioSummary {
  total_activities: number;
  total_distance_km: number;
  total_minutes: number;
  total_elevation_m: number;
  by_type: { type: string; count: number; distance_km: number; minutes: number }[];
  trend: { date: string; name: string; type: string; distance_km: number; duration_min: number; avg_hr: number | null; pace: number | null; suffer_score: number | null }[];
}

export interface BodyMetric {
  id: number;
  measured_at: string;
  source: string;
  weight_kg: number;
  body_fat_pct: number | null;
  bmi: number | null;
  notes: string | null;
  moving_avg_7d: number | null;
}

export interface DailyBiometric {
  id: number;
  day: string;
  source: string;
  sleep_hours: number | null;
  nap_minutes?: number | null;
  deep_sleep_min: number | null;
  rem_sleep_min: number | null;
  light_sleep_min: number | null;
  awake_min: number | null;
  sleep_score: number | null;
  resting_hr: number | null;
  avg_hr: number | null;
  hrv_ms: number | null;
  steps: number | null;
  active_calories: number | null;
}

export interface ConnectorInfo {
  key: string;
  display_name: string;
  status: string;
  config: Record<string, any>;
  last_synced_at: string | null;
  last_message: string | null;
}

export interface SyncLog {
  id: number;
  source: string;
  action: string;
  status: string;
  records_processed: number;
  message: string;
  created_at: string;
}

export interface NutritionEntry {
  id: number;
  day: string;
  meal_name: string;
  source: string;
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number | null;
  sugar_g: number | null;
  sodium_mg: number | null;
  water_ml: number | null;
  notes: string | null;
}

export interface NutritionSummary {
  calorie_target: number;
  protein_target_g: number;
  latest_day: {
    day: string;
    calories: number;
    protein_g: number;
    carbs_g: number;
    fat_g: number;
    fiber_g: number;
    water_ml: number;
    meals: number;
  } | null;
  avg_7d: {
    calories: number;
    protein_g: number;
    carbs_g: number;
    fat_g: number;
    water_ml: number;
  };
  daily_trend: {
    day: string;
    calories: number;
    protein_g: number;
    carbs_g: number;
    fat_g: number;
    water_ml: number;
  }[];
}

export interface SyncSchedule {
  enabled: boolean;
  slots: string[];
  auto_analyze_after_sync: boolean;
  last_triggered_slot: string;
  last_synced_at: string | null;
  last_message: string | null;
}

export interface MobilePairingInfo {
  api_url: string;
  sync_endpoint: string;
  sync_token: string;
  schedule?: SyncSchedule;
  instructions: string[];
}
