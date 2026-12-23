import React, { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  AppState,
  SafeAreaView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { Ionicons } from '@expo/vector-icons';
import { colors } from './src/theme/colors';
import { VitalXMark } from './src/components/VitalXMark';
import { getBackgroundSyncState, registerPeriodicSync, runAllSourcesSync } from './src/services/backgroundSync';
import {
  fetchOverview,
  getMobileSettings,
  fetchWorkouts,
  fetchWorkoutSummary,
  fetchCardio,
  fetchCardioSummary,
  fetchBiometrics,
  fetchBodyMetrics,
  fetchNutrition,
  fetchNutritionSummary,
  type MobileSettings,
} from './src/services/vitalxApi';
import type {
  OverviewResponse,
  Workout,
  WorkoutSummary,
  CardioActivity,
  CardioSummary,
  DailyBiometric,
  BodyMetric,
  NutritionEntry,
  NutritionSummary,
} from './src/types';
import { OverviewScreen } from './src/screens/OverviewScreen';
import { TrainingScreen } from './src/screens/TrainingScreen';
import { BiometricsScreen } from './src/screens/BiometricsScreen';
import { NutritionScreen } from './src/screens/NutritionScreen';
import { CoachScreen } from './src/screens/CoachScreen';
import { ConnectionsScreen } from './src/screens/ConnectionsScreen';

type Tab = 'overview' | 'training' | 'biometrics' | 'nutrition' | 'coach' | 'connections';

export default function App() {
  const [tab, setTab] = useState<Tab>('overview');
  const [settings, setSettings] = useState<MobileSettings>({ apiUrl: 'http://192.168.1.100:8000', syncToken: 'vitalx-local-sync' });
  
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [workouts, setWorkouts] = useState<Workout[]>([]);
  const [workoutSummary, setWorkoutSummary] = useState<WorkoutSummary | null>(null);
  const [cardio, setCardio] = useState<CardioActivity[]>([]);
  const [cardioSummary, setCardioSummary] = useState<CardioSummary | null>(null);
  const [biometrics, setBiometrics] = useState<DailyBiometric[]>([]);
  const [bodyMetrics, setBodyMetrics] = useState<BodyMetric[]>([]);
  const [nutrition, setNutrition] = useState<NutritionEntry[]>([]);
  const [nutritionSummary, setNutritionSummary] = useState<NutritionSummary | null>(null);

  const [refreshing, setRefreshing] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      const cfg = await getMobileSettings();
      setSettings(cfg);
      const bg = await getBackgroundSyncState();
      if (bg.enabled) {
        await registerPeriodicSync();
      }
      await loadAllData(cfg.apiUrl);
      setLoading(false);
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
        await runAllSourcesSync('foreground');
        const cfg = await getMobileSettings();
        const data = await fetchOverview(cfg.apiUrl);
        setOverview(data);
      } catch {
        // Errors handled by individual screens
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

  const loadAllData = async (apiUrl: string) => {
    try {
      const [overviewData, workoutsData, workoutSummaryData, cardioData, cardioSummaryData, biometricsData, bodyMetricsData, nutritionData, nutritionSummaryData] = await Promise.all([
        fetchOverview(apiUrl).catch(() => null),
        fetchWorkouts(apiUrl).catch(() => []),
        fetchWorkoutSummary(apiUrl).catch(() => null),
        fetchCardio(apiUrl).catch(() => []),
        fetchCardioSummary(apiUrl).catch(() => null),
        fetchBiometrics(apiUrl).catch(() => []),
        fetchBodyMetrics(apiUrl).catch(() => []),
        fetchNutrition(apiUrl).catch(() => []),
        fetchNutritionSummary(apiUrl).catch(() => null),
      ]);
      setOverview(overviewData);
      setWorkouts(workoutsData);
      setWorkoutSummary(workoutSummaryData);
      setCardio(cardioData);
      setCardioSummary(cardioSummaryData);
      setBiometrics(biometricsData);
      setBodyMetrics(bodyMetricsData);
      setNutrition(nutritionData);
      setNutritionSummary(nutritionSummaryData);
    } catch (err) {
      console.error('Failed to load data:', err);
    }
  };

  const refreshData = async () => {
    setRefreshing(true);
    await loadAllData(settings.apiUrl);
    setRefreshing(false);
  };

  const refreshOverview = async () => {
    setRefreshing(true);
    try {
      const data = await fetchOverview(settings.apiUrl);
      setOverview(data);
    } catch {}
    setRefreshing(false);
  };

  const refreshTraining = async () => {
    setRefreshing(true);
    try {
      const [workoutsData, summaryData, cardioData, cardioSummaryData] = await Promise.all([
        fetchWorkouts(settings.apiUrl),
        fetchWorkoutSummary(settings.apiUrl),
        fetchCardio(settings.apiUrl),
        fetchCardioSummary(settings.apiUrl),
      ]);
      setWorkouts(workoutsData);
      setWorkoutSummary(summaryData);
      setCardio(cardioData);
      setCardioSummary(cardioSummaryData);
    } catch {}
    setRefreshing(false);
  };

  const refreshBiometrics = async () => {
    setRefreshing(true);
    try {
      const [biometricsData, bodyMetricsData] = await Promise.all([
        fetchBiometrics(settings.apiUrl),
        fetchBodyMetrics(settings.apiUrl),
      ]);
      setBiometrics(biometricsData);
      setBodyMetrics(bodyMetricsData);
    } catch {}
    setRefreshing(false);
  };

  const refreshNutrition = async () => {
    setRefreshing(true);
    try {
      const [nutritionData, summaryData] = await Promise.all([
        fetchNutrition(settings.apiUrl),
        fetchNutritionSummary(settings.apiUrl),
      ]);
      setNutrition(nutritionData);
      setNutritionSummary(summaryData);
    } catch {}
    setRefreshing(false);
  };

  if (loading) {
    return (
      <SafeAreaView style={styles.root}>
        <StatusBar style="light" />
        <View style={{ flex: 1, justifyContent: 'center', alignItems: 'center' }}>
          <ActivityIndicator size="large" color={colors.pulse} />
          <Text style={{ color: colors.text, marginTop: 16 }}>Loading VitalX...</Text>
          <Text style={{ color: colors.dim, marginTop: 8, fontSize: 10 }}>Build {new Date().toISOString().slice(0,10)}</Text>
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.root}>
      <StatusBar style="light" />
      <View style={styles.header}>
        <View style={styles.brand}>
          <VitalXMark size={24} />
          <View>
            <Text style={styles.brandText}>VitalX</Text>
            <Text style={styles.tagline}>Recovery, refined</Text>
            <Text style={{ fontSize: 8, color: colors.dim }}>v2.0-build-{new Date().toISOString().slice(0,10)}</Text>
          </View>
        </View>
        <TouchableOpacity onPress={refreshData} style={styles.iconBtn}>
          <Ionicons name="refresh" size={18} color={colors.text} />
        </TouchableOpacity>
      </View>

      {tab === 'overview' && <OverviewScreen overview={overview} refreshing={refreshing} onRefresh={refreshOverview} />}
      {tab === 'training' && (
        <TrainingScreen
          workouts={workouts}
          workoutSummary={workoutSummary}
          cardio={cardio}
          cardioSummary={cardioSummary}
          refreshing={refreshing}
          onRefresh={refreshTraining}
        />
      )}
      {tab === 'biometrics' && (
        <BiometricsScreen
          biometrics={biometrics}
          bodyMetrics={bodyMetrics}
          refreshing={refreshing}
          onRefresh={refreshBiometrics}
          settings={settings}
        />
      )}
      {tab === 'nutrition' && (
        <NutritionScreen
          nutrition={nutrition}
          nutritionSummary={nutritionSummary}
          latestWeightKg={overview?.snapshot?.latest_weight_kg ?? null}
          refreshing={refreshing}
          onRefresh={refreshNutrition}
          settings={settings}
        />
      )}
      {tab === 'coach' && <CoachScreen overview={overview} apiUrl={settings.apiUrl} />}
      {tab === 'connections' && (
        <ConnectionsScreen settings={settings} onSettingsChange={setSettings} onRefresh={refreshData} />
      )}

      <View style={styles.tabBar}>
        {([
          ['overview', 'Overview', 'grid-outline'],
          ['training', 'Training', 'barbell-outline'],
          ['biometrics', 'Biometrics', 'heart-outline'],
          ['nutrition', 'Nutrition', 'restaurant-outline'],
          ['coach', 'Coach', 'sparkles-outline'],
          ['connections', 'Connect', 'link-outline'],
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
  tagline: { fontSize: 9, color: colors.dim, textTransform: 'uppercase', letterSpacing: 1.5 },
  iconBtn: { padding: 8, backgroundColor: colors.surface, borderRadius: 10 },
  tabBar: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    paddingVertical: 8,
    backgroundColor: colors.surface,
    borderTopWidth: 1,
    borderTopColor: colors.border,
  },
  tabItem: { alignItems: 'center', gap: 2, flex: 1 },
  tabLabel: { fontSize: 10, color: colors.dim, fontWeight: '600' },
});

