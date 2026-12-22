import React, { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  AppState,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { StatusBar } from 'expo-status-bar';
import * as DocumentPicker from 'expo-document-picker';
import { Ionicons } from '@expo/vector-icons';
import Svg, { Circle } from 'react-native-svg';
import { colors } from './src/theme/colors';
import { VitalXMark } from './src/components/VitalXMark';
import { checkHealthConnectAvailability } from './src/services/healthConnect';
import {
  getBackgroundSyncState,
  registerPeriodicSync,
  runAllSourcesSync,
  unregisterDailySync,
} from './src/services/backgroundSync';
import {
  fetchOverview,
  getMobileSettings,
  logQuickWeight,
  saveMobileSettings,
  uploadExportFile,
} from './src/services/vitalxApi';

type Tab = 'recovery' | 'sync' | 'settings';

export default function App() {
  const [tab, setTab] = useState<Tab>('recovery');
  const [apiUrl, setApiUrl] = useState('http://192.168.1.100:8000');
  const [syncToken, setSyncToken] = useState('vitalx-local-sync');
  const [overview, setOverview] = useState<any>(null);
  const [hcStatus, setHcStatus] = useState('Checking Health Connect...');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [weightInput, setWeightInput] = useState('');
  const [fatInput, setFatInput] = useState('');
  const [autoSyncEnabled, setAutoSyncEnabled] = useState(true);
  const [lastBgSync, setLastBgSync] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      const cfg = await getMobileSettings();
      setApiUrl(cfg.apiUrl);
      setSyncToken(cfg.syncToken);
      const hc = await checkHealthConnectAvailability();
      setHcStatus(hc.reason);
      const bg = await getBackgroundSyncState();
      setAutoSyncEnabled(bg.enabled);
      setLastBgSync(bg.lastLog);
      if (bg.enabled) {
        await registerPeriodicSync();
      }
      try {
        const data = await fetchOverview(cfg.apiUrl);
        setOverview(data);
      } catch {
        setStatusMsg('Configure your computer LAN API URL in Settings to connect.');
      }
    })();
  }, []);

  useEffect(() => {
    let running = false;
    const syncWhileOpen = async () => {
      if (running || AppState.currentState !== 'active') return;
      running = true;
      try {
        const state = await getBackgroundSyncState();
        if (!state.enabled) return;
        const summary = await runAllSourcesSync('foreground');
        setLastBgSync(summary);
        const cfg = await getMobileSettings();
        setOverview(await fetchOverview(cfg.apiUrl));
      } catch {
        // The manual Sync screen shows permission and connection errors.
      } finally {
        running = false;
      }
    };
    const timer = setInterval(syncWhileOpen, 60_000);
    const listener = AppState.addEventListener('change', state => {
      if (state === 'active') void syncWhileOpen();
    });
    void syncWhileOpen();
    return () => { clearInterval(timer); listener.remove(); };
  }, []);

  const refresh = async () => {
    setBusy(true);
    try {
      const data = await fetchOverview(apiUrl);
      setOverview(data);
      setStatusMsg('Dashboard refreshed.');
    } catch (err: any) {
      setStatusMsg(`Connection failed: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  const handleHealthConnectSync = async () => {
    setBusy(true);
    setStatusMsg('Syncing Health Connect records...');
    try {
      const summary = await runAllSourcesSync('manual', true);
      setLastBgSync(summary);
      setStatusMsg(summary);
      const data = await fetchOverview(apiUrl);
      setOverview(data);
    } catch (err: any) {
      setStatusMsg(err.message);
    } finally {
      setBusy(false);
    }
  };

  const toggleAutoSync = async (val: boolean) => {
    setAutoSyncEnabled(val);
    if (val) {
      const res = await registerPeriodicSync();
      setStatusMsg(res.message);
    } else {
      await unregisterDailySync();
      setStatusMsg('Automatic sync paused.');
    }
  };

  const handlePickFile = async (
    endpoint:
      | '/api/v1/connectors/weight/import'
      | '/api/v1/connectors/huawei/import'
      | '/api/v1/connectors/myfitnesspal/import'
      | '/api/v1/connectors/hevy/import'
      | '/api/v1/connectors/strava/import'
  ) => {
    try {
      const res = await DocumentPicker.getDocumentAsync({ copyToCacheDirectory: true });
      if (res.canceled || !res.assets?.length) return;
      const asset = res.assets[0];
      setBusy(true);
      const uploadRes = await uploadExportFile(
        { apiUrl, syncToken },
        endpoint,
        asset.uri,
        asset.name,
        asset.mimeType || 'application/octet-stream'
      );
      setStatusMsg(uploadRes.message);
      await refresh();
    } catch (err: any) {
      setStatusMsg(`Import failed: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  const handleQuickWeight = async () => {
    const w = parseFloat(weightInput);
    if (Number.isNaN(w) || w < 20 || w > 350) {
      setStatusMsg('Enter a valid weight in kg.');
      return;
    }
    setBusy(true);
    try {
      await logQuickWeight({ apiUrl, syncToken }, w, fatInput ? parseFloat(fatInput) : undefined);
      setWeightInput('');
      setFatInput('');
      setStatusMsg(`Logged ${w.toFixed(1)} kg to VitalX.`);
      await refresh();
    } catch (err: any) {
      setStatusMsg(`Weight log failed: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  const score = overview?.snapshot?.score ?? 0;
  const r = 64;
  const circ = 2 * Math.PI * r;
  const offset = circ - (score / 100) * circ;

  return (
    <SafeAreaView style={styles.root}>
      <StatusBar style="light" />
      <View style={styles.header}>
        <View style={styles.brand}>
          <VitalXMark size={24} />
          <Text style={styles.brandText}>VitalX Mobile</Text>
        </View>
        <TouchableOpacity onPress={refresh} style={styles.iconBtn}>
          <Ionicons name="refresh" size={18} color={colors.text} />
        </TouchableOpacity>
      </View>

      <ScrollView contentContainerStyle={styles.content}>
        {statusMsg && (
          <View style={styles.banner}>
            <Text style={styles.bannerText}>{statusMsg}</Text>
          </View>
        )}

        {tab === 'recovery' && (
          <>
            <View style={styles.cardCenter}>
              <Text style={styles.eyebrow}>DAILY RECOVERY</Text>
              <View style={styles.ringWrap}>
                <Svg width={152} height={152} style={{ transform: [{ rotate: '-90deg' }] }}>
                  <Circle cx={76} cy={76} r={r} stroke={colors.border} strokeWidth={12} fill="none" />
                  <Circle
                    cx={76}
                    cy={76}
                    r={r}
                    stroke={colors.pulse}
                    strokeWidth={12}
                    strokeLinecap="round"
                    fill="none"
                    strokeDasharray={circ}
                    strokeDashoffset={offset}
                  />
                </Svg>
                <View style={styles.ringCenter}>
                  <Text style={styles.scoreText}>{overview ? score : '—'}</Text>
                  <Text style={styles.scoreSub}>/ 100</Text>
                </View>
              </View>
              <Text style={styles.headline}>
                {overview?.snapshot?.headline || 'Connect to VitalX API'}
              </Text>
              <Text style={styles.bodyText}>
                {overview?.insight?.summary || 'Tap Settings to enter your VitalX server URL.'}
              </Text>
            </View>

            <View style={styles.grid}>
              <View style={styles.kpiCard}>
                <Text style={styles.kpiLabel}>Sleep</Text>
                <Text style={[styles.kpiValue, { color: colors.cyan }]}>
                  {overview?.snapshot?.sleep_hours_latest?.toFixed(1) ?? '—'}h
                </Text>
              </View>
              <View style={styles.kpiCard}>
                <Text style={styles.kpiLabel}>Resting HR</Text>
                <Text style={[styles.kpiValue, { color: colors.rose }]}>
                  {overview?.snapshot?.rhr_latest ? `${Math.round(overview.snapshot.rhr_latest)} bpm` : '—'}
                </Text>
              </View>
              <View style={styles.kpiCard}>
                <Text style={styles.kpiLabel}>Weight</Text>
                <Text style={[styles.kpiValue, { color: colors.violet }]}>
                  {overview?.snapshot?.latest_weight_kg?.toFixed(1) ?? '—'} kg
                </Text>
              </View>
              <View style={styles.kpiCard}>
                <Text style={styles.kpiLabel}>ACWR Load</Text>
                <Text style={[styles.kpiValue, { color: colors.pulse }]}>
                  {overview?.snapshot?.acwr?.toFixed(2) ?? '—'}
                </Text>
              </View>
              <View style={styles.kpiCard}>
                <Text style={styles.kpiLabel}>7d Avg Calories</Text>
                <Text style={[styles.kpiValue, { color: colors.amber }]}>
                  {overview?.snapshot?.calories_avg_7d ? `${Math.round(overview.snapshot.calories_avg_7d)}` : '—'}
                </Text>
              </View>
              <View style={styles.kpiCard}>
                <Text style={styles.kpiLabel}>7d Avg Protein</Text>
                <Text style={[styles.kpiValue, { color: colors.pulse }]}>
                  {overview?.snapshot?.protein_avg_7d ? `${Math.round(overview.snapshot.protein_avg_7d)}g` : '—'}
                </Text>
              </View>
            </View>
          </>
        )}

        {tab === 'sync' && (
          <>
            <View style={styles.card}>
              <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                <Text style={styles.cardTitle}>Auto Sync</Text>
                <Switch
                  value={autoSyncEnabled}
                  onValueChange={toggleAutoSync}
                  trackColor={{ false: colors.border, true: colors.pulse }}
                  thumbColor={colors.text}
                />
              </View>
              <Text style={styles.bodyText}>
                Checks Health Connect every minute while open. Android schedules background checks, pulling{' '}
                <Text style={{ color: colors.text, fontWeight: '700' }}>Gadgetbridge</Text> (sleep, HR, steps, workouts),{' '}
                <Text style={{ color: colors.text, fontWeight: '700' }}>MyFitnessPal</Text> (calories & macros), Hevy, Strava and OpenScale.
              </Text>
              {lastBgSync && <Text style={styles.hintText}>Last run: {lastBgSync}</Text>}
              <Text style={styles.hintText}>Health Connect: {hcStatus}</Text>
              <TouchableOpacity
                onPress={handleHealthConnectSync}
                disabled={busy}
                style={styles.primaryBtn}
              >
                {busy ? (
                  <ActivityIndicator color={colors.obsidian} />
                ) : (
                  <Text style={styles.primaryBtnText}>Sync Health Connect Now</Text>
                )}
              </TouchableOpacity>
            </View>

            <View style={styles.card}>
              <Text style={styles.cardTitle}>Free CSV Imports (No Pro Needed)</Text>
              <Text style={styles.bodyText}>
                Upload exports saved on your phone straight to your VitalX dashboard.
              </Text>
              <TouchableOpacity
                onPress={() => handlePickFile('/api/v1/connectors/hevy/import')}
                style={styles.secondaryBtn}
              >
                <Ionicons name="barbell-outline" size={18} color={colors.violet} />
                <Text style={styles.secondaryBtnText}>Import Hevy Workouts CSV</Text>
              </TouchableOpacity>
              <TouchableOpacity
                onPress={() => handlePickFile('/api/v1/connectors/strava/import')}
                style={[styles.secondaryBtn, { marginTop: 10 }]}
              >
                <Ionicons name="bicycle-outline" size={18} color={colors.cyan} />
                <Text style={styles.secondaryBtnText}>Import Strava activities.csv</Text>
              </TouchableOpacity>
              <TouchableOpacity
                onPress={() => handlePickFile('/api/v1/connectors/weight/import')}
                style={[styles.secondaryBtn, { marginTop: 10 }]}
              >
                <Ionicons name="scale-outline" size={18} color={colors.pulse} />
                <Text style={styles.secondaryBtnText}>Import Simple Weight Tracker CSV/JSON</Text>
              </TouchableOpacity>
              <TouchableOpacity
                onPress={() => handlePickFile('/api/v1/connectors/myfitnesspal/import')}
                style={[styles.secondaryBtn, { marginTop: 10 }]}
              >
                <Ionicons name="restaurant-outline" size={18} color={colors.amber} />
                <Text style={styles.secondaryBtnText}>Import MyFitnessPal Nutrition CSV</Text>
              </TouchableOpacity>
            </View>

            <View style={styles.card}>
              <Text style={styles.cardTitle}>Quick Weight Log</Text>
              <TextInput
                placeholder="Weight (kg), e.g. 77.2"
                placeholderTextColor={colors.dim}
                keyboardType="decimal-pad"
                value={weightInput}
                onChangeText={setWeightInput}
                style={styles.input}
              />
              <TextInput
                placeholder="Body fat % (optional)"
                placeholderTextColor={colors.dim}
                keyboardType="decimal-pad"
                value={fatInput}
                onChangeText={setFatInput}
                style={[styles.input, { marginTop: 10 }]}
              />
              <TouchableOpacity onPress={handleQuickWeight} style={[styles.primaryBtn, { marginTop: 12 }]}>
                <Text style={styles.primaryBtnText}>Log Weight</Text>
              </TouchableOpacity>
            </View>
          </>
        )}

        {tab === 'settings' && (
          <View style={styles.card}>
            <Text style={styles.cardTitle}>Server Connection</Text>
            <Text style={styles.bodyText}>
              Copy the API Server URL & Sync Token from Connections in your VitalX web dashboard.
            </Text>
            <Text style={styles.label}>API Server URL</Text>
            <TextInput
              value={apiUrl}
              onChangeText={setApiUrl}
              autoCapitalize="none"
              placeholder="http://192.168.1.100:8000"
              placeholderTextColor={colors.dim}
              style={styles.input}
            />
            <Text style={[styles.label, { marginTop: 12 }]}>Sync Token</Text>
            <TextInput
              value={syncToken}
              onChangeText={setSyncToken}
              autoCapitalize="none"
              style={styles.input}
            />
            <TouchableOpacity
              onPress={async () => {
                await saveMobileSettings({ apiUrl, syncToken });
                setStatusMsg('Settings saved. Refreshing...');
                await refresh();
              }}
              style={[styles.primaryBtn, { marginTop: 16 }]}
            >
              <Text style={styles.primaryBtnText}>Save & Test Connection</Text>
            </TouchableOpacity>

            <View style={styles.tipBox}>
              <Text style={styles.tipTitle}>Health Connect setup</Text>
              <Text style={styles.bodyText}>
                Since both <Text style={{ color: colors.text, fontWeight: '700' }}>Gadgetbridge</Text> and{' '}
                <Text style={{ color: colors.text, fontWeight: '700' }}>MyFitnessPal</Text> write directly to Google Health Connect,
                Enable the data you want each app to share in Health Connect, including OpenScale weight and Hevy workouts.
              </Text>
            </View>
          </View>
        )}
      </ScrollView>

      <View style={styles.tabBar}>
        {([
          ['recovery', 'Recovery', 'pulse'],
          ['sync', 'Sync', 'sync'],
          ['settings', 'Settings', 'settings-outline'],
        ] as const).map(([id, label, icon]) => (
          <TouchableOpacity key={id} onPress={() => setTab(id)} style={styles.tabItem}>
            <Ionicons name={icon} size={20} color={tab === id ? colors.pulse : colors.dim} />
            <Text style={[styles.tabLabel, tab === id && { color: colors.pulse }]}>{label}</Text>
          </TouchableOpacity>
        ))}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.obsidian },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 20,
    paddingVertical: 14,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
  },
  brand: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  brandText: { fontSize: 18, fontWeight: '800', color: colors.text },
  iconBtn: { padding: 8, backgroundColor: colors.surface, borderRadius: 10 },
  content: { padding: 18, paddingBottom: 32, gap: 14 },
  banner: {
    padding: 12,
    borderRadius: 12,
    backgroundColor: 'rgba(34,229,139,0.12)',
    borderWidth: 1,
    borderColor: 'rgba(34,229,139,0.35)',
  },
  bannerText: { color: colors.pulse, fontSize: 12 },
  card: {
    backgroundColor: colors.surface,
    borderRadius: 18,
    padding: 18,
    borderWidth: 1,
    borderColor: colors.border,
  },
  cardCenter: {
    backgroundColor: colors.surface,
    borderRadius: 18,
    padding: 20,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: colors.border,
  },
  eyebrow: { fontSize: 11, fontWeight: '700', letterSpacing: 1.8, color: colors.muted },
  ringWrap: { width: 152, height: 152, justifyContent: 'center', alignItems: 'center', marginVertical: 14 },
  ringCenter: { position: 'absolute', alignItems: 'center' },
  scoreText: { fontSize: 44, fontWeight: '800', color: colors.text },
  scoreSub: { fontSize: 12, color: colors.dim },
  headline: { fontSize: 16, fontWeight: '700', color: colors.pulse, marginBottom: 8 },
  cardTitle: { fontSize: 16, fontWeight: '700', color: colors.text, marginBottom: 6 },
  bodyText: { fontSize: 13, lineHeight: 19, color: colors.muted },
  hintText: { fontSize: 11, color: colors.cyan, marginTop: 8, marginBottom: 12 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 },
  kpiCard: {
    width: '48%',
    backgroundColor: colors.surface,
    borderRadius: 16,
    padding: 16,
    borderWidth: 1,
    borderColor: colors.border,
  },
  kpiLabel: { fontSize: 11, color: colors.muted, textTransform: 'uppercase' },
  kpiValue: { fontSize: 22, fontWeight: '800', marginTop: 6 },
  input: {
    backgroundColor: colors.obsidian,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    color: colors.text,
    fontSize: 14,
  },
  label: { fontSize: 12, color: colors.muted, marginBottom: 6, marginTop: 8 },
  primaryBtn: {
    backgroundColor: colors.pulse,
    borderRadius: 12,
    paddingVertical: 13,
    alignItems: 'center',
  },
  primaryBtnText: { color: colors.obsidian, fontWeight: '800', fontSize: 14 },
  secondaryBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    backgroundColor: colors.surfaceElevated,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 12,
    paddingVertical: 13,
    paddingHorizontal: 14,
    marginTop: 12,
  },
  secondaryBtnText: { color: colors.text, fontSize: 13, fontWeight: '600', flex: 1 },
  tipBox: {
    marginTop: 18,
    padding: 14,
    borderRadius: 12,
    backgroundColor: colors.obsidian,
    borderWidth: 1,
    borderColor: colors.border,
  },
  tipTitle: { fontSize: 12, fontWeight: '700', color: colors.cyan, marginBottom: 4 },
  tabBar: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    paddingVertical: 10,
    backgroundColor: colors.surface,
    borderTopWidth: 1,
    borderTopColor: colors.border,
  },
  tabItem: { alignItems: 'center', gap: 3 },
  tabLabel: { fontSize: 11, color: colors.dim, fontWeight: '600' },
});
