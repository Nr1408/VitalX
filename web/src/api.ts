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

// Use production API URL for Capacitor apps, relative paths for web
const API_BASE_URL = (() => {
  const protocol = window.location.protocol;
  const href = window.location.href;
  const hostname = window.location.hostname;

  // Debug logging
  console.log('[VitalX] Window location protocol:', protocol);
  console.log('[VitalX] Window location href:', href);
  console.log('[VitalX] Window location hostname:', hostname);

  // Check for Capacitor - can be capacitor:// or https://localhost or http://localhost
  if (protocol === 'capacitor:' ||
    href.startsWith('capacitor://') ||
    hostname === 'localhost' ||
    href.includes('://localhost/')) {
    console.log('[VitalX] Detected Capacitor app, using Vercel API');
    return 'https://vital-x-xi.vercel.app';
  }

  // For web on Vercel, also use full URL (Vercel frontend and backend are same domain)
  console.log('[VitalX] Detected web browser, using relative API (same domain)');
  return '';
})();

console.log('[VitalX] API_BASE_URL set to:', API_BASE_URL);

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  console.log('[VitalX] Making request to:', url);
  const res = await fetch(url, options);
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    const body = await res.text();
    if (!body) throw new Error(detail);
    try {
      const data = JSON.parse(body);
      detail = typeof data === 'string' ? data : data.detail || JSON.stringify(data);
    } catch {
      detail = body;
    }
    console.error('[VitalX] API Error:', detail);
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
  syncHevy: (force = false) => request<{ message: string }>(`/api/v1/connectors/hevy/sync${force ? '?force=true' : ''}`, { method: 'POST' }),
  getHuaweiAuthUrl: () => request<{ auth_url: string; redirect_uri: string; scopes: string[] }>('/api/v1/connectors/huawei/auth-url'),
  syncHuawei: (days = 90) => request<{ message: string; processed: number; warnings?: string[] }>(`/api/v1/connectors/huawei/sync?days=${days}`, { method: 'POST' }),
  disconnectHuawei: () => request<{ message: string }>('/api/v1/connectors/huawei/disconnect', { method: 'POST' }),
  fixWorkoutVolumes: () => request<{ message: string; fixed: number }>('/api/v1/connectors/admin/fix-workout-volumes', { method: 'POST' }),
  uploadFile: async (endpoint: string, file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return request<{ message: string }>(endpoint, { method: 'POST', body: fd });
  },
  getMobileInfo: () => request<MobilePairingInfo>('/api/v1/sync/mobile/info'),
  loadDemo: () => request<{ message: string }>('/api/v1/connectors/demo/load', { method: 'POST' }),
  clearDemo: () => request<{ message: string }>('/api/v1/connectors/demo/clear', { method: 'POST' }),
};
