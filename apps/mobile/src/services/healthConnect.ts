import { Platform } from 'react-native';
import type { RecordType } from 'react-native-health-connect';

export interface HealthConnectSnapshot {
  biometrics: Array<{
    day: string;
    sleep_hours?: number;
    deep_sleep_min?: number;
    rem_sleep_min?: number;
    light_sleep_min?: number;
    awake_min?: number;
    resting_hr?: number;
    avg_hr?: number;
    hrv_ms?: number;
    steps?: number;
    active_calories?: number;
  }>;
  weights: Array<{ external_id?: string; measured_at: string; weight_kg: number; body_fat_pct?: number; source: string }>;
  nutrition: Array<{
    day: string; meal_name: string; calories: number; protein_g: number; carbs_g: number;
    fat_g: number; fiber_g?: number; sugar_g?: number; sodium_mg?: number; source: string;
  }>;
  cardio: Array<{
    external_id?: string; name: string; activity_type: string; started_at: string;
    duration_minutes: number; distance_km: number; avg_hr?: number; calories?: number; source: string;
  }>;
  hevy_sessions: Array<{
    record_id: string; title: string; started_at: string; ended_at: string;
    timezone_offset_minutes: number; workout_url?: string;
  }>;
  origins: string[];
  warnings: string[];
}

const READ_TYPES = [
  'Steps', 'SleepSession', 'HeartRate', 'RestingHeartRate', 'HeartRateVariabilityRmssd',
  'Weight', 'BodyFat', 'Nutrition', 'ExerciseSession', 'Distance', 'ActiveCaloriesBurned',
  'TotalCaloriesBurned',
] as const;

async function loadHealthConnect() {
  if (Platform.OS !== 'android') return null;
  try { return await import('react-native-health-connect'); } catch { return null; }
}

export async function checkHealthConnectAvailability(): Promise<{ available: boolean; reason: string }> {
  const hc = await loadHealthConnect();
  if (!hc) return { available: false, reason: 'Health Connect requires a native Android build.' };
  try {
    const ready = await hc.initialize();
    return { available: ready, reason: ready ? 'Health Connect ready.' : 'Health Connect is unavailable.' };
  } catch (err: any) {
    return { available: false, reason: err?.message || 'Unable to initialize Health Connect.' };
  }
}

function localDay(iso: string): string {
  const d = new Date(iso);
  return [d.getFullYear(), String(d.getMonth() + 1).padStart(2, '0'), String(d.getDate()).padStart(2, '0')].join('-');
}

function origin(record: any): string {
  return String(record.metadata?.dataOrigin || '').toLowerCase();
}

function sourceName(record: any): string {
  const app = origin(record);
  if (app === 'com.hevy') return 'hevy';
  if (app.includes('openscale')) return 'openscale';
  if (app.includes('myfitnesspal')) return 'myfitnesspal';
  if (app.includes('strava')) return 'cardio';
  if (app.includes('gadgetbridge')) return 'gadgetbridge';
  return app.slice(0, 48) || 'health_connect';
}

export function extractHevyLink(notes?: string): string | undefined {
  const match = notes?.match(/https?:\/\/(?:www\.)?hevy\.com\/workout\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})(?![0-9a-f-])/i);
  return match ? 'https://hevy.com/workout/' + match[1].toLowerCase() : undefined;
}

export async function readRecentHealthConnectData(days = 7, requestPermissions = false): Promise<HealthConnectSnapshot> {
  const hc = await loadHealthConnect();
  if (!hc) throw new Error('Health Connect library not available. This requires a native Android build (not Expo Go).');

  let initialized = false;
  try {
    initialized = await hc.initialize();
  } catch (err: any) {
    console.error('[HealthConnect] Initialize failed:', err);
    throw new Error(`Health Connect initialization failed: ${err?.message || 'Unknown error'}. Make sure Health Connect app is installed and up to date.`);
  }

  if (!initialized) {
    throw new Error('Health Connect is not available on this device. Install the Health Connect app from Play Store.');
  }

  if (requestPermissions) {
    console.log('[HealthConnect] Requesting permissions for', READ_TYPES.length, 'data types');
    try {
      const permissionResult = await hc.requestPermission(READ_TYPES.map(recordType => ({ accessType: 'read' as const, recordType })));
      console.log('[HealthConnect] Permission request completed:', permissionResult);
    } catch (err: any) {
      console.error('[HealthConnect] Permission request failed:', err);
      throw new Error(`Permission request failed: ${err?.message || 'Unknown error'}. Please grant permissions manually:\n1. Open Health Connect app\n2. Tap "App permissions"\n3. Find "VitalX Mobile"\n4. Enable all data types`);
    }
    // This permission is optional and is available only on supported Android versions.
    try {
      await hc.requestPermission([{ accessType: 'read', recordType: 'BackgroundAccessPermission' }]);
      console.log('[HealthConnect] Background permission requested');
    } catch (err) {
      console.log('[HealthConnect] Background permission not available (expected on some Android versions)');
    }
  }

  const granted = await hc.getGrantedPermissions();
  console.log('[HealthConnect] Granted permissions:', granted.length);
  const allowed = new Set(granted.filter(p => p.accessType === 'read').map(p => p.recordType));

  if (!READ_TYPES.some(t => allowed.has(t))) {
    console.error('[HealthConnect] No permissions granted. Allowed set:', Array.from(allowed));
    throw new Error(`No Health Connect permissions granted. ${granted.length === 0 ? 'No permissions found.' : `Found ${granted.length} permissions but none for reading data.`}\n\nPlease grant permissions:\n1. Open Health Connect app\n2. Go to "App permissions"\n3. Find "VitalX Mobile"\n4. Enable all data types (Sleep, Steps, Heart Rate, Weight, etc.)`);
  }
  const end = new Date();
  const timeRangeFilter = {
    operator: 'between' as const,
    startTime: new Date(end.getTime() - days * 86400000).toISOString(),
    endTime: end.toISOString(),
  };
  const warnings: string[] = [];
  async function readAll(type: RecordType): Promise<any[]> {
    if (!allowed.has(type)) return [];
    const records: any[] = [];
    let pageToken: string | undefined;
    try {
      do {
        const result = await hc!.readRecords(type, { timeRangeFilter, pageSize: 1000, pageToken });
        records.push(...result.records);
        pageToken = result.pageToken || undefined;
      } while (pageToken);
    } catch (err: any) {
      warnings.push(type + ': ' + (err?.message || 'read failed'));
    }
    return records;
  }
  const [steps, sleep, hr, rhr, hrv, weights, fat, nutrition, exercise, distance, active, total] =
    await Promise.all(READ_TYPES.map(readAll));

  type Day = {
    steps?: number; sleep_hours?: number; deep_sleep_min?: number; rem_sleep_min?: number;
    light_sleep_min?: number; awake_min?: number; resting_hr?: number; hrv_ms?: number;
    active_calories?: number; samples: number[];
  };
  const byDay: Record<string, Day> = {};
  const ensure = (time: string) => {
    const day = localDay(time);
    if (!byDay[day]) byDay[day] = { samples: [] };
    return byDay[day];
  };
  for (const r of steps) { const d = ensure(r.startTime); d.steps = (d.steps || 0) + (r.count || 0); }
  for (const r of sleep) {
    const d = ensure(r.endTime);
    const stages = r.stages || [];
    const minutes = (a: string, b: string) => Math.max(0, (Date.parse(b) - Date.parse(a)) / 60000);
    const asleep = stages.length
      ? stages.filter((s: any) => [2, 4, 5, 6].includes(s.stage)).reduce((n: number, s: any) => n + minutes(s.startTime, s.endTime), 0)
      : minutes(r.startTime, r.endTime);
    d.sleep_hours = (d.sleep_hours || 0) + asleep / 60;
    for (const s of stages) {
      const field = ({ 1: 'awake_min', 3: 'awake_min', 4: 'light_sleep_min', 5: 'deep_sleep_min', 6: 'rem_sleep_min' } as const)[s.stage as 1 | 3 | 4 | 5 | 6];
      if (field) d[field] = (d[field] || 0) + minutes(s.startTime, s.endTime);
    }
  }
  for (const r of rhr) ensure(r.time).resting_hr = r.beatsPerMinute;
  for (const r of hrv) ensure(r.time).hrv_ms = r.heartRateVariabilityMillis;
  for (const r of hr) for (const sample of r.samples || []) ensure(sample.time || r.startTime).samples.push(sample.beatsPerMinute);
  for (const r of active) {
    const d = ensure(r.startTime);
    d.active_calories = (d.active_calories || 0) + (r.energy?.inKilocalories || 0);
  }
  const biometrics = Object.entries(byDay).map(([day, d]) => ({
    day, steps: d.steps, sleep_hours: d.sleep_hours, deep_sleep_min: d.deep_sleep_min,
    rem_sleep_min: d.rem_sleep_min, light_sleep_min: d.light_sleep_min, awake_min: d.awake_min,
    resting_hr: d.resting_hr, hrv_ms: d.hrv_ms, active_calories: d.active_calories,
    avg_hr: d.samples.length ? d.samples.reduce((a, b) => a + b, 0) / d.samples.length : undefined,
  }));
  const weightItems = weights.filter(w => w.weight?.inKilograms > 0).map(w => {
    const matchingFat = fat.filter(f => origin(f) === origin(w) && Math.abs(Date.parse(f.time) - Date.parse(w.time)) <= 120000);
    matchingFat.sort((a, b) => Math.abs(Date.parse(a.time) - Date.parse(w.time)) - Math.abs(Date.parse(b.time) - Date.parse(w.time)));
    return {
      external_id: w.metadata?.id,
      measured_at: w.time, weight_kg: Number(w.weight.inKilograms.toFixed(2)),
      body_fat_pct: matchingFat[0]?.percentage, source: sourceName(w),
    };
  });
  const mealMap: Record<string, HealthConnectSnapshot['nutrition'][number]> = {};
  const mealLabel = (t: number) => ({ 1: 'Breakfast', 2: 'Lunch', 3: 'Dinner', 4: 'Snacks' } as Record<number, string>)[t] || 'Daily Total';
  for (const r of nutrition) {
    const day = localDay(r.startTime), source = sourceName(r), meal = r.name || mealLabel(r.mealType);
    const key = JSON.stringify([day, source, meal]);
    if (!mealMap[key]) mealMap[key] = { day, source, meal_name: meal, calories: 0, protein_g: 0, carbs_g: 0, fat_g: 0, fiber_g: 0, sugar_g: 0, sodium_mg: 0 };
    const m = mealMap[key];
    m.calories += r.energy?.inKilocalories || 0;
    m.protein_g += r.protein?.inGrams || 0;
    m.carbs_g += r.totalCarbohydrate?.inGrams || 0;
    m.fat_g += r.totalFat?.inGrams || 0;
    m.fiber_g! += r.dietaryFiber?.inGrams || 0;
    m.sugar_g! += r.sugar?.inGrams || 0;
    m.sodium_mg! += (r.sodium?.inGrams || 0) * 1000;
  }
  const hevySessions: HealthConnectSnapshot['hevy_sessions'] = [];
  const cardio: HealthConnectSnapshot['cardio'] = [];
  const overlap = (a: any, b: any) => origin(a) === origin(b) &&
    Date.parse(a.startTime) < Date.parse(b.endTime) && Date.parse(a.endTime) > Date.parse(b.startTime);
  const typeMap: Record<number, string> = { 8: 'Bike', 9: 'Bike', 37: 'Hike', 56: 'Run', 57: 'Run', 73: 'Swim', 74: 'Swim', 79: 'Walk' };
  for (const ex of exercise) {
    const source = sourceName(ex);
    if (source === 'hevy') {
      hevySessions.push({
        record_id: ex.metadata?.id || ex.startTime, title: ex.title || 'Hevy Workout',
        started_at: ex.startTime, ended_at: ex.endTime,
        timezone_offset_minutes: -new Date(ex.startTime).getTimezoneOffset(), workout_url: extractHevyLink(ex.notes),
      });
      continue;
    }
    if (origin(ex).includes('strava') && [70, 81].includes(ex.exerciseType) &&
      hevySessions.some(h => Math.abs(Date.parse(h.started_at) - Date.parse(ex.startTime)) < 600000)) continue;
    const activity = typeMap[ex.exerciseType] || 'Workout';
    const samples = hr.filter(r => overlap(ex, r)).flatMap(r => r.samples || [])
      .filter(s => Date.parse(s.time) >= Date.parse(ex.startTime) && Date.parse(s.time) <= Date.parse(ex.endTime));
    const km = distance.filter(r => overlap(ex, r)).reduce((n, r) => n + (r.distance?.inKilometers || 0), 0);
    const calories = total.filter(r => overlap(ex, r)).reduce((n, r) => n + (r.energy?.inKilocalories || 0), 0);
    cardio.push({
      external_id: 'hc-ex:' + (ex.metadata?.id || ex.startTime), name: ex.title || activity,
      activity_type: activity, started_at: ex.startTime,
      duration_minutes: Math.max(0, (Date.parse(ex.endTime) - Date.parse(ex.startTime)) / 60000),
      distance_km: km, calories: calories || undefined,
      avg_hr: samples.length ? samples.reduce((n, s) => n + s.beatsPerMinute, 0) / samples.length : undefined,
      source,
    });
  }
  const origins = [...new Set([steps, sleep, rhr, hr, hrv, weights, fat, nutrition, exercise, distance, active, total]
    .flat().map(sourceName))];
  return {
    biometrics, weights: weightItems, nutrition: Object.values(mealMap), cardio,
    hevy_sessions: hevySessions, origins, warnings
  };
}
