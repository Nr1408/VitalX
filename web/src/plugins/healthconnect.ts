import { registerPlugin } from '@capacitor/core';

export interface HealthConnectPlugin {
  isAvailable(): Promise<{ available: boolean; status: number }>;
  requestHealthConnectPermissions(): Promise<{ granted: boolean }>;
  getLastSyncTime(): Promise<{ timestamp: number }>;
  setLastSyncTime(options: { timestamp: number }): Promise<{ success: boolean }>;
  readHealthData(options: { startTime: number; endTime: number }): Promise<HealthData>;
  setupBackgroundSync(): Promise<{ success: boolean }>;
  getApiConfig(): Promise<{ apiBaseUrl: string; apiToken: string }>;
  setApiConfig(options: { apiBaseUrl: string; apiToken: string }): Promise<{ success: boolean }>;
  clearSyncHistory(): Promise<{ success: boolean; message: string }>;
}

export interface HealthData {
  steps: any[];
  heartRate: any[];
  sleep: any[];
  weight: any[];
  exercise: any[];
  nutrition: any[];
}

const HealthConnect = registerPlugin<HealthConnectPlugin>('HealthConnect', {
  web: () => {
    // Web implementation (no-op for web browsers)
    return {
      async isAvailable() {
        return { available: false, status: 0 };
      },
      async requestHealthConnectPermissions() {
        return { granted: false };
      },
      async getLastSyncTime() {
        return { timestamp: 0 };
      },
      async setLastSyncTime() {
        return { success: false };
      },
      async readHealthData() {
        return {
          steps: [],
          heartRate: [],
          sleep: [],
          weight: [],
          exercise: [],
          nutrition: []
        };
      },
      async setupBackgroundSync() {
        return { success: false };
      },
      async getApiConfig() {
        return { apiBaseUrl: '', apiToken: '' };
      },
      async setApiConfig() {
        return { success: false };
      },
      async clearSyncHistory() {
        return { success: false, message: '' };
      }
    };
  }
});

export default HealthConnect;
