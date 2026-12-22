# VitalX Vercel + Neon Cloud Setup Guide

## 🎯 Goal
Configure your mobile app to use the cloud backend instead of local server.

---

## Current Status

✅ **Vercel Deployment**: `https://vitalx-oswt004w6-nr1408s-projects.vercel.app`  
⚠️ **Status**: Private (requires SSO)  
⚠️ **Database**: Needs Neon PostgreSQL connection  
❌ **Mobile Access**: Not configured yet

---

## Step 1: Configure Neon Database

### 1.1 Get Your Neon Connection String

1. Go to [Neon Console](https://console.neon.tech/)
2. Select your VitalX database project
3. Go to **Dashboard** → **Connection Details**
4. Copy the **Connection String** (it looks like this):
   ```
   postgresql://[user]:[password]@[host]/[database]?sslmode=require
   ```

### 1.2 Convert to SQLAlchemy Format

Your app uses `postgresql+psycopg://` driver. Convert the URL:

**Before** (Neon format):
```
postgresql://user:password@host/database?sslmode=require
```

**After** (SQLAlchemy format):
```
postgresql+psycopg://user:password@host/database?sslmode=require
```

Just change `postgresql://` to `postgresql+psycopg://`

---

## Step 2: Update Vercel Environment Variables

### 2.1 Go to Vercel Project Settings

1. Open [Vercel Dashboard](https://vercel.com/dashboard)
2. Select your **vitalx** project
3. Go to **Settings** → **Environment Variables**

### 2.2 Add Required Variables

Add these environment variables:

| Variable Name | Value | Notes |
|--------------|-------|-------|
| `VITALX_DATABASE_URL` | `postgresql+psycopg://user:password@host/database?sslmode=require` | Your Neon connection string (converted) |
| `VITALX_MOBILE_SYNC_TOKEN` | `vitalx-cloud-sync` | Custom token for mobile auth (change this!) |
| `VITALX_SERVERLESS` | `1` | Enables serverless mode |
| `VITALX_CORS_ORIGINS` | `*` | Allow all origins (or restrict to your domains) |
| `AI_PROVIDER` | `builtin` | Or `gemini`, `openai`, `anthropic` if you have API keys |

**Optional AI Provider Variables** (if not using builtin):
- `GEMINI_API_KEY` - If using Google Gemini
- `OPENAI_API_KEY` - If using OpenAI GPT
- `ANTHROPIC_API_KEY` - If using Claude

### 2.3 Save and Redeploy

After adding environment variables, Vercel will automatically redeploy your app.

---

## Step 3: Make Vercel Deployment Publicly Accessible

### Option A: Remove Vercel Password Protection

1. Go to Vercel Dashboard → Your Project
2. Go to **Settings** → **Deployment Protection**
3. **Disable** "Password Protection" or "Vercel Authentication"
4. Save changes

**Note**: Your API will be publicly accessible, but protected by the sync token.

### Option B: Keep Private and Use API Token

If you want to keep it private but allow mobile access:

1. Keep Vercel authentication enabled
2. Use a **Vercel API token** in your mobile app
3. Add `Authorization: Bearer <token>` header to all mobile requests

**For personal use, Option A is simpler.**

---

## Step 4: Initialize Database Schema

The first time you deploy, Vercel needs to create database tables.

### 4.1 Trigger Initial Deployment

After setting environment variables, the app will auto-deploy. The `lifespan` function in `main.py` will create tables automatically:

```python
Base.metadata.create_all(bind=engine)
```

### 4.2 Verify Database Connection

Visit your Vercel deployment:
```
https://vitalx-oswt004w6-nr1408s-projects.vercel.app/api/health
```

You should see:
```json
{"status":"ok","service":"vitalx-api"}
```

---

## Step 5: Configure Mobile App to Use Cloud Backend

### 5.1 Build Updated Mobile App

The mobile app already has the new UI from the workflow. Just build the APK:

```powershell
cd C:\VitalX\apps\mobile
npx expo run:android --variant release
```

Or use EAS Build:
```powershell
eas build --platform android --profile preview
```

### 5.2 Install APK and Configure

1. Install APK on your phone
2. Open VitalX Mobile
3. Go to **Connections** tab
4. Enter:
   - **API URL**: `https://vitalx-oswt004w6-nr1408s-projects.vercel.app`
   - **Sync Token**: `vitalx-cloud-sync` (or whatever you set in Vercel)
5. Tap **Save & Test Connection**

### 5.3 Sync Health Connect Data

1. Go to **Sync** tab (now part of Connections)
2. Tap **Sync Health Connect Now**
3. Grant all Health Connect permissions
4. Data will sync to your cloud database!

---

## Step 6: Access Desktop Dashboard from Cloud

### Option A: Keep Using Local (Easier)

Your local desktop app can still work, but pointing to cloud API:

1. Update `c:\VitalX\apps\web\src\api.ts`:
   ```typescript
   const API_BASE_URL = 'https://vitalx-oswt004w6-nr1408s-projects.vercel.app';
   ```

2. Rebuild web:
   ```powershell
   cd C:\VitalX\apps\web
   npm run build
   ```

3. Open desktop app - it will now use cloud data

### Option B: Use Vercel-Hosted Dashboard

Your Vercel deployment already includes the web dashboard! Just visit:
```
https://vitalx-oswt004w6-nr1408s-projects.vercel.app
```

The dashboard should load with your data.

---

## Step 7: Seed Demo Data (Optional)

If you want demo data in your cloud database for testing:

### 7.1 Add Seed Environment Variable

In Vercel:
- Add `VITALX_SEED_DEMO=1`
- Redeploy

This will create demo workouts, biometrics, and nutrition data on first run.

### 7.2 Or Sync Real Data from Mobile

Just sync from your phone with Health Connect - that's the whole point! 🎉

---

## 🔒 Security Considerations

### Sync Token Protection

Your `VITALX_MOBILE_SYNC_TOKEN` is the only authentication. Make it strong:

```bash
# Generate a secure token (run in PowerShell):
-join ((48..57) + (65..90) + (97..122) | Get-Random -Count 32 | ForEach-Object {[char]$_})
```

Example: `vitalx-xK9mP2nQ7wL4sR8tV3hJ6fG1dA5cZ0bY`

### CORS Configuration

For production, restrict CORS to your domains:

```
VITALX_CORS_ORIGINS=https://vitalx-oswt004w6-nr1408s-projects.vercel.app
```

### Database Backups

Neon provides automatic backups, but you can also:
1. Export data via API
2. Use `pg_dump` to backup PostgreSQL
3. Enable point-in-time recovery in Neon

---

## 🧪 Testing the Setup

### 1. Test API Health
```bash
curl https://vitalx-oswt004w6-nr1408s-projects.vercel.app/api/health
```

Should return: `{"status":"ok","service":"vitalx-api"}`

### 2. Test Mobile Sync Endpoint
```bash
curl https://vitalx-oswt004w6-nr1408s-projects.vercel.app/api/v1/sync/mobile/info
```

Should return API URL and sync token info.

### 3. Test Dashboard Data
Visit: `https://vitalx-oswt004w6-nr1408s-projects.vercel.app/api/v1/dashboard/overview`

Should return JSON with recovery snapshot.

### 4. Sync from Mobile
- Configure mobile app with Vercel URL
- Tap "Sync Health Connect Now"
- Check Vercel logs for incoming sync requests
- Verify data appears in dashboard

---

## 📊 Vercel Serverless Limitations

### What Works
✅ Mobile sync endpoint (triggers immediate processing)  
✅ Dashboard API (read-only queries)  
✅ Health Connect data ingestion  
✅ AI analysis (on-demand)  
✅ CSV imports  

### What's Limited
⚠️ **Scheduled sync jobs**: Not yet implemented in serverless mode  
⚠️ **Chromium/Playwright**: May not work on Vercel (Hevy link scraping)  
⚠️ **Background tasks**: Limited to request duration (~10s on free tier)

### Workarounds
- Mobile app triggers sync when it syncs Health Connect
- Hevy link imports run inline during mobile sync (serverless mode)
- AI analysis runs on-demand when you request it

---

## 🚀 Final Architecture

```
Your Phone (Android)
  ↓ Health Connect (Gadgetbridge, MyFitnessPal, Hevy, OpenScale, and cardio apps)
  ↓
VitalX Mobile App (new 6-tab UI)
  ↓ HTTPS
Vercel Serverless API (FastAPI)
  ↓
Neon PostgreSQL Database
  ↑ HTTPS
Desktop Dashboard (web browser or Windows app)
```

**Everything runs in the cloud!** No local server needed.

---

## 🐛 Troubleshooting

### "Connection failed" in mobile app
- Check Vercel deployment is active
- Verify environment variables are set
- Check Vercel logs for errors
- Ensure CORS allows your requests

### "Database connection error"
- Verify `VITALX_DATABASE_URL` is correct
- Check Neon database is running
- Ensure PostgreSQL format: `postgresql+psycopg://`
- Check if psycopg2 is installed (should be in requirements.txt)

### "Authentication required"
- Disable Vercel password protection in Settings
- Or implement proper API token authentication

### "No data showing"
- Sync from mobile first to populate database
- Check Vercel logs to see if sync requests are arriving
- Query Neon database directly to verify data is saved

### "Hevy links not importing"
- Chromium may not work on Vercel
- Fallback: Use CSV import for Hevy workouts
- Or keep Hevy link scraping on local server only

---

## 💡 Recommended Setup

**For Best Experience:**

1. ✅ Use **Vercel + Neon** for cloud backend (always on)
2. ✅ Configure **mobile app** to use Vercel URL
3. ✅ Access **dashboard** via Vercel URL in browser
4. ✅ Sync Health Connect data from phone automatically
5. ⚠️ Keep **local server** for Hevy link scraping (optional)

**Migration Path:**
- Start with cloud backend for mobile sync
- Use cloud dashboard for daily viewing
- Run local server occasionally for Hevy link imports
- Later: implement Vercel cron jobs for scheduled sync

---

## 📝 Next Steps

1. [ ] Set up Neon database connection
2. [ ] Add environment variables to Vercel
3. [ ] Make deployment publicly accessible
4. [ ] Test API health endpoint
5. [ ] Configure mobile app with Vercel URL
6. [ ] Sync Health Connect data
7. [ ] Verify data in cloud dashboard
8. [ ] (Optional) Update desktop app to use cloud API

🎉 Once complete, your entire VitalX system runs in the cloud!
