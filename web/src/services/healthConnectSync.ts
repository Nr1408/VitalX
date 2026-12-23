import { Capacitor } from '@capacitor/core';
import HealthConnect from '../plugins/healthconnect';

export interface SyncStatus {
  lastSyncTime: number | null;
  syncing: boolean;
  recordsSynced: number;
  error: string | null;
}

class HealthConnectSyncService {
  private listeners: Array<(status: SyncStatus) => void> = [];
  private status: SyncStatus = {
    lastSyncTime: null,
    syncing: false,
    recordsSynced: 0,
    error: null
  };

  constructor() {
    this.initialize();
  }

  private async initialize() {
    if (!Capacitor.isNativePlatform()) {
      return;
    }

    try {
      const { available } = await HealthConnect.isAvailable();
      if (!available) {
        this.updateStatus({ error: 'Health Connect not available' });
        return;
      }

      // Load last sync time
      const { timestamp } = await HealthConnect.getLastSyncTime();
      this.updateStatus({ lastSyncTime: timestamp > 0 ? timestamp : null });
    } catch (error: any) {
      console.error('Failed to initialize Health Connect sync:', error);
      this.updateStatus({ error: error.message });
    }
  }

  async setupSync(apiBaseUrl: string, apiToken: string) {
    if (!Capacitor.isNativePlatform()) {
      throw new Error('Health Connect sync only available on Android');
    }

    try {
      // Check if Health Connect is available
      const { available } = await HealthConnect.isAvailable();
      if (!available) {
        throw new Error('Health Connect is not installed or not available');
      }

      // Request permissions
      const { granted } = await HealthConnect.requestPermissions();
      if (!granted) {
        throw new Error('Health Connect permissions not granted');
      }

      // Store API config
      await HealthConnect.setApiConfig({ apiBaseUrl, apiToken });

      // Setup background sync
      await HealthConnect.setupBackgroundSync();

      this.updateStatus({ error: null });
      return true;
    } catch (error: any) {
      console.error('Failed to setup Health Connect sync:', error);
      this.updateStatus({ error: error.message });
      throw error;
    }
  }

  async manualSync() {
    if (!Capacitor.isNativePlatform()) {
      return;
    }

    this.updateStatus({ syncing: true, error: null });

    try {
      // Trigger a manual read (the actual sync happens in background worker)
      const now = Date.now();
      const sevenDaysAgo = now - (7 * 24 * 60 * 60 * 1000);
      
      await HealthConnect.readHealthData({
        startTime: sevenDaysAgo,
        endTime: now
      });

      // Update sync time
      await HealthConnect.setLastSyncTime({ timestamp: now });
      
      this.updateStatus({ 
        lastSyncTime: now, 
        syncing: false 
      });
    } catch (error: any) {
      console.error('Manual sync failed:', error);
      this.updateStatus({ 
        syncing: false, 
        error: error.message 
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
      this.listeners = this.listeners.filter(l => l !== listener);
    };
  }

  private updateStatus(update: Partial<SyncStatus>) {
    this.status = { ...this.status, ...update };
    this.listeners.forEach(listener => listener(this.status));
  }

  async isHealthConnectConfigured(): Promise<boolean> {
    if (!Capacitor.isNativePlatform()) {
      return false;
    }

    try {
      const { apiBaseUrl, apiToken } = await HealthConnect.getApiConfig();
      return !!(apiBaseUrl && apiToken);
    } catch {
      return false;
    }
  }
}

export const healthConnectSync = new HealthConnectSyncService();
