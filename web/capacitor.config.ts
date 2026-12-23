import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'com.vitalx.app',
  appName: 'VitalX',
  webDir: 'dist',
  server: {
    androidScheme: 'https',
    cleartext: true,
    // Disable caching to ensure fresh assets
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
