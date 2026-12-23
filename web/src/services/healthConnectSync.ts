import { Capacitor } from '@capacitor/core';
import HealthConnect, { type PermissionStatusResult, type SyncResult } from '../plugins/healthconnect';

export interface SyncStatus {
  available: boolean;
  updateRequired: boolean;
  permissionsGranted: boolean;
  allPermissionsGranted: boolean;
  grantedCount: number;
  totalCount: number;
  lastSyncTime: number | null;
  syncing: boolean;
  recordsSynced: number;
  lastMessage: string | null;
  error: string | null;
}

class HealthConnectSyncService {
  private listeners: Array<(status: SyncStatus) => void> = [];
  private status: SyncStatus = {
    available: false,
    updateRequired: false,
    permissionsGranted: false,
    allPermissionsGranted: false,
    grantedCount: 0,
    totalCount: 10,
    lastSyncTime: null,
    syncing: false,
    recordsSynced: 0,
    lastMessage: null,
    error: null,
  };

  constructor() {
    void this.initialize();
  }

  async refreshStatus(): Promise<SyncStatus> {
    if (!Capacitor.isNativePlatform()) {
      return this.getStatus();
    }

    try {
      const { available, updateRequired } = await HealthConnect.isAvailable();
      if (!available) {
        this.updateStatus({
          available: false,
          updateRequired: Boolean(updateRequired),
          permissionsGranted: false,
          allPermissionsGranted: false,
          error: updateRequired
            ? 'Health Connect needs to be installed or updated from the Play Store'
            : 'Health Connect not available on this device',
        });
        return this.getStatus();
      }

      const [permStatus, syncTime] = await Promise.all([
        HealthConnect.getHealthConnectPermissionsStatus(),
        HealthConnect.getLastSyncTime(),
      ]);

      this.updateStatus({
        available: true,
        updateRequired: false,
        permissionsGranted: permStatus.granted,
        allPermissionsGranted: permStatus.allGranted,
        grantedCount: permStatus.grantedCount,
        totalCount: permStatus.totalCount,
        lastSyncTime: syncTime.timestamp > 0 ? syncTime.timestamp : null,
        error: null,
      });
    } catch (error: any) {
      console.error('Failed to refresh Health Connect status:', error);
      this.updateStatus({ error: error.message || 'Failed to check Health Connect status' });
    }

    return this.getStatus();
  }

  private async initialize() {
    await this.refreshStatus();
  }

  async requestPermissions(): Promise<PermissionStatusResult> {
    if (!Capacitor.isNativePlatform()) {
      throw new Error('Health Connect permissions are only available on Android');
    }

    const { available, updateRequired } = await HealthConnect.isAvailable();
    if (!available) {
      if (updateRequired) {
        throw new Error('Health Connect needs to be installed or updated from the Play Store');
      }
      throw new Error('Health Connect is not available on this device');
    }

    const permResult = await HealthConnect.requestHealthConnectPermissions();
    this.updateStatus({
      available: true,
      updateRequired: false,
      permissionsGranted: permResult.granted,
      allPermissionsGranted: permResult.allGranted,
      grantedCount: permResult.grantedCount,
      totalCount: permResult.totalCount,
      error: permResult.granted ? null : 'Health Connect permissions not granted',
    });

    return permResult;
  }

  async openSettings(): Promise<void> {
    if (!Capacitor.isNativePlatform()) {
      return;
    }
    await HealthConnect.openHealthConnectSettings();
  }

  async setupSync(apiBaseUrl: string, apiToken: string): Promise<SyncResult> {
    if (!Capacitor.isNativePlatform()) {
      throw new Error('Health Connect sync only available on Android');
    }

    try {
      const { available, updateRequired } = await HealthConnect.isAvailable();
      if (!available) {
        if (updateRequired) {
          throw new Error('Health Connect needs to be installed or updated from the Play Store');
        }
        throw new Error('Health Connect is not installed or not available');
      }

      // Save API config first so background/manual sync is ready as soon as permissions are granted
      await HealthConnect.setApiConfig({ apiBaseUrl, apiToken });

      // Request Health Connect permissions
      const permResult = await this.requestPermissions();
      if (!permResult.granted) {
        throw new Error(
          'Health Connect permissions were not granted. If no prompt appeared, tap "Open Health Connect" to enable permissions.'
        );
      }

      // Enable periodic background sync
      await HealthConnect.setupBackgroundSync();

      // Immediately sync all available Health Connect data
      return await this.manualSync();
    } catch (error: any) {
      console.error('Failed to setup Health Connect sync:', error);
      this.updateStatus({ error: error.message });
      throw error;
    }
  }

  async manualSync(): Promise<SyncResult> {
    if (!Capacitor.isNativePlatform()) {
      throw new Error('Health Connect sync only available on Android');
    }

    this.updateStatus({ syncing: true, error: null });

    try {
      // Check permissions before attempting sync; trigger request if missing
      let permStatus = await HealthConnect.getHealthConnectPermissionsStatus();
      if (!permStatus.granted) {
        permStatus = await this.requestPermissions();
        if (!permStatus.granted) {
          throw new Error(
            'Health Connect permissions not granted. Tap "Open Health Connect" to allow VitalX access.'
          );
        }
      }

      this.updateStatus({
        permissionsGranted: permStatus.granted,
        allPermissionsGranted: permStatus.allGranted,
        grantedCount: permStatus.grantedCount,
        totalCount: permStatus.totalCount,
      });

      const result = await HealthConnect.readHealthData();

      this.updateStatus({
        lastSyncTime: result.lastSyncTime > 0 ? result.lastSyncTime : Date.now(),
        recordsSynced: result.recordsSynced,
        lastMessage: result.message,
        syncing: false,
        error: null,
      });

      return result;
    } catch (error: any) {
      console.error('Manual sync failed:', error);
      this.updateStatus({
        syncing: false,
        error: error.message || 'Sync failed',
      });
      throw error;
    }
  }

  getStatus(): SyncStatus {
    return { ...this.status };
  }

  subscribe(listener: (status: SyncStatus) => void) {
    this.listeners.push(listener);
    listener(this.status);

    return () => {
      this.listeners = this.listeners.filter((l) => l !== listener);
    };
  }

  private updateStatus(update: Partial<SyncStatus>) {
    this.status = { ...this.status, ...update };
    this.listeners.forEach((listener) => listener(this.status));
  }

  async isHealthConnectConfigured(): Promise<boolean> {
    if (!Capacitor.isNativePlatform()) {
      return false;
    }

    try {
      const [{ apiBaseUrl, apiToken }, permStatus] = await Promise.all([
        HealthConnect.getApiConfig(),
        HealthConnect.getHealthConnectPermissionsStatus(),
      ]);
      return Boolean(apiBaseUrl && apiToken && permStatus.granted);
    } catch {
      return false;
    }
  }
}

export const healthConnectSync = new HealthConnectSyncService();
