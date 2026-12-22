# ⚡ Quick Cloud Setup - VitalX on Vercel + Neon

## 🎯 Goal
Get your mobile app working with cloud backend in 15 minutes.

---

## ✅ Step-by-Step Checklist

### 1️⃣ **Neon Database Setup** (5 min)

- [ ] Go to https://console.neon.tech/
- [ ] Find your VitalX project
- [ ] Copy connection string from Dashboard
- [ ] Convert format:
  - **From**: `postgresql://user:pass@host/db`
  - **To**: `postgresql+psycopg://user:pass@host/db`

---

### 2️⃣ **Vercel Configuration** (5 min)

- [ ] Go to https://vercel.com/dashboard
- [ ] Open your **vitalx** project
- [ ] Go to **Settings** → **Environment Variables**
- [ ] Add these variables:

```
VITALX_DATABASE_URL = postgresql+psycopg://[your-neon-connection-string]
VITALX_MOBILE_SYNC_TOKEN = vitalx-cloud-sync
VITALX_SERVERLESS = 1
VITALX_CORS_ORIGINS = *
AI_PROVIDER = builtin
```

- [ ] **Save** (Vercel will auto-redeploy)

---

### 3️⃣ **Make Deployment Public** (2 min)

- [ ] Still in Vercel project settings
- [ ] Go to **Settings** → **Deployment Protection**
- [ ] **Disable** password protection
- [ ] Save changes

---

### 4️⃣ **Test API** (1 min)

- [ ] Open browser and visit:
  ```
  https://vitalx-oswt004w6-nr1408s-projects.vercel.app/api/health
  ```
- [ ] Should see: `{"status":"ok","service":"vitalx-api"}`

---

### 5️⃣ **Build Mobile App** (Choose One)

#### **Option A: EAS Cloud Build** (Recommended - Easier)
```powershell
npm install -g eas-cli
eas login
cd C:\VitalX\apps\mobile
eas build:configure
eas build --platform android --profile preview
```
- [ ] Wait for build (10-15 min)
- [ ] Download APK from link

#### **Option B: Local Build** (If you have Android Studio)
```powershell
cd C:\VitalX\apps\mobile
npx expo run:android --variant release
```
- [ ] Find APK in `android/app/build/outputs/apk/release/`

---

### 6️⃣ **Install & Configure Mobile App** (3 min)

- [ ] Transfer APK to phone and install
- [ ] Open VitalX Mobile
- [ ] Go to **Connections** tab
- [ ] Enter:
  - **API URL**: `https://vitalx-oswt004w6-nr1408s-projects.vercel.app`
  - **Sync Token**: `vitalx-cloud-sync`
- [ ] Tap **Save & Test Connection**
- [ ] Should see "Settings saved. Refreshing..."

---

### 7️⃣ **Sync Health Connect** (2 min)

- [ ] Still in **Connections** tab
- [ ] Tap **Sync Health Connect Now** (green button)
- [ ] Android will prompt for permissions
- [ ] Grant **ALL** read permissions:
  - ✅ Sleep Sessions
  - ✅ Steps
  - ✅ Heart Rate
  - ✅ Resting Heart Rate
  - ✅ Heart Rate Variability
  - ✅ Weight
  - ✅ Body Fat
  - ✅ Nutrition
  - ✅ Exercise Sessions
  - ✅ Distance
  - ✅ Active Calories Burned
  - ✅ Total Calories Burned
- [ ] Sync should complete with success message

---

### 8️⃣ **Verify Data** (2 min)

- [ ] Go to **Overview** tab in mobile app
- [ ] Should see:
  - Recovery score ring (not "—")
  - AI brief with recommendations
  - Your actual data in KPI cards
  - Recent activity timeline

- [ ] Check other tabs:
  - **Training**: Your workouts
  - **Biometrics**: Sleep, HR, steps
  - **Nutrition**: Meal data
  - **Coach**: AI recommendations

---

### 9️⃣ **Access Cloud Dashboard** (1 min)

- [ ] On your computer, open browser:
  ```
  https://vitalx-oswt004w6-nr1408s-projects.vercel.app
  ```
- [ ] Should see full VitalX dashboard with your synced data
- [ ] Desktop app can also point to this URL (edit `api.ts`)

---

## ✅ You're Done!

Your entire VitalX system is now running in the cloud:
- ✅ Mobile app with full 6-tab UI
- ✅ Cloud API on Vercel (serverless)
- ✅ Cloud database on Neon (PostgreSQL)
- ✅ Cloud dashboard (web)
- ✅ Auto-sync from Health Connect

**No local server needed!**

---

## 🐛 Quick Troubleshooting

| Problem | Solution |
|---------|----------|
| "Connection failed" | Check Vercel deployment is live, verify URL is correct |
| "Database error" in Vercel logs | Check `VITALX_DATABASE_URL` format: `postgresql+psycopg://` |
| "SSO required" when accessing API | Disable Vercel password protection in Settings |
| Mobile app shows "—" for all data | Sync Health Connect first, grant all permissions |
| Dashboard empty | Sync from mobile first to populate database |

---

## 📱 What You Get

### Mobile App (Android)
- 6 full dashboard screens
- Auto-refresh every 60s
- Pull-to-refresh
- Charts and visualizations
- Health Connect integration
- Background sync

### Web Dashboard
- Same UI as desktop
- Real-time data from cloud
- AI recovery coach
- Workout/cardio/nutrition tracking
- Accessible from any browser

### Cloud Infrastructure
- Vercel: Serverless API (always on)
- Neon: PostgreSQL database (auto-scaling)
- No maintenance required
- Free tier available

---

## 💡 Tips

1. **Keep Auto Sync on** in mobile app for automatic updates
2. **Disable battery optimization** for VitalX Mobile on Android
3. **Check Vercel logs** if something isn't working (Vercel dashboard → your project → Logs)
4. **Use cloud dashboard** for detailed analysis on computer
5. **Local server not needed** unless you want Hevy link scraping

---

## 🎉 Enjoy Your Cloud-Powered Fitness Tracking!

Questions? Check `VERCEL_SETUP_GUIDE.md` for detailed explanations.
