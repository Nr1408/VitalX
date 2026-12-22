# 🎭 Vercel Deployment with Playwright Support

## What I Just Added

✅ **Playwright 1.48.0** to requirements.txt  
✅ **Updated build.sh** to match Playwright version  
✅ **Chromium bundled** during build (compressed to ~40MB)  

---

## 📋 Deployment Steps

### **Step 1: Push Updated Code to Vercel**

The files in `C:\VitalX\artifacts\vitalx-vercel\` now include Playwright support.

**Option A: Deploy via Git**
```powershell
cd C:\VitalX\artifacts\vitalx-vercel

# If not a git repo yet
git init
git add .
git commit -m "Add Playwright support for Hevy link scraping"

# Connect to Vercel (if not already)
# vercel link

# Deploy
vercel --prod
```

**Option B: Manual Upload**
1. Go to Vercel Dashboard
2. Your vitalx project → Deployments
3. Click "Redeploy" or upload the updated `vitalx-vercel` folder

---

### **Step 2: Add Environment Variable**

1. **Vercel Dashboard** → vitalx project
2. **Settings** → **Environment Variables**
3. **Add new variable:**
   ```
   Name: VITALX_BROWSER_ARCHIVE
   Value: .browser/chromium.tar.gz
   ```
4. Select all environments (Production, Preview, Development)
5. **Save**

This tells VitalX to use the bundled Chromium instead of trying to download it at runtime.

---

### **Step 3: Verify Build Includes Chromium**

After deployment:

1. Check Vercel build logs
2. Should see:
   ```
   Installing Playwright browsers...
   chromium_headless_shell downloaded
   Creating browser archive...
   ```

3. Build output should include:
   ```
   .browser/chromium.tar.gz (40-50MB)
   ```

---

### **Step 4: Test Hevy Link Import**

1. **On your phone**, do a Hevy workout
2. **Share it** to Health Connect
3. **In VitalX Mobile**, tap "Sync Health Connect Now"
4. **Check Vercel logs** for:
   ```
   hevy_link: Importing workout from https://hevy.com/workout/...
   ```
5. **Check mobile app** → Training tab
6. Workout should now show **actual sets, reps, and weights!**

---

## 🔍 Troubleshooting

### **Build fails with "Chromium download failed"**

**Cause:** Vercel build timeout or network issue

**Fix:** 
- Increase build timeout in vercel.json
- Or use pre-built Chromium archive

### **Runtime error: "Cannot find Chromium"**

**Cause:** `VITALX_BROWSER_ARCHIVE` not set or wrong path

**Fix:** Verify environment variable is set to `.browser/chromium.tar.gz`

### **"Memory limit exceeded" error**

**Cause:** Chromium is memory-hungry, Vercel free tier has limits

**Fix:** 
- Upgrade to Vercel Pro ($20/month) for more memory
- Or fall back to CSV imports

### **Hevy link imports time out**

**Cause:** Vercel serverless functions have 10s timeout on free tier

**Fix:**
- Upgrade to Pro for 60s timeout
- Or imports will retry on next sync

---

## 📊 Expected Resource Usage

| Resource | Usage | Vercel Limit (Free) | Status |
|----------|-------|---------------------|--------|
| **Build Size** | ~50MB with Chromium | 100MB | ✅ OK |
| **Memory** | ~200MB per import | 1GB | ✅ OK |
| **Execution Time** | 5-15s per workout | 10s | ⚠️ Tight |
| **Bandwidth** | ~2MB per page | 100GB/month | ✅ OK |

**Recommendation:** Should work on free tier for personal use (a few workouts per week).

---

## 🎯 Deployment Checklist

```
□ Updated vitalx-vercel/requirements.txt with Playwright
□ Updated vitalx-vercel/build.sh to match version
□ Deployed to Vercel (git push or manual upload)
□ Added VITALX_BROWSER_ARCHIVE environment variable
□ Verified build includes .browser/chromium.tar.gz
□ Tested Hevy link import from mobile sync
□ Checked workout details appear in Training tab
```

---

## 🔄 How It Works

1. **Build time:**
   - Vercel runs `build.sh`
   - Downloads Chromium headless shell (~150MB)
   - Removes unused locales
   - Compresses to tarball (~40MB)
   - Includes in deployment

2. **Runtime:**
   - Mobile syncs Hevy workout with link
   - API extracts link from Health Connect data
   - Loads Chromium from `.browser/chromium.tar.gz`
   - Scrapes shared Hevy page
   - Parses sets, reps, weights, RPE
   - Stores in database

3. **Result:**
   - Full workout details without CSV import!

---

## ⚠️ Limitations

**Will NOT work if:**
- Hevy changes their page structure (scraping breaks)
- Hevy blocks Vercel IPs (unlikely for public pages)
- Workout uses unsupported set formats (CSV fallback needed)
- Vercel times out (10s limit on free tier)

**Will work for:**
- Standard sets (weight x reps)
- Bodyweight exercises (reps only)
- RPE notation (@8 rpe, @9.5 rpe)
- Warmup, drop, failure sets

---

## 💰 Cost Consideration

**Free Tier:**
- ✅ Should work for personal use
- ⚠️ 10s timeout might cut off complex workouts
- ⚠️ 1GB memory might be tight

**Pro Tier ($20/month):**
- ✅ 60s timeout (plenty of time)
- ✅ 3GB memory (comfortable)
- ✅ Faster builds

**My recommendation:** Try free tier first. Only upgrade if you see timeout errors.

---

## 🚀 Alternative: Keep CSV Import

If Playwright on Vercel proves unreliable:

**Pros of CSV import:**
- ✅ 100% reliable
- ✅ No cloud memory/timeout issues  
- ✅ Works offline
- ✅ One-time bulk import of all history

**Cons:**
- ❌ Manual export from Hevy
- ❌ Need to repeat for new workouts

**Verdict:** Use both!
- Playwright for automatic ongoing imports
- CSV for bulk historical data or if Playwright fails

---

## 📝 Next Steps

1. Deploy the updated code to Vercel
2. Set the VITALX_BROWSER_ARCHIVE environment variable
3. Do a test workout in Hevy
4. Sync from mobile
5. Check if workout details appear

**I've prepared the code - now we need to deploy it to Vercel!**

Let me know if you want to:
- **A)** Push to Vercel via Git (I can guide you)
- **B)** Manually upload the vitalx-vercel folder
- **C)** Just use CSV import for now (simpler)

What do you prefer? 🎯
