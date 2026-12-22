import AsyncStorage from '@react-native-async-storage/async-storage';
import type { HealthConnectSnapshot } from './healthConnect';
import type {
  BodyMetric,
  CardioActivity,
  CardioSummary,
  DailyBiometric,
  NutritionEntry,
  NutritionSummary,
  Workout,
  WorkoutSummary,
  AIInsight,
  Snapshot,
} from '../types';

const KEY_URL = 'vitalx_api_url';
const KEY_TOKEN = 'vitalx_sync_token';

export interface MobileSettings {
  apiUrl: string;
  syncToken: string;
}

export async function getMobileSettings(): Promise<MobileSettings> {
  const [apiUrl, syncToken] = await Promise.all([
    AsyncStorage.getItem(KEY_URL),
    AsyncStorage.getItem(KEY_TOKEN),
  ]);
  return {
    apiUrl: apiUrl || 'http://192.168.1.100:8000',
    syncToken: syncToken || 'vitalx-local-sync',
  };
}

export async function saveMobileSettings(settings: MobileSettings): Promise<void> {
  await Promise.all([
    AsyncStorage.setItem(KEY_URL, settings.apiUrl.replace(/\/+$/, '')),
    AsyncStorage.setItem(KEY_TOKEN, settings.syncToken.trim()),
  ]);
}

export async function fetchOverview(apiUrl: string) {
  const res = await fetch(`${apiUrl.replace(/\/+$/, '')}/api/v1/dashboard/overview`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function pushMobileSync(
  settings: MobileSettings,
  snapshot: HealthConnectSnapshot,
  deviceName = 'Android Phone',
  options?: { syncSlot?: string; triggerCloudSync?: boolean }
) {
  const res = await fetch(`${settings.apiUrl.replace(/\/+$/, '')}/api/v1/sync/mobile`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-VitalX-Token': settings.syncToken,
    },
    body: JSON.stringify({
      device_name: deviceName,
      source: 'health_connect',
      sync_slot: options?.syncSlot ?? null,
      trigger_cloud_sync: options?.triggerCloudSync ?? true,
      biometrics: snapshot.biometrics,
      weights: snapshot.weights,
      nutrition: snapshot.nutrition,
      cardio: snapshot.cardio || [],
      hevy_sessions: snapshot.hevy_sessions || [],
      origins: snapshot.origins || [],
    }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json();
}

export async function logQuickWeight(settings: MobileSettings, weightKg: number, bodyFatPct?: number) {
  const res = await fetch(`${settings.apiUrl.replace(/\/+$/, '')}/api/v1/body-metrics`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      weight_kg: weightKg,
      body_fat_pct: bodyFatPct ?? null,
      source: 'mobile_app',
    }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function uploadExportFile(
  settings: MobileSettings,
  endpoint:
    | '/api/v1/connectors/weight/import'
    | '/api/v1/connectors/huawei/import'
    | '/api/v1/connectors/myfitnesspal/import'
    | '/api/v1/connectors/hevy/import'
    | '/api/v1/connectors/strava/import',
  fileUri: string,
  fileName: string,
  mimeType: string
) {
  const formData = new FormData();
  formData.append('file', {
    uri: fileUri,
    name: fileName,
    type: mimeType || 'application/octet-stream',
  } as any);

  const res = await fetch(`${settings.apiUrl.replace(/\/+$/, '')}${endpoint}`, {
    method: 'POST',
    body: formData,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
  return data;
}

// Training data
export async function fetchWorkouts(apiUrl: string): Promise<Workout[]> {
  const res = await fetch(`${apiUrl.replace(/\/+$/, '')}/api/v1/workouts`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function fetchWorkoutSummary(apiUrl: string): Promise<WorkoutSummary> {
  const res = await fetch(`${apiUrl.replace(/\/+$/, '')}/api/v1/workouts/summary`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function fetchCardio(apiUrl: string): Promise<CardioActivity[]> {
  const res = await fetch(`${apiUrl.replace(/\/+$/, '')}/api/v1/cardio`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function fetchCardioSummary(apiUrl: string): Promise<CardioSummary> {
  const res = await fetch(`${apiUrl.replace(/\/+$/, '')}/api/v1/cardio/summary`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

// Biometrics data
export async function fetchBiometrics(apiUrl: string): Promise<DailyBiometric[]> {
  const res = await fetch(`${apiUrl.replace(/\/+$/, '')}/api/v1/biometrics`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function fetchBodyMetrics(apiUrl: string): Promise<BodyMetric[]> {
  const res = await fetch(`${apiUrl.replace(/\/+$/, '')}/api/v1/body-metrics`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

// Nutrition data
export async function fetchNutrition(apiUrl: string): Promise<NutritionEntry[]> {
  const res = await fetch(`${apiUrl.replace(/\/+$/, '')}/api/v1/nutrition`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function fetchNutritionSummary(apiUrl: string): Promise<NutritionSummary> {
  const res = await fetch(`${apiUrl.replace(/\/+$/, '')}/api/v1/nutrition/summary`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function logMeal(
  settings: MobileSettings,
  payload: {
    meal_name: string;
    calories: number;
    protein_g: number;
    carbs_g: number;
    fat_g: number;
    water_ml?: number | null;
  }
): Promise<NutritionEntry> {
  const res = await fetch(`${settings.apiUrl.replace(/\/+$/, '')}/api/v1/nutrition`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

// AI Coach
export async function runAIAnalysis(apiUrl: string): Promise<{ snapshot: Snapshot; insight: AIInsight }> {
  const res = await fetch(`${apiUrl.replace(/\/+$/, '')}/api/v1/ai/analyze`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function chatWithCoach(
  apiUrl: string,
  question: string
): Promise<{ provider: string; answer: string; highlights: string[] }> {
  const res = await fetch(`${apiUrl.replace(/\/+$/, '')}/api/v1/ai/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}
