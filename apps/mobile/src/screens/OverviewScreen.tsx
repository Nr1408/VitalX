import React from 'react';
import { View, Text, StyleSheet, ScrollView, RefreshControl } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { colors } from '../theme/colors';
import { RecoveryRing } from '../components/RecoveryRing';
import { KPICard } from '../components/KPICard';
import { ComposedChart } from '../components/ComposedChart';
import type { OverviewResponse } from '../types';

interface OverviewScreenProps {
  overview: OverviewResponse | null;
  refreshing: boolean;
  onRefresh: () => void;
}

export function OverviewScreen({ overview, refreshing, onRefresh }: OverviewScreenProps) {
  if (!overview) {
    return (
      <ScrollView
        contentContainerStyle={styles.container}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.pulse} />}
      >
        <View style={styles.card}>
          <Text style={styles.bodyText}>Configure your VitalX API URL in Connections to load data.</Text>
        </View>
      </ScrollView>
    );
  }

  const { snapshot, insight, recovery_series, recent_timeline } = overview;
  const recentRecoveryPoints = recovery_series.slice(-14);
  const hasCompleteReadiness = recentRecoveryPoints.length > 0 && recentRecoveryPoints.every((point) => point.score !== null);

  return (
    <ScrollView
      contentContainerStyle={styles.container}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.pulse} />}
    >
      <View style={styles.cardCenter}>
        <Text style={styles.eyebrow}>READINESS ESTIMATE</Text>
        <RecoveryRing score={snapshot.score} status={snapshot.status} headline={snapshot.headline} />
        <Text style={styles.formulaText}>{snapshot.score_method}</Text>
        <Text style={styles.coverageText}>{snapshot.score_coverage}% of weighted signals available</Text>
        <Text style={styles.bodyText}>{insight.summary}</Text>
      </View>

      {/* AI Brief */}
      {(insight.wins.length > 0 || insight.recommendations.length > 0 || insight.risks.length > 0) && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>AI Brief</Text>
          {insight.wins.length > 0 && (
            <View style={{ marginTop: 8 }}>
              <Text style={[styles.pillLabel, { color: colors.pulse }]}>Wins</Text>
              {insight.wins.map((win, idx) => (
                <View key={idx} style={[styles.pill, { backgroundColor: `${colors.pulse}22`, borderColor: `${colors.pulse}44` }]}>
                  <Text style={[styles.pillText, { color: colors.pulse }]}>{win}</Text>
                </View>
              ))}
            </View>
          )}
          {insight.recommendations.length > 0 && (
            <View style={{ marginTop: 12 }}>
              <Text style={[styles.pillLabel, { color: colors.cyan }]}>Recommendations</Text>
              {insight.recommendations.map((rec, idx) => (
                <View key={idx} style={[styles.pill, { backgroundColor: `${colors.cyan}22`, borderColor: `${colors.cyan}44` }]}>
                  <Text style={[styles.pillText, { color: colors.cyan }]}>{rec}</Text>
                </View>
              ))}
            </View>
          )}
          {insight.risks.length > 0 && (
            <View style={{ marginTop: 12 }}>
              <Text style={[styles.pillLabel, { color: colors.rose }]}>Risks</Text>
              {insight.risks.map((risk, idx) => (
                <View key={idx} style={[styles.pill, { backgroundColor: `${colors.rose}22`, borderColor: `${colors.rose}44` }]}>
                  <Text style={[styles.pillText, { color: colors.rose }]}>{risk}</Text>
                </View>
              ))}
            </View>
          )}
        </View>
      )}

      {/* KPI Cards */}
      <View style={styles.grid}>
        <KPICard
          label="Sleep"
          value={snapshot.sleep_hours_latest?.toFixed(1) ?? '—'}
          subtitle="hours last night"
          color={colors.cyan}
          icon="moon"
        />
        <KPICard
          label="Resting HR"
          value={snapshot.rhr_latest ? `${Math.round(snapshot.rhr_latest)}` : '—'}
          subtitle="bpm"
          color={colors.rose}
          icon="heart"
        />
        <KPICard
          label="Weight"
          value={snapshot.latest_weight_kg?.toFixed(1) ?? '—'}
          subtitle="kg"
          color={colors.violet}
          icon="scale"
        />
        <KPICard
          label="ACWR Load"
          value={snapshot.acwr?.toFixed(2) ?? '—'}
          subtitle="acute:chronic"
          color={colors.pulse}
          icon="fitness"
        />
        <KPICard
          label="7d Avg Calories"
          value={snapshot.calories_avg_7d ? `${Math.round(snapshot.calories_avg_7d)}` : '—'}
          subtitle="kcal/day"
          color={colors.amber}
          icon="flame"
        />
        <KPICard
          label="7d Avg Protein"
          value={snapshot.protein_avg_7d ? `${Math.round(snapshot.protein_avg_7d)}` : '—'}
          subtitle="g/day"
          color={colors.pulse}
          icon="nutrition"
        />
      </View>

      {/* 14-day recovery + training load chart */}
      {recovery_series && recovery_series.length > 0 && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>14-Day Recovery & Training Load</Text>
          <ComposedChart
            data={recentRecoveryPoints.map((pt) => ({
              day: pt.day.slice(5),
              strength_load: pt.strength_load,
              cardio_load: pt.cardio_load,
              score: pt.score,
            }))}
            xKey="day"
            bars={[
              { key: 'strength_load', color: colors.violet },
              { key: 'cardio_load', color: colors.cyan },
            ]}
            lines={hasCompleteReadiness ? [{ key: 'score', color: colors.pulse }] : []}
            height={240}
          />
          {!hasCompleteReadiness && (
            <Text style={styles.formulaText}>Readiness trend is hidden while required signals are incomplete; training loads remain visible.</Text>
          )}
        </View>
      )}

      {/* Recent timeline */}
      {recent_timeline && recent_timeline.length > 0 && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Recent Activity</Text>
          {recent_timeline.map((item) => {
            const iconName = item.kind === 'workout' ? 'barbell' : item.kind === 'cardio' ? 'bicycle' : 'scale';
            const iconColor = item.kind === 'workout' ? colors.violet : item.kind === 'cardio' ? colors.cyan : colors.pulse;
            return (
              <View key={item.id} style={styles.timelineItem}>
                <View style={[styles.timelineIcon, { backgroundColor: `${iconColor}22` }]}>
                  <Ionicons name={iconName} size={18} color={iconColor} />
                </View>
                <View style={{ flex: 1 }}>
                  <Text style={styles.timelineTitle}>{item.title}</Text>
                  <Text style={styles.timelineSubtitle}>{item.subtitle}</Text>
                  <View style={{ flexDirection: 'row', gap: 8, marginTop: 4 }}>
                    <Text style={[styles.timelineBadge, { backgroundColor: `${iconColor}22`, color: iconColor }]}>
                      {item.source}
                    </Text>
                    <Text style={styles.timelineTime}>{new Date(item.timestamp).toLocaleTimeString()}</Text>
                  </View>
                </View>
              </View>
            );
          })}
        </View>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 18, paddingBottom: 32, gap: 14 },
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
  formulaText: { fontSize: 11, lineHeight: 16, color: colors.dim, textAlign: 'center', marginTop: 8 },
  coverageText: { fontSize: 11, fontWeight: '600', color: colors.muted, textAlign: 'center', marginTop: 6 },
  cardTitle: { fontSize: 16, fontWeight: '700', color: colors.text, marginBottom: 6 },
  bodyText: { fontSize: 13, lineHeight: 19, color: colors.muted, textAlign: 'center', marginTop: 8 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 },
  pillLabel: { fontSize: 11, fontWeight: '700', marginBottom: 6, textTransform: 'uppercase' },
  pill: { paddingVertical: 10, paddingHorizontal: 12, borderRadius: 10, borderWidth: 1, marginTop: 6 },
  pillText: { fontSize: 12, lineHeight: 17 },
  timelineItem: { flexDirection: 'row', gap: 12, paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: colors.border },
  timelineIcon: { width: 40, height: 40, borderRadius: 20, justifyContent: 'center', alignItems: 'center' },
  timelineTitle: { fontSize: 14, fontWeight: '700', color: colors.text },
  timelineSubtitle: { fontSize: 12, color: colors.muted, marginTop: 2 },
  timelineBadge: { fontSize: 10, fontWeight: '600', paddingHorizontal: 8, paddingVertical: 3, borderRadius: 6 },
  timelineTime: { fontSize: 10, color: colors.dim, paddingVertical: 3 },
});
