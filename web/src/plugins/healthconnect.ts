import { registerPlugin } from '@capacitor/core';

export interface PermissionStatusResult {
  granted: boolean;
  allGranted: boolean;
  grantedCount: number;
  totalCount: number;
  grantedPermissions: string[];
}

export interface SyncResult {
  success: boolean;
  message: string;
  recordsSynced: number;
  biometricDays: number;
  weights: number;
  cardio: number;
  hevySessions: number;
  nutrition: number;
  lastSyncTime: number;
}

export interface HealthConnectPlugin {
  isAvailable(): Promise<{ available: boolean; updateRequired?: boolean; status: number }>;
  getHealthConnectPermissionsStatus(): Promise<PermissionStatusResult>;
  requestHealthConnectPermissions(): Promise<PermissionStatusResult>;
  openHealthConnectSettings(): Promise<{ opened: boolean }>;
  getLastSyncTime(): Promise<{ timestamp: number }>;
  setLastSyncTime(options: { timestamp: number }): Promise<{ success: boolean }>;
  readHealthData(options?: { startTime?: number; endTime?: number }): Promise<SyncResult>;
  setupBackgroundSync(): Promise<{ success: boolean }>;
  getApiConfig(): Promise<{ apiBaseUrl: string; apiToken: string }>;
  setApiConfig(options: { apiBaseUrl: string; apiToken: string }): Promise<{ success: boolean }>;
  clearSyncHistory(): Promise<{ success: boolean; message: string }>;
}

const HealthConnect = registerPlugin<HealthConnectPlugin>('HealthConnect', {
  web: () => {
    return {
      async isAvailable() {
        return { available: false, updateRequired: false, status: 0 };
      },
      async getHealthConnectPermissionsStatus() {
        return {
          granted: false,
          allGranted: false,
          grantedCount: 0,
          totalCount: 10,
          grantedPermissions: [],
        };
      },
      async requestHealthConnectPermissions() {
        return {
          granted: false,
          allGranted: false,
          grantedCount: 0,
          totalCount: 10,
          grantedPermissions: [],
        };
      },
      async openHealthConnectSettings() {
        return { opened: false };
      },
      async getLastSyncTime() {
        return { timestamp: 0 };
      },
      async setLastSyncTime() {
        return { success: false };
      },
      async readHealthData() {
        return {
          success: false,
          message: 'Health Connect is only available on Android',
          recordsSynced: 0,
          biometricDays: 0,
          weights: 0,
          cardio: 0,
          hevySessions: 0,
          nutrition: 0,
          lastSyncTime: 0,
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
      },
    };
  },
});

export default HealthConnect;
