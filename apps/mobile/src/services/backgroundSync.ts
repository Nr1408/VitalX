import AsyncStorage from '@react-native-async-storage/async-storage';
import * as BackgroundFetch from 'expo-background-fetch';
import * as TaskManager from 'expo-task-manager';
import { readRecentHealthConnectData } from './healthConnect';
import { getMobileSettings, pushMobileSync } from './vitalxApi';

export const VITALX_BG_SYNC_TASK = 'VITALX_PERIODIC_SYNC';
const LEGACY_BG_TASK = 'VITALX_DAILY_4X_SYNC';
const KEY_AUTO_ENABLED = 'vitalx_auto_sync_enabled';
const KEY_LAST_SYNC_LOG = 'vitalx_last_bg_sync_log';
const KEY_LAST_CLOUD_SLOT = 'vitalx_last_cloud_slot';

// 4 target windows per day (~every 6 hours):
// Morning (05:00-10:59), Midday (11:00-15:59), Evening (16:00-20:59), Night (21:00-04:59)
export function currentSyncSlot(date = new Date()): 'morning' | 'midday' | 'evening' | 'night' {
  const h = date.getHours();
  if (h >= 5 && h < 11) return 'morning';
  if (h >= 11 && h < 16) return 'midday';
  if (h >= 16 && h < 21) return 'evening';
  return 'night';
}

let inFlight: Promise<string> | null = null;

export async function runAllSourcesSync(triggerSlot?: string, requestPermissions = false): Promise<string> {
  if (inFlight) return inFlight;
  inFlight = syncSources(triggerSlot, requestPermissions).finally(() => { inFlight = null; });
  return inFlight;
}

async function syncSources(triggerSlot?: string, requestPermissions = false): Promise<string> {
  const settings = await getMobileSettings();
  const slot = triggerSlot || currentSyncSlot();
  const snapshot = await readRecentHealthConnectData(slot === 'foreground' ? 2 : 7, requestPermissions);
  const now = new Date();
  const cloudSlot = [now.getFullYear(), now.getMonth() + 1, now.getDate(), slot].join('-');
  const previousCloudSlot = await AsyncStorage.getItem(KEY_LAST_CLOUD_SLOT);
  const triggerCloudSync = slot !== 'foreground' && (slot === 'manual' || previousCloudSlot !== cloudSlot);

  const res = await pushMobileSync(settings, snapshot, 'VitalX Android Companion', {
    syncSlot: slot,
    triggerCloudSync,
  });
  if (triggerCloudSync) await AsyncStorage.setItem(KEY_LAST_CLOUD_SLOT, cloudSlot);

  const stamp = `${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} (${slot})`;
  const summary = `${stamp} — ${res.message}${snapshot.warnings.length ? ' Some Health Connect reads failed: ' + snapshot.warnings.join('; ') : ''}`;
  await AsyncStorage.setItem(KEY_LAST_SYNC_LOG, summary);
  return summary;
}

TaskManager.defineTask(VITALX_BG_SYNC_TASK, async () => {
  try {
    const enabled = (await AsyncStorage.getItem(KEY_AUTO_ENABLED)) !== 'false';
    if (!enabled) return BackgroundFetch.BackgroundFetchResult.NoData;
    await runAllSourcesSync(currentSyncSlot());
    return BackgroundFetch.BackgroundFetchResult.NewData;
  } catch {
    return BackgroundFetch.BackgroundFetchResult.Failed;
  }
});

export async function registerPeriodicSync(): Promise<{ registered: boolean; message: string }> {
  try {
    await AsyncStorage.setItem(KEY_AUTO_ENABLED, 'true');
    if (await TaskManager.isTaskRegisteredAsync(LEGACY_BG_TASK)) {
      await BackgroundFetch.unregisterTaskAsync(LEGACY_BG_TASK);
    }
    const isRegistered = await TaskManager.isTaskRegisteredAsync(VITALX_BG_SYNC_TASK);
    if (!isRegistered) {
      await BackgroundFetch.registerTaskAsync(VITALX_BG_SYNC_TASK, {
        // Android schedules this approximately. Actual timing depends on the OS.
        minimumInterval: 15 * 60,
        stopOnTerminate: false,
        startOnBoot: true,
      });
    }
    return {
      registered: true,
      message: 'Periodic background sync registered. Android controls its timing.',
    };
  } catch (err: any) {
    return {
      registered: false,
      message: err?.message || 'Background fetch requires a native Android dev build.',
    };
  }
}

export async function unregisterDailySync(): Promise<void> {
  await AsyncStorage.setItem(KEY_AUTO_ENABLED, 'false');
  const isRegistered = await TaskManager.isTaskRegisteredAsync(VITALX_BG_SYNC_TASK);
  if (isRegistered) {
    await BackgroundFetch.unregisterTaskAsync(VITALX_BG_SYNC_TASK);
  }
}

export async function getBackgroundSyncState(): Promise<{ enabled: boolean; lastLog: string | null }> {
  const [flag, lastLog] = await Promise.all([
    AsyncStorage.getItem(KEY_AUTO_ENABLED),
    AsyncStorage.getItem(KEY_LAST_SYNC_LOG),
  ]);
  return { enabled: flag !== 'false', lastLog };
}
