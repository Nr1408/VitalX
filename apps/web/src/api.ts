import type {
  AIInsight,
  BodyMetric,
  CardioActivity,
  CardioSummary,
  ConnectorInfo,
  DailyBiometric,
  MobilePairingInfo,
  NutritionEntry,
  NutritionSummary,
  OverviewResponse,
  Snapshot,
  SyncLog,
  SyncSchedule,
  Workout,
  WorkoutSummary,
} from './types';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(path, options);
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail || JSON.stringify(data);
    } catch {
      detail = await res.text();
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  getOverview: () => request<OverviewResponse>('/api/v1/dashboard/overview'),
  getWorkouts: () => request<Workout[]>('/api/v1/workouts'),
  getWorkoutSummary: () => request<WorkoutSummary>('/api/v1/workouts/summary'),
  getCardio: () => request<CardioActivity[]>('/api/v1/cardio'),
  getCardioSummary: () => request<CardioSummary>('/api/v1/cardio/summary'),
  getBodyMetrics: () => request<BodyMetric[]>('/api/v1/body-metrics'),
  logWeight: (payload: { weight_kg: number; body_fat_pct?: number | null; notes?: string }) =>
    request<BodyMetric>('/api/v1/body-metrics', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getBiometrics: () => request<DailyBiometric[]>('/api/v1/biometrics'),
  getNutrition: () => request<NutritionEntry[]>('/api/v1/nutrition'),
  getNutritionSummary: () => request<NutritionSummary>('/api/v1/nutrition/summary'),
  logMeal: (payload: {
    meal_name: string;
    calories: number;
    protein_g: number;
    carbs_g: number;
    fat_g: number;
    water_ml?: number | null;
  }) =>
    request<NutritionEntry>('/api/v1/nutrition', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getSyncSchedule: () => request<SyncSchedule>('/api/v1/sync/mobile/schedule'),
  updateSyncSchedule: (payload: { enabled: boolean; slots: string[]; auto_analyze_after_sync: boolean }) =>
    request<SyncSchedule>('/api/v1/sync/mobile/schedule', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  syncAllSources: () => request<{ trigger: string; results: Record<string, any> }>('/api/v1/sync/mobile/all', { method: 'POST' }),
  runAIAnalysis: () => request<{ snapshot: Snapshot; insight: AIInsight }>('/api/v1/ai/analyze', { method: 'POST' }),
  chatCoach: (question: string) =>
    request<{ provider: string; answer: string; highlights: string[] }>('/api/v1/ai/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    }),
  getConnectors: () => request<{ connectors: ConnectorInfo[]; logs: SyncLog[] }>('/api/v1/connectors'),
  updateConnector: (key: string, config: Record<string, any>) =>
    request(`/api/v1/connectors/${key}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ config }),
    }),
  syncHevy: () => request<{ message: string }>('/api/v1/connectors/hevy/sync', { method: 'POST' }),
  syncStrava: () => request<{ message: string }>('/api/v1/connectors/strava/sync', { method: 'POST' }),
  getStravaAuthUrl: () => request<{ url: string }>('/api/v1/connectors/strava/auth-url'),
  uploadFile: async (endpoint: string, file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return request<{ message: string }>(endpoint, { method: 'POST', body: fd });
  },
  getMobileInfo: () => request<MobilePairingInfo>('/api/v1/sync/mobile/info'),
  loadDemo: () => request<{ message: string }>('/api/v1/connectors/demo/load', { method: 'POST' }),
  clearDemo: () => request<{ message: string }>('/api/v1/connectors/demo/clear', { method: 'POST' }),
};
