# 🐘 Neon PostgreSQL Connection String Guide

## Step-by-Step: Get & Convert Your Connection String

---

## Step 1: Access Neon Console

1. Go to: **https://console.neon.tech/**
2. **Log in** with your account
3. You should see your projects list

---

## Step 2: Select Your VitalX Database

1. **Find your VitalX project** in the projects list
   - If you haven't created one yet, click **"New Project"**
   - Name it: `VitalX`
   - Region: Choose closest to you (e.g., AWS US East, Singapore, etc.)

2. **Click on the project** to open it

---

## Step 3: Get Connection String

### Option A: From Dashboard (Recommended)

1. You should see the **Dashboard** immediately after clicking project
2. Look for **"Connection Details"** section
3. Click **"Show connection string"** or the copy icon
4. You'll see something like this:

```
postgresql://neondb_owner:AbCdEfGhIjKl1234567890@ep-cool-name-123456.us-east-2.aws.neon.tech/neondb?sslmode=require
```

### Option B: From Connection Details Tab

1. Click **"Connection Details"** in left sidebar
2. Under **"Connection string"**, select:
   - **Role**: `neondb_owner` (or your database user)
   - **Database**: `neondb` (or your database name)
   - **Pooled connection**: OFF (use direct connection for now)
3. Click **"Copy"** to copy the full connection string

---

## Step 4: Understand the Format

Your Neon connection string looks like this:

```
postgresql://[USERNAME]:[PASSWORD]@[HOST]/[DATABASE]?sslmode=require
```

**Example breakdown:**
```
postgresql://neondb_owner:AbCdEf123@ep-cool-name-123456.us-east-2.aws.neon.tech/neondb?sslmode=require
           │            │         │                                                    │
           │            │         │                                                    └─ Database name
           │            │         └─ Neon hostname
           │            └─ Your password (hidden in dashboard)
           └─ Database username
```

---

## Step 5: Convert to SQLAlchemy Format

VitalX uses **SQLAlchemy with psycopg** driver. You need to change the protocol.

### **Simple Rule:**

**Change**: `postgresql://`  
**To**: `postgresql+psycopg://`

### **Example Conversion:**

**❌ BEFORE (Neon format):**
```
postgresql://neondb_owner:AbCdEf123@ep-cool-name-123456.us-east-2.aws.neon.tech/neondb?sslmode=require
```

**✅ AFTER (SQLAlchemy format):**
```
postgresql+psycopg://neondb_owner:AbCdEf123@ep-cool-name-123456.us-east-2.aws.neon.tech/neondb?sslmode=require
```

**That's it!** Just add `+psycopg` after `postgresql`.

---

## Step 6: Test Your Connection String (Optional)

You can test locally before adding to Vercel:

### Method 1: Using Python

Create a file `test_neon.py`:

```python
from sqlalchemy import create_engine

# Replace with your converted connection string
DATABASE_URL = "postgresql+psycopg://your-string-here"

try:
    engine = create_engine(DATABASE_URL)
    with engine.connect() as conn:
        result = conn.execute("SELECT version();")
        print("✅ Connection successful!")
        print(f"PostgreSQL version: {result.fetchone()[0]}")
except Exception as e:
    print(f"❌ Connection failed: {e}")
```

Run it:
```powershell
cd C:\VitalX\apps\api
.\.venv\Scripts\python.exe test_neon.py
```

### Method 2: Using psql (if installed)

```bash
psql "postgresql://your-neon-string-here"
```

---

## Step 7: Add to Vercel

Now that you have your converted connection string:

1. Go to: **https://vercel.com/dashboard**
2. Click your **vitalx** project
3. Go to **Settings** → **Environment Variables**
4. Click **"Add New"**
5. Enter:
   - **Key**: `VITALX_DATABASE_URL`
   - **Value**: Your converted connection string (paste it)
   - **Environment**: Select all (Production, Preview, Development)
6. Click **"Save"**

---

## 🔒 Security Notes

### Your Password is Sensitive!

Your connection string contains:
- ✅ **Username** (usually `neondb_owner`)
- 🔐 **Password** (long random string)
- ✅ **Host** (Neon endpoint)
- ✅ **Database name** (usually `neondb`)

**Keep this private!** Don't commit it to Git or share it publicly.

### Neon Password Reset

If you forget your password or want to change it:

1. Go to Neon Console → Your Project
2. Click **"Settings"** → **"Reset Password"**
3. You'll get a new password
4. Update your connection string in Vercel

---

## 📊 Connection String Variants

Neon provides different connection types:

### 1. **Direct Connection** (Recommended for Vercel)
```
postgresql://user:pass@ep-xxx.aws.neon.tech/db?sslmode=require
```
- Best for serverless functions
- No connection pooling
- Used by Vercel

### 2. **Pooled Connection** (For long-running apps)
```
postgresql://user:pass@ep-xxx-pooler.aws.neon.tech/db?sslmode=require
```
- Includes `-pooler` in hostname
- For applications with many concurrent connections
- Not needed for Vercel serverless

**For VitalX on Vercel, use Direct Connection (Option 1).**

---

## 🧪 Example Real Connection Strings

Here are examples (fake credentials) showing the format:

### Example 1: US East
```
postgresql+psycopg://neondb_owner:kX9mP2nQ7wL4s@ep-autumn-cloud-123456.us-east-2.aws.neon.tech/neondb?sslmode=require
```

### Example 2: Singapore
```
postgresql+psycopg://myuser:R8tV3hJ6fG1dA@ep-spring-water-789012.ap-southeast-1.aws.neon.tech/vitalx_prod?sslmode=require
```

### Example 3: Custom Database Name
```
postgresql+psycopg://admin:Z0bY5cW2eU8vK@ep-winter-frost-345678.eu-central-1.aws.neon.tech/vitalx_db?sslmode=require
```

**Your format will be similar!**

---

## 🎯 Quick Reference Card

```
┌─────────────────────────────────────────────────────────────────┐
│ NEON CONNECTION STRING CONVERSION                               │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  1. Get from Neon: postgresql://user:pass@host/db               │
│                                                                 │
│  2. Add +psycopg:  postgresql+psycopg://user:pass@host/db       │
│                                                                 │
│  3. Keep the rest: ?sslmode=require                            │
│                                                                 │
│  4. Use in Vercel: VITALX_DATABASE_URL = [converted string]     │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## ❓ Troubleshooting

### "Cannot find connection string"

- Look in Neon Dashboard → Connection Details
- Make sure you've created a database project
- Click "Show connection string" or the eye icon

### "Password not visible"

- Neon hides passwords for security
- Click "Reset password" to get a new one
- Copy the full string immediately (password shown only once)

### "Connection failed" error

- ✅ Check you used `postgresql+psycopg://` (not just `postgresql://`)
- ✅ Verify password is correct (no spaces, copy/paste exactly)
- ✅ Ensure `?sslmode=require` is at the end
- ✅ Check Neon database is not suspended (free tier auto-suspends)

### "Driver not found" error

- Vercel should have `psycopg` in requirements.txt
- Check `C:\VitalX\artifacts\vitalx-vercel\requirements.txt` includes:
  ```
  psycopg[binary]>=3.1.0
  ```

---

## 📋 Summary Checklist

- [ ] Log into https://console.neon.tech/
- [ ] Find/create VitalX project
- [ ] Copy connection string from Dashboard
- [ ] Change `postgresql://` to `postgresql+psycopg://`
- [ ] Add to Vercel as `VITALX_DATABASE_URL`
- [ ] Save and redeploy
- [ ] Test by visiting: `https://your-vercel-url.vercel.app/api/health`

---

## 🎉 You're Ready!

Once you've added the connection string to Vercel:

1. ✅ Vercel will auto-redeploy
2. ✅ VitalX API will connect to Neon
3. ✅ Database tables will be created automatically
4. ✅ Mobile app can sync to cloud
5. ✅ Dashboard will show cloud data

**No local server needed anymore!** 🚀
