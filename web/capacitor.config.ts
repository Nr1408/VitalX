import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'com.vitalx.app',
  appName: 'VitalX',
  webDir: 'dist',
  server: {
    // For production, this will be ignored; for dev, you can use your Vercel URL
    androidScheme: 'https'
  },
  plugins: {
    HealthConnect: {
      // Permissions will be requested at runtime
    }
  }
};

export default config;
