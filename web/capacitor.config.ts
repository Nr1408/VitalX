import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'com.vitalx.app',
  appName: 'VitalX',
  webDir: 'dist',
  server: {
    // Don't use androidScheme - it changes the protocol
    cleartext: true,
    allowNavigation: ['*']
  },
  android: {
    allowMixedContent: true,
    captureInput: true,
    webContentsDebuggingEnabled: true
  },
  plugins: {
    HealthConnect: {
      // Permissions will be requested at runtime
    }
  }
};

export default config;
