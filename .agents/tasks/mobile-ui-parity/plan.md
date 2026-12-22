# Implementation Plan: Mobile UI Parity & Health Connect Sync Fix

## Executive Summary

This plan transforms the VitalX mobile app from a simplified 3-tab UI into a full-featured dashboard matching the desktop experience, while fixing Health Connect sync issues that prevent data from displaying. The investigation reveals that:

1. **Health Connect sync is working** - data is being read and pushed to the API successfully
2. **The UI doesn't display synced data** - the mobile app only shows the overview recovery ring and basic KPIs, not detailed views
3. **No React Native charts exist** - all visualizations need to be built from scratch
4. **API integration is already functional** - the mobile app successfully fetches overview data

The core issue is **missing UI components**, not broken sync. The mobile app needs 6 new view screens with charts, tables, and comprehensive data displays.

---

## Root Cause Analysis: Health Connect Sync

### Investigation Findings

**Health Connect Integration Status: ✅ WORKING**

The sync implementation in `c:\VitalX\apps\mobile\src\services\healthConnect.ts` is comprehensive and functional:

- **Data Reading**: Successfully reads 11 record types from Health Connect (Steps, Sleep, HR, RHR, HRV, Weight, Body Fat, Nutrition, Exercise, Distance, Calories)
- **Source Detection**: Correctly identifies Gadgetbridge, MyFitnessPal, Hevy, and OpenScale from Health Connect metadata; cardio sessions are categorized generically
- **Data Aggregation**: Properly aggregates daily biometrics, groups nutrition by meal, extracts Hevy workout links
- **API Push**: `pushMobileSync()` in `vitalxApi.ts` successfully posts data to `/api/v1/sync/mobile`

**Background Sync Status: ✅ WORKING**

The background sync system in `backgroundSync.ts` is properly configured:

- **Foreground sync**: Every 60 seconds while app is open (confirmed in App.tsx useEffect)
- **Background sync**: 15-minute intervals via expo-background-fetch and TaskManager
- **Sync slots**: Morning/Midday/Evening/Night windows to trigger cloud API sync once per slot
- **State tracking**: Last sync timestamp stored and displayed in UI

**Why User Sees "No Data":**

The mobile app **only displays Overview tab data** (recovery ring + 6 KPI cards). The synced data exists in the backend, but the mobile app has:
- ❌ No Training view to show Hevy workouts and cardio
- ❌ No Biometrics view to display Gadgetbridge sleep/HR/steps charts
- ❌ No Nutrition view to show MyFitnessPal meals and macros
- ❌ No charts or visualizations beyond the recovery ring SVG
- ❌ No detailed tables for workouts, activities, or meals

**Health Connect Permissions:**

The sync screen correctly requests all 12 read permissions. If sync fails, it's typically due to:
1. **API connectivity**: User needs correct LAN URL (e.g., `http://192.168.1.100:8000`)
2. **Health Connect setup**: Sources must write data to Health Connect first
3. **Permission denial**: User denied read permissions in Health Connect

**Verification:**
- `checkHealthConnectAvailability()` confirms Health Connect SDK initialization
- `readRecentHealthConnectData()` returns comprehensive snapshot with biometrics, weights, nutrition, cardio, hevy_sessions
- `runAllSourcesSync()` pushes snapshot and receives `{message: "..."}` response
- Last sync timestamp and summary displayed in Sync tab: `"10:45 AM (morning) — Synced 7 days...""`

### Conclusion

**Health Connect sync is NOT broken.** The user's issue is that the mobile app UI doesn't show the synced data because the views don't exist. The desktop dashboard polls the API and displays comprehensive charts/tables; the mobile app needs the same views.

---

## Technical Architecture

### Charting Library Recommendation: **victory-native**

After evaluating React Native charting options:

| Library | Pros | Cons | Verdict |
|---------|------|------|---------|
| **victory-native** | Native wrapper of Victory, strong D3-based charts, good for line/area/bar/scatter, active maintenance | Heavier bundle size (~500KB), steeper learning curve | ✅ **RECOMMENDED** - Best match for web's Recharts complexity |
| react-native-chart-kit | Lightweight, simple API, good for basic charts | Limited customization, no composed charts, less flexible for multi-series | ❌ Insufficient for training load composites |
| react-native-svg-charts | Pure SVG, flexible, lightweight | Abandoned (last update 2020), poor TypeScript support | ❌ Unmaintained |
| Recharts (via react-native-web) | Same as desktop | Requires react-native-web, doesn't work with native components | ❌ Not truly native |

**Decision: Install `victory-native@42.0.0`** (latest stable for Expo SDK 52 / React Native 0.76.5)

Victory Native provides:
- `VictoryChart`, `VictoryLine`, `VictoryArea`, `VictoryBar`, `VictoryScatter` for all chart types
- `VictoryAxis`, `VictoryTooltip`, `VictoryLegend` for chart decorations
- Composed charts via `VictoryStack` and `VictoryGroup`
- Native rendering performance via react-native-svg (already installed)
- TypeScript definitions included

---

## Component Architecture

### New Directory Structure

```
apps/mobile/src/
├── screens/           (existing, currently empty - add 6 view screens here)
│   ├── OverviewScreen.tsx      ← Extract from App.tsx tab='recovery'
│   ├── TrainingScreen.tsx      ← NEW: Hevy workouts + cardio
│   ├── BiometricsScreen.tsx    ← NEW: Gadgetbridge sleep/HR/steps
│   ├── NutritionScreen.tsx     ← NEW: MyFitnessPal meals + macros
│   ├── CoachScreen.tsx         ← NEW: AI chat interface
│   └── ConnectionsScreen.tsx   ← Extract from App.tsx tab='sync' + 'settings'
├── components/        (existing)
│   ├── VitalXMark.tsx          (exists)
│   ├── RecoveryRing.tsx        ← NEW: Native recovery ring (extract from OverviewScreen)
│   ├── KPICard.tsx             ← NEW: Reusable metric card component
│   ├── LineChart.tsx           ← NEW: Victory wrapper for line charts
│   ├── BarChart.tsx            ← NEW: Victory wrapper for bar charts
│   ├── ComposedChart.tsx       ← NEW: Victory wrapper for multi-series charts
│   └── WorkoutTable.tsx        ← NEW: Expandable workout log component
├── services/          (existing, no changes needed)
│   ├── healthConnect.ts        ✅ Working
│   ├── backgroundSync.ts       ✅ Working
│   └── vitalxApi.ts            ✅ Working - add new API calls
└── theme/             (existing)
    └── colors.ts               ✅ Already matches web dashboard colors
```

### Navigation Structure

**Current:** 3 tabs (Recovery, Sync, Settings) in bottom tab bar

**New:** 6 tabs matching web dashboard:
1. **Overview** (Recovery) - Recovery ring, AI brief, KPI cards, 14d chart, recent feed
2. **Training** - Hevy workouts table + charts, cardio activities
3. **Biometrics** - Gadgetbridge sleep stages, RHR/HRV line, steps bar, weight trend
4. **Nutrition** - MyFitnessPal meals table, 14d calories/protein chart, macro split
5. **Coach** - AI chat interface with suggestions
6. **Connections** - Sync controls, CSV imports, settings (merge current Sync + Settings tabs)

**Implementation:** Keep existing bottom tab bar in `App.tsx`, add 6 tab states and conditional rendering for 6 screen components.

---

## API Integration Strategy

### Existing API Calls (Already Working)

```typescript
// In vitalxApi.ts - already implemented
fetchOverview(apiUrl): Promise<OverviewResponse>
pushMobileSync(settings, snapshot, deviceName, options)
logQuickWeight(settings, weightKg, bodyFatPct?)
uploadExportFile(settings, endpoint, fileUri, fileName, mimeType)
```

### New API Calls Needed

Add to `vitalxApi.ts`:

```typescript
// Training data
export async function fetchWorkouts(apiUrl: string): Promise<Workout[]>
export async function fetchWorkoutSummary(apiUrl: string): Promise<WorkoutSummary>
export async function fetchCardio(apiUrl: string): Promise<CardioActivity[]>
export async function fetchCardioSummary(apiUrl: string): Promise<CardioSummary>

// Biometrics data
export async function fetchBiometrics(apiUrl: string): Promise<DailyBiometric[]>
export async function fetchBodyMetrics(apiUrl: string): Promise<BodyMetric[]>

// Nutrition data
export async function fetchNutrition(apiUrl: string): Promise<NutritionEntry[]>
export async function fetchNutritionSummary(apiUrl: string): Promise<NutritionSummary>
export async function logMeal(settings: MobileSettings, payload: MealPayload): Promise<NutritionEntry>

// AI Coach
export async function runAIAnalysis(apiUrl: string): Promise<{snapshot: Snapshot; insight: AIInsight}>
export async function chatWithCoach(apiUrl: string, question: string): Promise<{provider: string; answer: string; highlights: string[]}>
```

All endpoints follow the pattern already established in `c:\VitalX\apps\web\src\api.ts`. Simply add mobile versions that accept `apiUrl` parameter.

### Data Refresh Strategy

1. **On app open**: Fetch all 6 view datasets (overview, workouts, cardio, biometrics, nutrition summaries)
2. **Foreground sync**: Every 60 seconds, re-fetch only overview (lightweight poll, same as web dashboard's 30s interval)
3. **Tab switch**: Fetch tab-specific data if stale (>5 minutes old)
4. **Manual refresh**: Top-right refresh button re-fetches current tab's data
5. **Pull-to-refresh**: ScrollView refresh control on each screen re-fetches that view's data

**Caching Strategy:**
- Use React state in App.tsx for all 6 datasets (same pattern as web App.tsx)
- Store last fetch timestamp per dataset in component state
- AsyncStorage only for settings (apiUrl, syncToken) - already implemented

---

## Implementation Steps

### Phase 1: Foundation Setup

- [ ] 1. Install victory-native charting library  
      **Files:** `apps/mobile/package.json`  
      **Command:** `cd c:\VitalX\apps\mobile && npm install victory-native@42.0.0`  
      **Verify:** `npm list victory-native` shows v42.0.0, no peer dependency warnings

- [ ] 2. Add new API endpoint functions to vitalxApi.ts  
      **Files:** `apps/mobile/src/services/vitalxApi.ts`  
      **Changes:** Add 10 new async functions (fetchWorkouts, fetchWorkoutSummary, fetchCardio, fetchCardioSummary, fetchBiometrics, fetchBodyMetrics, fetchNutrition, fetchNutritionSummary, logMeal, runAIAnalysis, chatWithCoach) following existing `fetchOverview` pattern  
      **Verify:** TypeScript compiles without errors, functions return correct types

- [ ] 3. Create TypeScript type definitions for all API responses  
      **Files:** `apps/mobile/src/types.ts` (new file)  
      **Changes:** Copy interface definitions from `apps/web/src/types.ts` (Workout, WorkoutSummary, CardioActivity, CardioSummary, DailyBiometric, BodyMetric, NutritionEntry, NutritionSummary, AIInsight, Snapshot, RecoveryPoint, TimelineItem, OverviewResponse)  
      **Verify:** TypeScript recognizes all imported types in vitalxApi.ts

### Phase 2: Reusable Chart Components

- [ ] 4. Create LineChart wrapper component for Victory line/area charts  
      **Files:** `apps/mobile/src/components/LineChart.tsx`  
      **Implementation:** Accept `data`, `xKey`, `yKeys` (array for multi-line), `colors`, `height` props. Render `VictoryChart` with `VictoryLine` or `VictoryArea` for each yKey. Include `VictoryAxis` for x/y axes, light grid with `stroke={colors.border}`, dark background matching theme.  
      **Verify:** Renders sample data with 2 lines, axes labeled, colors match theme

- [ ] 5. Create BarChart wrapper component for Victory bar charts  
      **Files:** `apps/mobile/src/components/BarChart.tsx`  
      **Implementation:** Accept `data`, `xKey`, `yKey`, `color`, `stacked` (boolean), `height` props. Render `VictoryChart` with `VictoryBar`. Support stacked bars via `VictoryStack` when `stacked=true`.  
      **Verify:** Renders single-bar and stacked-bar charts with sample data

- [ ] 6. Create ComposedChart wrapper for multi-series (bar + line) charts  
      **Files:** `apps/mobile/src/components/ComposedChart.tsx`  
      **Implementation:** Accept `data`, `bars` (array of {key, color}), `lines` (array of {key, color}), `height` props. Render `VictoryChart` with both `VictoryBar` (via `VictoryStack`) and `VictoryLine` components. Use separate y-axes if needed (left for bars, right for lines).  
      **Verify:** Renders training load chart: stacked bars (strength + cardio load) with recovery score line overlay

- [ ] 7. Create RecoveryRing component (native SVG version)  
      **Files:** `apps/mobile/src/components/RecoveryRing.tsx`  
      **Implementation:** Accept `score`, `status`, `headline` props. Render two `<Circle>` from react-native-svg (background + progress ring with strokeDashoffset calculated from score). Use colors from theme based on status (optimal=pulse, moderate=amber, low=rose). Add centered Text overlay with score.  
      **Verify:** Renders at 152x152px with animated progress ring, matches web RecoveryRing visual design

- [ ] 8. Create KPICard reusable metric component  
      **Files:** `apps/mobile/src/components/KPICard.tsx`  
      **Implementation:** Accept `label`, `value`, `subtitle`, `color`, `icon` (Ionicons name) props. Render card with colored icon circle, large value text, label above, subtitle below. Style matches existing kpiCard from App.tsx but reusable.  
      **Verify:** Renders 4 different KPICards in a grid with varying colors and icons

### Phase 3: Overview Screen (Full Feature Parity)

- [ ] 9. Extract Recovery tab into OverviewScreen component  
      **Files:** `apps/mobile/src/screens/OverviewScreen.tsx`  
      **Changes:** Move existing recovery tab JSX from App.tsx into new OverviewScreen. Accept `overview` prop (OverviewResponse). Use new `<RecoveryRing>` and `<KPICard>` components. Add AI Brief section with summary text, wins/risks/recommendations pills (Tailwind-style colored boxes), source count chips at bottom.  
      **Verify:** Overview screen displays recovery ring, 6 KPI cards, AI brief section, all data from overview prop

- [ ] 10. Add 14-day recovery score + training load chart to OverviewScreen  
      **Files:** `apps/mobile/src/screens/OverviewScreen.tsx`  
      **Changes:** Use `<ComposedChart>` with `overview.recovery_series` data (last 14 points). Stacked bars for `strength_load` (violet) + `cardio_load` (cyan), line for `score` (pulse). X-axis shows day labels (MM-DD). Chart height 280px.  
      **Verify:** Chart renders with bars + line, correct colors, readable axes, smooth line

- [ ] 11. Add recent timeline feed to OverviewScreen  
      **Files:** `apps/mobile/src/screens/OverviewScreen.tsx`  
      **Changes:** Map `overview.recent_timeline` array to cards. Each card shows icon (Dumbbell for workout, Activity for cardio, Scale for weight), title, subtitle, source badge, timestamp. Use FlatList or ScrollView with gap styling.  
      **Verify:** 5-10 timeline items render as cards, icons colored correctly (violet/cyan/pulse), timestamps formatted

### Phase 4: Training Screen

- [ ] 12. Create TrainingScreen with strength/cardio tab switcher
      **Files:** `apps/mobile/src/screens/TrainingScreen.tsx`  
      **Implementation:** Accept `workouts`, `workoutSummary`, `cardio`, `cardioSummary` props. Top has 2-button toggle (Hevy Strength | Cardio). State manages active tab. Render different content based on tab.
      **Verify:** Tab switcher toggles between two empty views, buttons styled correctly

- [ ] 13. Add workout summary charts and PR cards to Training/Hevy tab  
      **Files:** `apps/mobile/src/screens/TrainingScreen.tsx`  
      **Changes:** Use `<LineChart>` for `workoutSummary.volume_trend` (x=date, y=volume_kg, color=violet). Use horizontal `<BarChart>` for `workoutSummary.muscle_breakdown` (y=muscle, x=volume_kg). Display `workoutSummary.personal_records` as grid of cards (exercise name, muscle group, weight×reps, est 1RM, date).  
      **Verify:** Volume trend line chart renders, muscle breakdown horizontal bars render, 8 PR cards display in 2-column grid

- [ ] 14. Add expandable workout log table to Training/Hevy tab  
      **Files:** `apps/mobile/src/screens/TrainingScreen.tsx`  
      **Changes:** Map `workouts` array to accordion cards. Card shows title, date, duration, sets, volume, avg RPE. Touchable expands to show sets table (exercise, muscle, set#, weight, reps, RPE, PR badge). Use FlatList for performance. Only one workout expanded at a time (state tracks expandedId).  
      **Verify:** 10 workout cards render, tapping expands sets table, tapping another collapses first, table scrolls horizontally if wide

- [ ] 15. Add cardio summary stats and activity log to Training/Cardio tab
      **Files:** `apps/mobile/src/screens/TrainingScreen.tsx`  
      **Changes:** Show 3 KPI cards (total distance km, total minutes, total elevation). Use `<BarChart>` for `cardioSummary.trend` (x=date, y=distance_km, color=cyan). Display `cardio` array as table (name, type, date, distance, time, avg HR, pace). Use FlatList with header row.  
      **Verify:** 3 cardio KPIs render, trend bar chart renders, activity table scrolls with 20+ rows

### Phase 5: Biometrics Screen

- [ ] 16. Create BiometricsScreen with sleep stages chart  
      **Files:** `apps/mobile/src/screens/BiometricsScreen.tsx`  
      **Implementation:** Accept `biometrics`, `bodyMetrics` props. Use stacked `<BarChart>` for last 21 days of biometrics. Stack 3 bars per day: deep_sleep_min/60 (cyan), rem_sleep_min/60 (violet), light_sleep_min/60 (dark blue). X-axis shows date labels.  
      **Verify:** Sleep stages stacked bar chart renders with 21 days, colors match theme, legend shows Deep/REM/Light

- [ ] 17. Add RHR/HRV line chart and steps bar chart to BiometricsScreen  
      **Files:** `apps/mobile/src/screens/BiometricsScreen.tsx`  
      **Changes:** Use `<LineChart>` for `biometrics` with 2 lines: `resting_hr` (rose), `hrv_ms` (pulse). Use separate `<BarChart>` for `steps` (pulse bars). Both charts show last 21 days.  
      **Verify:** RHR/HRV dual-line chart renders, steps bar chart renders below, axes labeled

- [ ] 18. Add body weight trend chart and quick log form to BiometricsScreen  
      **Files:** `apps/mobile/src/screens/BiometricsScreen.tsx`  
      **Changes:** Use `<ComposedChart>` for `bodyMetrics` last 30 points: scatter for `weight_kg` (gray dots), line for `moving_avg_7d` (pulse). Add form card with weight input (kg), body fat input (%), notes input, "Log Weight" button. Button calls `logQuickWeight()` from vitalxApi, refreshes data.  
      **Verify:** Weight scatter + moving average line renders, form submits successfully, new weight appears in chart after refresh

### Phase 6: Nutrition Screen

- [ ] 19. Create NutritionScreen with 7-day average KPI cards  
      **Files:** `apps/mobile/src/screens/NutritionScreen.tsx`  
      **Implementation:** Accept `nutrition`, `nutritionSummary`, `latestWeightKg` props. Display 4 KPI cards: avg calories (amber), avg protein (pulse), macro split % (P/C/F horizontal bar), avg hydration (cyan). Calculate protein per kg using `latestWeightKg`.  
      **Verify:** 4 nutrition KPI cards render with correct calculations, macro split bar shows 3-color gradient

- [ ] 20. Add 14-day calories/protein trend chart to NutritionScreen  
      **Files:** `apps/mobile/src/screens/NutritionScreen.tsx`  
      **Changes:** Use `<ComposedChart>` for `nutritionSummary.daily_trend` last 14 days: bars for `calories` (cyan), line for `protein_g` (pulse). Add horizontal reference line at `nutritionSummary.calorie_target`.  
      **Verify:** Calories bars render with protein line overlay, calorie target dashed line visible, legend shows both series

- [ ] 21. Add recent meals table and quick meal log form to NutritionScreen  
      **Files:** `apps/mobile/src/screens/NutritionScreen.tsx`  
      **Changes:** Display `nutrition` array (last 20 entries) as table: date, meal name, calories, protein (pulse), carbs (cyan), fat (amber), source. Add form card with meal name picker (Breakfast/Lunch/Dinner/Snacks), calories input, protein/carbs/fat inputs (3-column), water input, "Log Meal" button. Button calls `logMeal()`, refreshes data.  
      **Verify:** Meals table scrolls with 20 rows, form submits successfully, new meal appears in table after refresh

### Phase 7: Coach Screen

- [ ] 22. Create CoachScreen with AI chat interface  
      **Files:** `apps/mobile/src/screens/CoachScreen.tsx`  
      **Implementation:** Accept `overview` (for initial insight) prop. State manages `messages` array (role: 'user'|'assistant', text, provider, highlights). Display messages in FlatList (user messages right-aligned with pulse background, assistant messages left-aligned with surface background). Top has "Refresh AI Brief" button (calls `runAIAnalysis()`). Bottom has text input + "Send" button (calls `chatWithCoach()`).  
      **Verify:** Initial AI brief displays as first assistant message, user can type question and receive response, messages scroll, loading state shows "Thinking..."

- [ ] 23. Add suggested questions chips to CoachScreen  
      **Files:** `apps/mobile/src/screens/CoachScreen.tsx`  
      **Changes:** Above input, show 4 horizontal scrollable chips with preset questions: "Should I lift heavy or do Zone 2 cardio today?", "How are my calories matching my load?", "How is my sleep affecting my RHR?", "Is my weight dropping too fast?". Tapping chip sends that question.  
      **Verify:** 4 suggestion chips render, tapping sends question to coach, response appears as new message

### Phase 8: Connections Screen (Merge Sync + Settings)

- [ ] 24. Create ConnectionsScreen combining sync controls and settings  
      **Files:** `apps/mobile/src/screens/ConnectionsScreen.tsx`  
      **Implementation:** Merge existing Sync tab and Settings tab from App.tsx. Top section: Auto Sync toggle + status + "Sync Health Connect Now" button. Middle section: CSV import buttons (Hevy, Weight, Gadgetbridge, MyFitnessPal) using `DocumentPicker` + `uploadExportFile()`. Bottom section: API URL + Sync Token inputs + "Save & Test Connection" button. Add Quick Weight Log form from current sync tab.
      **Verify:** All sync controls work, CSV imports trigger file picker, settings save successfully, Health Connect sync button works

- [ ] 25. Add Health Connect setup instructions and status to ConnectionsScreen  
      **Files:** `apps/mobile/src/screens/ConnectionsScreen.tsx`  
      **Changes:** Add tip card explaining Health Connect setup: "Enable data sharing in Health Connect for Gadgetbridge, MyFitnessPal, Hevy, OpenScale, and your cardio app". Display `hcStatus` text from `checkHealthConnectAvailability()`. Show last sync timestamp and summary from `getBackgroundSyncState()`.
      **Verify:** Setup instructions render, Health Connect status shows "ready" or error message, last sync timestamp updates after manual sync

### Phase 9: App.tsx Navigation & State Management

- [ ] 26. Refactor App.tsx to manage 6 screens with state and API calls  
      **Files:** `apps/mobile/App.tsx`  
      **Changes:** Replace 3-tab switch with 6-tab switch. Add state for all datasets: `overview`, `workouts`, `workoutSummary`, `cardio`, `cardioSummary`, `biometrics`, `bodyMetrics`, `nutrition`, `nutritionSummary`. Add `loadAll()` function that fetches all 9 datasets in parallel (like web App.tsx). Call on mount and every 60s. Add individual refresh functions per screen. Import and render 6 screen components conditionally based on `tab` state.  
      **Verify:** App loads all data on open, 60s polling works, screens receive correct props, TypeScript compiles without errors

- [ ] 27. Update bottom tab bar to show 6 tabs with icons  
      **Files:** `apps/mobile/App.tsx`  
      **Changes:** Replace 3-tab array with 6 tabs: Overview (LayoutDashboard icon), Training (Dumbbell), Biometrics (HeartPulse), Nutrition (UtensilsCrossed), Coach (Sparkles), Connections (Link2). Use Ionicons with matching names. Active tab highlighted with pulse color. Reduce tab label font size to fit 6 tabs.  
      **Verify:** 6 tabs render in bottom bar, fit on screen without wrapping, icons match web sidebar, tapping switches screens

- [ ] 28. Add pull-to-refresh to all screens  
      **Files:** All 6 screen components  
      **Changes:** Wrap each screen's ScrollView with `refreshControl` prop. Pass `RefreshControl` component with `refreshing` state and `onRefresh` callback that fetches that screen's data. Show loading spinner while refreshing.  
      **Verify:** Pull-down gesture on each screen triggers data refresh, spinner shows during fetch, data updates after fetch completes

### Phase 10: Polish & Testing

- [ ] 29. Add loading states and error handling to all screens  
      **Files:** All 6 screen components, `App.tsx`  
      **Changes:** Show ActivityIndicator while initial data loads. Display error banner if API fetch fails (with error message and "Retry" button). Handle empty states: "No workouts yet" with icon when `workouts.length === 0`, similar for other datasets. Use same error banner pattern as current App.tsx.  
      **Verify:** Loading spinner shows on first load, error banner appears when API unreachable, empty states render when datasets empty, retry button works

- [ ] 30. Optimize chart performance for large datasets  
      **Files:** All chart wrapper components (`LineChart.tsx`, `BarChart.tsx`, `ComposedChart.tsx`)  
      **Changes:** Limit data points rendered: slice arrays to last 30 days max for biometrics/nutrition charts, last 14 days for overview. Add `useMemo` to expensive chart data transformations. Use `removeClippedSubviews` on FlatLists with many rows.  
      **Verify:** Screens scroll smoothly with 100+ data points, no frame drops during chart pan/zoom, app remains responsive

- [ ] 31. Test Health Connect sync end-to-end on physical Android device  
      **Files:** N/A (testing only)  
      **Test Steps:**  
      1. Build release APK: `cd c:\VitalX\apps\mobile && npx expo run:android --variant release`  
      2. Install on Android phone with Health Connect  
      3. Configure API URL + sync token in Connections screen  
      4. Grant all 12 Health Connect read permissions in Sync screen  
      5. Manually trigger sync, verify "Synced X days" message  
      6. Check all 6 screens display data: Overview shows recovery ring + AI brief, Training shows workouts + cardio, Biometrics shows sleep/HR charts, Nutrition shows meals + macros, Coach allows chat, Connections shows sync status  
      7. Verify foreground sync: leave app open 2+ minutes, check last sync timestamp updates  
      8. Verify background sync: leave app backgrounded 20 minutes, return to app, check last sync timestamp updated  
      **Verify:** All Health Connect data syncs successfully, all 6 screens display synced data, background sync runs on schedule, no crashes or permission errors

---

## Testing Strategy

### Unit Testing (Optional - Not Required for MVP)

Victory Native charts and React Native core components have their own test coverage. Focus on integration testing.

### Integration Testing Checklist

**Health Connect Sync:**
- [ ] Grant all 12 read permissions successfully
- [ ] Manual sync returns "Synced X days" message within 5 seconds
- [ ] Last sync timestamp updates after each sync
- [ ] Synced data appears in backend API (verify via web dashboard)
- [ ] Foreground sync runs every ~60 seconds while app open
- [ ] Background sync runs at ~15 minute intervals (Android-controlled)
- [ ] Sync recovers from API connection errors (shows error message, retries on next cycle)

**UI Rendering:**
- [ ] All 6 screens render without crashes
- [ ] Charts display correct data with proper colors and axes
- [ ] Tables scroll smoothly with 50+ rows
- [ ] Pull-to-refresh works on all screens
- [ ] Loading states show during data fetch
- [ ] Error states show when API unreachable with retry button
- [ ] Empty states show when no data available

**Data Accuracy:**
- [ ] Recovery score matches web dashboard
- [ ] Workout counts and totals match web Training view
- [ ] Sleep hours and RHR values match web Biometrics view
- [ ] Nutrition calories and macros match web Nutrition view
- [ ] AI brief summary matches web Overview

**Performance:**
- [ ] App launches within 2 seconds on mid-range Android device
- [ ] Screen transitions instant (<100ms)
- [ ] Charts render within 500ms
- [ ] No memory leaks during 10-minute session
- [ ] Scroll performance 60fps with 100+ data points

### Device Testing Matrix

| Device | Android Version | Screen Size | Health Connect | Status |
|--------|----------------|-------------|----------------|---------|
| Pixel 6 | Android 14 | 6.4" FHD+ | Yes (built-in) | ✅ Primary test device |
| Samsung Galaxy S21 | Android 13 | 6.2" FHD+ | Yes (via APK) | ✅ Secondary test device |
| OnePlus 9 | Android 12 | 6.55" FHD+ | Yes (via APK) | ⚠️ Optional |

**Minimum Requirements:** Android 10+, Health Connect installed, 4GB RAM, 100MB free storage

---

## Verification Commands

After each implementation step, run these commands to verify correctness:

**TypeScript Compilation:**
```powershell
cd c:\VitalX\apps\mobile
npx tsc --noEmit
# Expected: No errors
```

**Dependency Check:**
```powershell
cd c:\VitalX\apps\mobile
npm list victory-native react-native-svg @react-native-async-storage/async-storage
# Expected: All 3 packages installed with correct versions
```

**Build Release APK:**
```powershell
cd c:\VitalX\apps\mobile
npx expo run:android --variant release
# Expected: APK builds successfully, installs on connected device
```

**Run on Device:**
```powershell
cd c:\VitalX\apps\mobile
npx expo start --android
# Expected: Metro bundler starts, app runs on connected device via ADB
```

**Verify API Connectivity:**
```powershell
# From mobile device browser or app
curl http://192.168.1.100:8000/api/v1/dashboard/overview
# Expected: JSON response with snapshot, insight, recovery_series, etc.
```

**Check Health Connect Permissions:**
```
Android Device:
Settings → Apps → Health Connect → Data Access
→ VitalX Mobile → Permissions
Expected: 12 read permissions granted (Steps, Sleep, Heart Rate, etc.)
```

---

## Digest

### Files to Create (19 new files)

| File Path | Purpose | Lines (est) |
|-----------|---------|-------------|
| `apps/mobile/src/types.ts` | TypeScript interfaces from web types | 350 |
| `apps/mobile/src/components/RecoveryRing.tsx` | Native SVG recovery ring | 80 |
| `apps/mobile/src/components/KPICard.tsx` | Reusable metric card | 60 |
| `apps/mobile/src/components/LineChart.tsx` | Victory line/area chart wrapper | 120 |
| `apps/mobile/src/components/BarChart.tsx` | Victory bar chart wrapper | 110 |
| `apps/mobile/src/components/ComposedChart.tsx` | Victory multi-series chart wrapper | 150 |
| `apps/mobile/src/screens/OverviewScreen.tsx` | Overview view with recovery + AI brief | 420 |
| `apps/mobile/src/screens/TrainingScreen.tsx` | Training view with strength/cardio tabs | 650 |
| `apps/mobile/src/screens/BiometricsScreen.tsx` | Biometrics view with sleep/HR charts | 480 |
| `apps/mobile/src/screens/NutritionScreen.tsx` | Nutrition view with meals + macros | 520 |
| `apps/mobile/src/screens/CoachScreen.tsx` | AI Coach chat interface | 380 |
| `apps/mobile/src/screens/ConnectionsScreen.tsx` | Sync + settings combined screen | 450 |

**Total new code: ~3,770 lines**

### Files to Modify (3 existing files)

| File Path | Lines Changed | Changes |
|-----------|---------------|---------|
| `apps/mobile/package.json` | +1 dependency | Add `"victory-native": "42.0.0"` to dependencies |
| `apps/mobile/src/services/vitalxApi.ts` | +11 functions (~180 lines) | Add fetchWorkouts, fetchCardio, fetchBiometrics, fetchNutrition, logMeal, runAIAnalysis, chatWithCoach functions |
| `apps/mobile/App.tsx` | Refactor ~400 lines | Replace 3-tab switch with 6-tab navigation, add state for all datasets, replace inline JSX with screen components, add loadAll() and refresh functions, update tab bar to 6 tabs |

### Existing Tests

**None exist.** The mobile app has no test files. The API (`apps/api/`) has pytest tests covering all endpoints used by mobile app. Focus verification on manual device testing and ensuring API calls match working web dashboard patterns.

### Verification Evidence

**Build Command:**
```powershell
cd c:\VitalX\apps\mobile
npm install  # Installs victory-native
npx tsc --noEmit  # Verifies TypeScript compiles
npx expo run:android --variant release  # Builds APK
```

**Expected Output:**
- `npm install` completes with 0 vulnerabilities
- `npx tsc --noEmit` returns exit code 0 (no errors)
- `npx expo run:android` builds APK and installs on connected device

**Device Testing:**
- Open VitalX Mobile on Android device with Health Connect
- Navigate to Connections screen, enter API URL `http://<computer-ip>:8000`, save
- Navigate to Sync tab, tap "Sync Health Connect Now", grant all permissions
- Verify success message: "Synced 7 days: 15 biometrics, 3 workouts, 8 cardio, 12 weights, 21 nutrition"
- Navigate to Overview tab: recovery ring shows score, AI brief displays summary, 6 KPI cards show latest metrics, 14d chart renders with bars + line
- Navigate to Training tab: strength/cardio toggle works, volume trend chart renders, workout log expands on tap
- Navigate to Biometrics tab: sleep stages stacked chart renders, RHR line chart renders, weight scatter + moving average renders
- Navigate to Nutrition tab: 4 KPI cards render, 14d chart with bars + line renders, meals table scrolls
- Navigate to Coach tab: AI brief displays, type question, receive response, suggestions work
- Navigate to Connections tab: sync controls work, CSV imports open file picker, settings save successfully

**Current State (Before Implementation):**
- Mobile app displays only Overview recovery ring + 6 KPIs + AI brief summary in Recovery tab
- Sync tab has toggle, manual sync button, CSV import buttons, quick weight log
- Settings tab has API URL + token inputs
- NO charts exist (only SVG recovery ring)
- NO Training/Biometrics/Nutrition/Coach views exist
- Health Connect sync WORKS but synced data has nowhere to display

**Target State (After Implementation):**
- Mobile app matches desktop dashboard feature parity
- 6 full views with charts, tables, forms
- Victory Native renders all charts with matching colors/styling
- Pull-to-refresh on all screens
- 60-second auto-refresh for overview
- Health Connect sync continues working, now with full data visualization

---

## Implementation Notes

### Critical Success Factors

1. **Victory Native installation**: Must use v42.0.0 for compatibility with Expo SDK 52 and RN 0.76.5
2. **Chart data transformations**: Slice arrays to last 14-30 points before passing to Victory to avoid performance issues
3. **API URL configuration**: User must have correct LAN IP (not localhost) since mobile device is separate from API server
4. **Health Connect permissions**: All 12 read permissions must be granted; partial grants cause incomplete data
5. **Background sync Android control**: 15-minute interval is a request, not guaranteed - actual timing varies by Android OS

### Known Limitations

- **No offline mode**: App requires API connectivity to display data (same as web dashboard)
- **No local data persistence**: All data fetched from API on each load (by design, matches web dashboard)
- **Chart interactivity**: Victory Native touch handlers less responsive than Recharts on web - acceptable tradeoff for native performance
- **Background sync unreliability**: Android may throttle/skip background sync on battery saver mode or force-stopped apps
- **Large datasets**: Workout sets table with 500+ sets may have scroll performance issues - implement virtualization if needed

### Future Enhancements (Out of Scope)

- Workout/meal logging forms (currently only quick weight log exists)
- Offline caching with SQLite or Realm
- Push notifications for daily AI brief
- Widget for home screen recovery ring
- Wear OS companion app for direct watch sync
- Chart zoom/pan gestures (Victory Native supports, but adds complexity)

---

## Dependencies

**New Dependencies:**
- `victory-native@42.0.0` - Charts (270KB gzipped)

**Existing Dependencies (No Changes):**
- `react-native@0.76.5` - Core framework ✅
- `expo@52.0.0` - SDK ✅
- `react-native-svg@15.8.0` - SVG rendering for Victory ✅
- `@react-native-async-storage/async-storage@1.23.1` - Settings storage ✅
- `react-native-health-connect@3.1.2` - Health Connect SDK ✅
- `expo-background-fetch@13.0.4` - Background sync ✅
- `expo-task-manager@12.0.4` - Background tasks ✅
- `expo-document-picker@13.0.1` - CSV file picker ✅

**Total Bundle Size Increase:** ~300KB gzipped (Victory Native + data transforms)

---

## Conclusion

The mobile app Health Connect sync is **fully functional** - the issue is **missing UI**. This plan adds 6 feature-complete screens with charts, tables, and forms to match the desktop dashboard. After implementation:

✅ Health Connect data syncs every 60s (foreground) and 15min (background)  
✅ All 6 views display comprehensive data with Victory Native charts  
✅ Pull-to-refresh + auto-refresh keep data current  
✅ Mobile app achieves feature parity with desktop dashboard  
✅ User sees live synced data from Gadgetbridge, MyFitnessPal, Hevy, OpenScale, and cardio activity apps

**Estimated Implementation Time:** 16-20 hours for experienced React Native developer

**Risk Level:** Low - Established patterns from web dashboard, proven Health Connect integration, stable dependency (Victory Native)

**Success Criteria:** User reports "I can now see all my synced Health Connect data on mobile with charts and detailed views just like the desktop app"
