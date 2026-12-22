# VitalX

VitalX combines training, nutrition, weight and wearable data in a dashboard and recovery coach.

## Data flow

| Source | Health Connect data used |
| --- | --- |
| Hevy | Workout sessions and the shared workout link when present |
| Cardio | Exercise sessions and associated distance, heart rate and calories written to Health Connect |
| Gadgetbridge | Sleep, steps, heart rate, resting heart rate, HRV and activity data when written |
| MyFitnessPal | Calories and macros from nutrition records |
| OpenScale | Weight and body fat records |

VitalX Mobile reads Health Connect on Android and sends data to the VitalX API. The web dashboard checks the API every 30 seconds while visible. The phone checks every minute while VitalX Mobile is open. Background checks request a 15-minute interval, with actual timing controlled by Android. Background reading requires the corresponding Health Connect permission and a reachable API. Force-stopping the app can prevent background work. The phone can only read data that each source has already written.

The recovery snapshot updates from the stored data. The AI brief refreshes on the server's schedule or when you run analysis in the dashboard.

## Windows app

Open `apps/desktop/dist/VitalX.exe` for the desktop window. On first launch, enter the dashboard address. The app remembers it for subsequent launches. Use the VitalX menu to change the address. The Windows WebView2 runtime is required.

The desktop app connects to a running dashboard. It does not start a backend.

To rebuild it, run `apps/desktop/build.ps1` from PowerShell.

## Local development

From PowerShell, run `C:\VitalX\start-vitalx.ps1`, then open [the dashboard](http://localhost:5173).

## Cloud hosting

The root `Dockerfile` packages the API and dashboard together. It starts with an empty database and excludes local health records and environment files from the build context. For a persistent SQLite deployment, mount durable storage at `/data`. The container uses that directory by default.

A data-free Hugging Face Space source package is in `artifacts/vitalx-hf-space`. Its Dockerfile requires a persistent PostgreSQL database via `VITALX_DATABASE_URL`, using the `postgresql+psycopg://` SQLAlchemy driver. The package does not contain an existing database or environment file.

Hugging Face private Spaces restrict app visibility to owners and collaborators. Free hardware can sleep and default Space storage is temporary. Continuous operation and durable storage must be accounted for separately. See the [Spaces overview](https://huggingface.co/docs/hub/spaces-overview) and [storage documentation](https://huggingface.co/docs/hub/spaces-storage).

The private Space has not been deployed. Access from VitalX Mobile and the Windows window to a private Space has not been validated. Keep personal health data local until private access and persistence have been confirmed.

### Vercel prototype

`artifacts/vitalx-vercel` contains a data-free Vercel source package. It uses
PostgreSQL in serverless mode and builds the dashboard and Chromium during
the hosting build. The local server continues to use its existing SQLite setup.

The [Vercel preview](https://vitalx-oswt004w6-nr1408s-projects.vercel.app)
has been deployed. The previous preview's backend health endpoint was confirmed
working in the browser. Chromium runtime compatibility, independent scheduled cloud jobs,
and private access from both apps still need verification or implementation.
Mobile sync can trigger cloud sync when Android runs it. Do not upload health
records to the prototype yet.

## Install the Android companion

The companion is built with Expo and React Native. A standalone release APK includes the app and can run without Expo Go or a Metro server. Android SDK and a connected Android device are needed for the local build.

```powershell
Set-Location C:\VitalX\apps\mobile
npm install
npx expo run:android --variant release
```

1. In Android Health Connect, confirm that each source can write the desired records.
2. In VitalX web **Connections**, find the mobile API URL and sync token.
3. In VitalX Mobile **Settings**, enter those values and save. The phone must be able to reach the API.
4. In **Sync**, tap **Sync Health Connect Now** and grant the requested read permissions. Grant background access if Android offers it.
5. Leave Auto Sync on. Check the dashboard's phone sync timestamp to see when the last upload arrived.

## Hevy set details

Health Connect sessions may contain a Hevy workout link. VitalX retains it and can read the visible sets, weights, reps and RPE from the public shared page. It reuses a matching existing Hevy workout where possible. Existing CSV imports remain available as a fallback.

The optional importer uses Playwright and Chromium on the API computer. Install it once to enable automatic link imports:

```powershell
Set-Location C:\VitalX\apps\api
.\.venv\Scripts\python.exe -m pip install -r requirements-hevy-links.txt
.\.venv\Scripts\python.exe -m playwright install chromium --only-shell
```

The shared page must be accessible to a visitor. Its layout can change, and some set formats are unsupported. Failed imports retain the link and are retried on later syncs. See the Connections sync log for errors. If a page is unavailable, use a Hevy CSV export.

## Project layout

- `apps/api` contains FastAPI, SQLite, importers and the recovery coach.
- `apps/web` contains the React dashboard.
- `apps/mobile` contains the Android companion and Health Connect reader.
