# VitalX Mobile - Build & Deploy Guide

## 🎯 Your Mobile App Now Has Full Desktop UI Parity!

The app has been upgraded with:
- 6 full dashboard views (Overview, Training, Biometrics, Nutrition, AI Coach, Connections)
- Charts and data visualization
- Auto-refresh every 60 seconds
- Pull-to-refresh on all screens
- Health Connect integration

---

## Option 1: Build APK Locally (Requires Android SDK)

### Prerequisites
1. Install Android Studio from https://developer.android.com/studio
2. During installation, include Android SDK, Android SDK Platform, and Android Virtual Device
3. Set environment variable: `ANDROID_HOME` to your Android SDK path (usually `C:\Users\YourName\AppData\Local\Android\Sdk`)
4. Add to PATH: `%ANDROID_HOME%\platform-tools` and `%ANDROID_HOME%\tools`

### Build Steps
```powershell
cd C:\VitalX\apps\mobile

# Install dependencies (already done)
npm install

# Build release APK
npx expo run:android --variant release
```

The APK will be in: `android/app/build/outputs/apk/release/app-release.apk`

---

## Option 2: Use Expo Development Build (Easiest)

### Quick Start
```powershell
cd C:\VitalX\apps\mobile

# Start Expo dev server
npx expo start
```

Then on your phone:
1. Install **Expo Go** from Play Store
2. Scan the QR code from the terminal
3. App will load with all new features

**Note:** Expo Go has limitations with native modules. Health Connect may not work in Expo Go.

---

## Option 3: EAS Build (Cloud Build - Recommended)

### Prerequisites
```powershell
npm install -g eas-cli
eas login
```

### Build APK in Cloud
```powershell
cd C:\VitalX\apps\mobile

# Configure EAS (first time only)
eas build:configure

# Build APK
eas build --platform android --profile preview
```

This builds the APK on Expo's servers and gives you a download link.

---

## 📱 After Installing APK on Your Phone

### 1. Configure API Connection
- Open VitalX Mobile
- Go to **Settings** tab
- Enter:
  - **API URL**: `http://192.168.29.184:8000`
  - **Sync Token**: `vitalx-local-sync`
- Tap **Save & Test Connection**

### 2. Grant Health Connect Permissions
- Go to **Sync** tab
- Tap **Sync Health Connect Now**
- Grant ALL read permissions when prompted:
  - Sleep, Steps, Heart Rate, Resting HR, HRV
  - Weight, Body Fat, Nutrition
  - Exercise Sessions, Distance, Calories

### 3. Verify Sync
- After permissions granted, sync should complete
- Go to **Overview** tab - you should see:
  - Recovery score ring
  - AI brief with recommendations
  - 6 KPI cards with your metrics
  - Recent activity timeline

### 4. Explore All Views
- **Training**: See your Hevy workouts and cardio activities with charts
- **Biometrics**: Sleep, heart rate, and weight trends
- **Nutrition**: MyFitnessPal data with macro breakdowns
- **AI Coach**: Chat with AI about your training
- **Connections**: Manage sync and imports

---

## 🔧 Troubleshooting

### "API Connection Failed"
- Ensure your phone and PC are on the same WiFi network
- VitalX API must be running: `C:\VitalX\start-vitalx.ps1`
- Check firewall isn't blocking port 8000

### "Health Connect Unavailable"
- Health Connect requires native build (not Expo Go)
- Use Option 1 or Option 3 above

### "No Data Showing"
- Wait 60 seconds for auto-refresh
- Pull down on any screen to refresh manually
- Check that Health Connect apps (Gadgetbridge, MyFitnessPal, Hevy, OpenScale, and your cardio app) are writing data

### TypeScript Errors
```powershell
cd C:\VitalX\apps\mobile
npx tsc --noEmit
```

---

## 🚀 What's New in This Version

### New Screens
- **Overview**: Full dashboard with recovery metrics
- **Training**: Workout and cardio tracking with analytics
- **Biometrics**: Sleep, HR, HRV, weight trends
- **Nutrition**: Meal logging and macro tracking
- **AI Coach**: Conversational AI recommendations
- **Connections**: Sync management

### New Components
- `RecoveryRing.tsx`: Native SVG recovery score visualization
- `KPICard.tsx`: Reusable metric cards
- Multiple chart components using react-native-chart-kit

### New API Methods (9 endpoints)
- `getWorkouts()`, `getWorkoutSummary()`
- `getCardio()`, `getCardioSummary()`
- `getBiometrics()`, `getBodyMetrics()`
- `getNutrition()`, `getNutritionSummary()`
- `runAIAnalysis()`, `chatWithAI()`

### Features
- Auto-refresh every 60 seconds
- Pull-to-refresh on all screens
- Persistent data caching
- Smooth tab navigation
- Loading states and error handling

---

## 📊 Data You'll See

Once synced, your mobile app will show:
- **From Gadgetbridge**: Sleep stages, steps, heart rate, HRV
- **From MyFitnessPal**: Daily calories, protein, carbs, fat
- **From Hevy**: Strength workouts with sets, reps, weight, RPE
- **From Health Connect**: Cardio activities with distance, pace, and heart rate when available
- **From OpenScale**: Weight and body fat percentage

All data syncs automatically every minute while app is open, and every ~15 minutes in background.

---

## 💡 Tips

- **Keep API running**: Leave `start-vitalx.ps1` running on your PC
- **Same network**: Phone and PC must be on same WiFi
- **Background sync**: Enable battery optimization exceptions for VitalX Mobile
- **Desktop app**: Still works at http://localhost:5173 - both apps share same data

Enjoy your new full-featured VitalX Mobile experience! 🎉
