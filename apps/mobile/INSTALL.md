# VitalX Mobile - Installation & Troubleshooting

## 📥 Download Latest APK

**Updated Build with UI Fix and Crash Prevention:**
```
https://expo.dev/artifacts/eas/lNcy5JsBp8j3KW2S-E0Tqv3rRCz9C5GjY94ad4Aw5OA.apk
```

**Build Date:** January 2025  
**Version:** Latest (with comprehensive error handling)

---

## ✨ What's Fixed in This Build

### 1. UI Update
- ✅ Header shows **"VitalX"** with **"Recovery, refined"** tagline
- ✅ Matches web UI at https://vital-x-xi.vercel.app
- ✅ No more "Make today count" or "VitalX Mobile" old branding

### 2. Health Connect Crash Prevention
- ✅ **Comprehensive error handling** - catches all initialization errors
- ✅ **Platform checks** - only runs on Android with Health Connect
- ✅ **Availability validation** - checks if Health Connect app is installed
- ✅ **Permission safety** - handles permission errors gracefully
- ✅ **Detailed error messages** - tells you exactly what went wrong and how to fix it
- ✅ **Never crashes** - all errors are caught and displayed as messages

---

## 📱 Installation Steps

### 1. Download & Install
1. Click the download link above on your Android device
2. Tap the downloaded APK file
3. If prompted, enable **"Install from Unknown Sources"** for your browser
4. Tap **Install**
5. Once installed, tap **Open**

### 2. First Launch
1. App will load with **"VitalX"** header and **"Recovery, refined"** tagline
2. Navigate through tabs: Overview, Training, Biometrics, Nutrition, Coach, Connections
3. All screens should load without crashes

### 3. Configure Backend (Optional)
1. Go to **Connections** tab
2. Update **API URL** if needed:
   - Vercel (live): `https://vital-x-xi.vercel.app`
   - Local: `http://YOUR_LOCAL_IP:8000`
3. Tap **Save Settings**

---

## 🏥 Health Connect Setup

### Before Syncing
1. **Install Health Connect** from Google Play Store (should be pre-installed on Android 14+)
2. **Connect your fitness apps** to Health Connect:
   - Sleep: Sleep as Android, Gadgetbridge, etc.
   - Activity: Strava, Google Fit, etc.
   - Nutrition: MyFitnessPal, etc.
   - Strength: Hevy, Strong, etc.
   - Weight: OpenScale, Withings, etc.

### Grant Permissions
1. In VitalX Mobile, go to **Connections** tab
2. Tap **"Sync Health Connect"**
3. When permission screen appears, **enable ALL data types**:
   - ✅ Sleep sessions
   - ✅ Steps
   - ✅ Heart rate
   - ✅ Resting heart rate
   - ✅ Heart rate variability
   - ✅ Weight
   - ✅ Body fat
   - ✅ Nutrition
   - ✅ Exercise sessions
   - ✅ Distance
   - ✅ Active calories burned
   - ✅ Total calories burned
4. Tap **Allow**

### Manual Permission Grant (If Sync Button Doesn't Work)
1. Open **Health Connect** app
2. Tap **App permissions**
3. Find and tap **VitalX Mobile**
4. Enable **all data types** listed above
5. Return to VitalX Mobile
6. Tap **"Sync Health Connect"** again

---

## 🔧 Troubleshooting

### "Health Connect unavailable"
**Cause:** Health Connect app not installed or not supported on your device

**Fix:**
1. Check Android version (requires Android 14+ for native integration, or install from Play Store)
2. Install **Health Connect** from Google Play Store
3. Restart VitalX Mobile

### "Health Connect library not available"
**Cause:** You're using Expo Go instead of the standalone APK

**Fix:**
1. Exit Expo Go completely
2. Install the APK from the download link above
3. Launch the installed VitalX Mobile app (not Expo Go)

### "No Health Connect permissions granted"
**Cause:** Permissions not granted or were revoked

**Fix - Option 1 (In VitalX):**
1. Connections tab → Tap "Sync Health Connect"
2. Enable all data types when prompted

**Fix - Option 2 (Manually):**
1. Open Health Connect app
2. App permissions → VitalX Mobile
3. Enable all data types
4. Return to VitalX and try sync again

### "Permission request failed"
**Cause:** Health Connect API error or system issue

**Fix:**
1. Force stop Health Connect app (Settings → Apps → Health Connect → Force stop)
2. Force stop VitalX Mobile
3. Restart both apps
4. Try permission grant again manually in Health Connect app

### App crashes immediately on "Sync Health Connect"
**Cause:** Old APK without crash prevention, or corrupted Health Connect data

**Fix:**
1. **Uninstall old VitalX Mobile** completely
2. **Install new APK** from the latest download link above
3. Clear Health Connect cache: Settings → Apps → Health Connect → Storage → Clear cache
4. Try sync again - **should now show error message instead of crash**

### Sync shows error message but doesn't crash
**This is correct behavior!** The new error handling works. Read the error message:
- If it mentions permissions → grant permissions manually
- If it mentions "unavailable" → install Health Connect app
- If it mentions "native build" → make sure you're not using Expo Go

### UI still shows "Make today count"
**Cause:** Old APK still installed

**Fix:**
1. **Uninstall old VitalX Mobile completely**
2. **Download and install new APK** from link above
3. Launch app - should show "Recovery, refined"

---

## ✅ Verification Checklist

After installing the new APK:

- [ ] App launches without crashing
- [ ] Header shows "VitalX" (not "VitalX Mobile")
- [ ] Tagline shows "Recovery, refined" (not "Make today count")
- [ ] All 6 tabs work: Overview, Training, Biometrics, Nutrition, Coach, Connections
- [ ] Connections tab opens without crashing
- [ ] Tapping "Sync Health Connect" shows error message if no permissions (doesn't crash)
- [ ] After granting permissions, sync completes with success message
- [ ] Data appears in Overview/Biometrics tabs after successful sync

---

## 📊 Expected Behavior

### First Sync (No Permissions)
```
Checking Health Connect availability...
↓
No Health Connect permissions granted. 0 permissions found.

Please grant permissions:
1. Open Health Connect app
2. Go to "App permissions"
3. Find "VitalX Mobile"
4. Enable all data types (Sleep, Steps, Heart Rate, Weight, etc.)
```

### After Granting Permissions
```
Checking Health Connect availability...
↓
Requesting Health Connect permissions...
↓
HH:MM (manual) — Synced: X biometrics, Y weights, Z nutrition entries, A cardio sessions
```

### On Devices Without Health Connect
```
Checking Health Connect availability...
↓
Health Connect unavailable: Health Connect requires a native Android build.

Make sure:
• Health Connect app is installed
• You're using a native build (not Expo Go)
• Your Android version supports Health Connect
```

---

## 🆘 Still Having Issues?

### Check Logs
1. Enable Developer Options on Android
2. Connect to computer via USB
3. Run: `adb logcat | grep -i "health\|vitalx"`
4. Try sync and look for error messages

### Common Log Patterns
- `Health Connect check failed` → Availability check error
- `Permission request failed` → Permission API error
- `Sync failed` → Data read error
- `Initialize failed` → Health Connect init error

### Report Issues
If problems persist, check:
1. Android version
2. Health Connect app version
3. Exact error message shown in app
4. Whether using APK or Expo Go

---

## 📦 Build Info

**APK URL:** https://expo.dev/artifacts/eas/lNcy5JsBp8j3KW2S-E0Tqv3rRCz9C5GjY94ad4Aw5OA.apk

**Build Method:** EAS Build (Expo Application Services)

**Changes in this build:**
- UI update: "Recovery, refined" tagline
- Health Connect comprehensive error handling
- Better permission request flow
- Detailed error messages for all failure modes
- No more crashes on Health Connect sync

**Previous APK (DO NOT USE):**
- https://expo.dev/artifacts/eas/E0X_X2IYdrZrlJEoUlZ00s1aCrlbviLSSRAogYw_bJ0.apk (had crashes)

---

**Last updated:** January 2025
