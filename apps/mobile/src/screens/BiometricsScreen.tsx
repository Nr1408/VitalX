import React, { useState } from 'react';
import { View, Text, StyleSheet, ScrollView, TextInput, TouchableOpacity, RefreshControl, ActivityIndicator } from 'react-native';
import { colors } from '../theme/colors';
import { BarChart } from '../components/BarChart';
import { LineChart } from '../components/LineChart';
import { ComposedChart } from '../components/ComposedChart';
import type { DailyBiometric, BodyMetric } from '../types';
import type { MobileSettings } from '../services/vitalxApi';
import { logQuickWeight } from '../services/vitalxApi';

interface BiometricsScreenProps {
  biometrics: DailyBiometric[];
  bodyMetrics: BodyMetric[];
  refreshing: boolean;
  onRefresh: () => void;
  settings: MobileSettings;
}

export function BiometricsScreen({ biometrics, bodyMetrics, refreshing, onRefresh, settings }: BiometricsScreenProps) {
  const [weightInput, setWeightInput] = useState('');
  const [fatInput, setFatInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const handleQuickWeight = async () => {
    const w = parseFloat(weightInput);
    if (Number.isNaN(w) || w < 20 || w > 350) {
      setMessage('Enter a valid weight in kg.');
      return;
    }
    setBusy(true);
    try {
      await logQuickWeight(settings, w, fatInput ? parseFloat(fatInput) : undefined);
      setWeightInput('');
      setFatInput('');
      setMessage(`Logged ${w.toFixed(1)} kg successfully.`);
      onRefresh();
    } catch (err: any) {
      setMessage(`Failed: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  const last21Biometrics = biometrics.slice(-21);
  const last30Weight = bodyMetrics.slice(-30);

  return (
    <ScrollView
      contentContainerStyle={styles.container}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.pulse} />}
    >
      {/* Sleep stages chart */}
      {last21Biometrics.length > 0 && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Sleep Stages (Last 21 Days)</Text>
          <BarChart
            data={last21Biometrics.map((b) => ({
              day: b.day.slice(5),
              deep: (b.deep_sleep_min ?? 0) / 60,
              rem: (b.rem_sleep_min ?? 0) / 60,
              light: (b.light_sleep_min ?? 0) / 60,
            }))}
            xKey="day"
            stacked
            stackKeys={['deep', 'rem', 'light']}
            stackColors={[colors.cyan, colors.violet, '#475569']}
            height={240}
          />
        </View>
      )}

      {/* RHR/HRV line chart */}
      {last21Biometrics.length > 0 && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Resting HR & HRV (Last 21 Days)</Text>
          <LineChart
            data={last21Biometrics.map((b) => ({
              day: b.day.slice(5),
              rhr: b.resting_hr ?? 0,
              hrv: b.hrv_ms ?? 0,
            }))}
            xKey="day"
            yKeys={['rhr', 'hrv']}
            chartColors={[colors.rose, colors.pulse]}
            height={220}
          />
        </View>
      )}

      {/* Steps bar chart */}
      {last21Biometrics.length > 0 && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Daily Steps (Last 21 Days)</Text>
          <BarChart
            data={last21Biometrics.map((b) => ({ day: b.day.slice(5), steps: b.steps ?? 0 }))}
            xKey="day"
            yKey="steps"
            color={colors.pulse}
            height={200}
          />
        </View>
      )}

      {/* Body weight trend */}
      {last30Weight.length > 0 && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Weight Trend (Last 30 Entries)</Text>
          <ComposedChart
            data={last30Weight.map((w) => ({
              date: w.measured_at.split('T')[0].slice(5),
              weight: w.weight_kg,
              avg: w.moving_avg_7d ?? w.weight_kg,
            }))}
            xKey="date"
            lines={[
              { key: 'weight', color: colors.dim },
              { key: 'avg', color: colors.pulse },
            ]}
            height={220}
          />
        </View>
      )}

      {/* Quick weight log form */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>Quick Weight Log</Text>
        {message && <Text style={styles.message}>{message}</Text>}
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
        <TouchableOpacity onPress={handleQuickWeight} disabled={busy} style={[styles.primaryBtn, { marginTop: 12 }]}>
          {busy ? <ActivityIndicator color={colors.obsidian} /> : <Text style={styles.primaryBtnText}>Log Weight</Text>}
        </TouchableOpacity>
      </View>

      {biometrics.length === 0 && bodyMetrics.length === 0 && (
        <View style={styles.card}>
          <Text style={styles.bodyText}>No biometric data yet. Sync Health Connect in Connections.</Text>
        </View>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 18, paddingBottom: 32, gap: 14 },
  card: { backgroundColor: colors.surface, borderRadius: 18, padding: 18, borderWidth: 1, borderColor: colors.border },
  cardTitle: { fontSize: 16, fontWeight: '700', color: colors.text, marginBottom: 6 },
  bodyText: { fontSize: 13, lineHeight: 19, color: colors.muted },
  message: { fontSize: 12, color: colors.cyan, marginBottom: 10, padding: 10, backgroundColor: `${colors.cyan}22`, borderRadius: 8 },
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
  primaryBtn: { backgroundColor: colors.pulse, borderRadius: 12, paddingVertical: 13, alignItems: 'center' },
  primaryBtnText: { color: colors.obsidian, fontWeight: '800', fontSize: 14 },
});
