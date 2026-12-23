import React, { useState } from 'react';
import { View, Text, StyleSheet, ScrollView, TouchableOpacity, RefreshControl } from 'react-native';
import { colors } from '../theme/colors';
import { LineChart } from '../components/LineChart';
import { BarChart } from '../components/BarChart';
import { KPICard } from '../components/KPICard';
import type { Workout, WorkoutSummary, CardioActivity, CardioSummary } from '../types';

interface TrainingScreenProps {
  workouts: Workout[];
  workoutSummary: WorkoutSummary | null;
  cardio: CardioActivity[];
  cardioSummary: CardioSummary | null;
  refreshing: boolean;
  onRefresh: () => void;
}

export function TrainingScreen({ workouts, workoutSummary, cardio, cardioSummary, refreshing, onRefresh }: TrainingScreenProps) {
  const [activeTab, setActiveTab] = useState<'hevy' | 'cardio'>('hevy');
  const [expandedWorkout, setExpandedWorkout] = useState<number | null>(null);

  return (
    <ScrollView
      contentContainerStyle={styles.container}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.pulse} />}
    >
      {/* Tab switcher */}
      <View style={styles.tabSwitcher}>
        <TouchableOpacity
          style={[styles.tab, activeTab === 'hevy' && styles.tabActive]}
          onPress={() => setActiveTab('hevy')}
        >
          <Text style={[styles.tabText, activeTab === 'hevy' && styles.tabTextActive]}>Hevy Strength</Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.tab, activeTab === 'cardio' && styles.tabActive]}
          onPress={() => setActiveTab('cardio')}
        >
          <Text style={[styles.tabText, activeTab === 'cardio' && styles.tabTextActive]}>Cardio</Text>
        </TouchableOpacity>
      </View>

      {activeTab === 'hevy' && (
        <>
          {/* Volume trend */}
          {workoutSummary && workoutSummary.volume_trend.length > 0 && (
            <View style={styles.card}>
              <Text style={styles.cardTitle}>Volume Trend (Last 10 Workouts)</Text>
              <LineChart
                data={workoutSummary.volume_trend.slice(-10).map((w) => ({
                  date: w.date.slice(5),
                  volume_kg: w.volume_kg,
                }))}
                xKey="date"
                yKeys={['volume_kg']}
                chartColors={[colors.violet]}
                height={220}
              />
            </View>
          )}

          {/* Muscle breakdown */}
          {workoutSummary && workoutSummary.muscle_breakdown.length > 0 && (
            <View style={styles.card}>
              <Text style={styles.cardTitle}>Muscle Group Breakdown</Text>
              <BarChart
                data={workoutSummary.muscle_breakdown.slice(0, 8).map((m) => ({ muscle: m.muscle, volume: m.volume_kg }))}
                xKey="muscle"
                yKey="volume"
                color={colors.violet}
                height={220}
                horizontal
              />
            </View>
          )}

          {/* Personal records */}
          {workoutSummary && workoutSummary.personal_records.length > 0 && (
            <View style={styles.card}>
              <Text style={styles.cardTitle}>Personal Records</Text>
              <View style={styles.grid}>
                {workoutSummary.personal_records.slice(0, 8).map((pr, idx) => (
                  <View key={idx} style={styles.prCard}>
                    <Text style={styles.prExercise}>{pr.exercise}</Text>
                    <Text style={styles.prMuscle}>{pr.muscle_group}</Text>
                    <Text style={styles.prValue}>
                      {pr.weight_kg}kg × {pr.reps}
                    </Text>
                    <Text style={styles.pr1RM}>Est 1RM: {pr.est_1rm.toFixed(1)}kg</Text>
                    <Text style={styles.prDate}>{pr.date}</Text>
                  </View>
                ))}
              </View>
            </View>
          )}

          {/* Workout log */}
          {workouts.length > 0 ? (
            <View style={styles.card}>
              <Text style={styles.cardTitle}>Workout Log ({workouts.length})</Text>
              {workouts.slice(0, 20).map((workout) => (
                <TouchableOpacity
                  key={workout.id}
                  style={styles.workoutCard}
                  onPress={() => setExpandedWorkout(expandedWorkout === workout.id ? null : workout.id)}
                >
                  <View style={styles.workoutHeader}>
                    <Text style={styles.workoutTitle}>{workout.title}</Text>
                    <Text style={styles.workoutDate}>{workout.started_at.split('T')[0]}</Text>
                  </View>
                  <View style={styles.workoutStats}>
                    <Text style={styles.workoutStat}>{workout.duration_minutes} min</Text>
                    <Text style={styles.workoutStat}>{workout.total_sets} sets</Text>
                    <Text style={styles.workoutStat}>{workout.total_volume_kg.toFixed(0)} kg</Text>
                    {workout.avg_rpe && <Text style={styles.workoutStat}>RPE {workout.avg_rpe.toFixed(1)}</Text>}
                  </View>
                  {expandedWorkout === workout.id && workout.sets.length > 0 && (
                    <View style={styles.setsTable}>
                      <View style={styles.setsHeader}>
                        <Text style={[styles.setsHeaderText, { flex: 2 }]}>Exercise</Text>
                        <Text style={[styles.setsHeaderText, { flex: 1 }]}>Set</Text>
                        <Text style={[styles.setsHeaderText, { flex: 1 }]}>Weight</Text>
                        <Text style={[styles.setsHeaderText, { flex: 1 }]}>Reps</Text>
                        <Text style={[styles.setsHeaderText, { flex: 1 }]}>RPE</Text>
                      </View>
                      {workout.sets.map((set) => (
                        <View key={set.id} style={styles.setsRow}>
                          <Text style={[styles.setsText, { flex: 2 }]} numberOfLines={1}>
                            {set.exercise_name}
                          </Text>
                          <Text style={[styles.setsText, { flex: 1 }]}>{set.set_index}</Text>
                          <Text style={[styles.setsText, { flex: 1 }]}>{set.weight_kg}</Text>
                          <Text style={[styles.setsText, { flex: 1 }]}>{set.reps}</Text>
                          <Text style={[styles.setsText, { flex: 1 }]}>
                            {set.rpe ?? '—'}
                            {set.is_pr && '🏆'}
                          </Text>
                        </View>
                      ))}
                    </View>
                  )}
                </TouchableOpacity>
              ))}
            </View>
          ) : (
            <View style={styles.card}>
              <Text style={styles.bodyText}>No workouts yet. Import Hevy CSV in Connections.</Text>
            </View>
          )}
        </>
      )}

      {activeTab === 'cardio' && (
        <>
          {/* Cardio KPIs */}
          {cardioSummary && (
            <View style={styles.grid}>
              <KPICard
                label="Total Distance"
                value={cardioSummary.total_distance_km.toFixed(1)}
                subtitle="km"
                color={colors.cyan}
                icon="bicycle"
              />
              <KPICard
                label="Total Time"
                value={Math.round(cardioSummary.total_minutes).toString()}
                subtitle="minutes"
                color={colors.violet}
                icon="time"
              />
              <KPICard
                label="Elevation"
                value={Math.round(cardioSummary.total_elevation_m).toString()}
                subtitle="meters"
                color={colors.pulse}
                icon="trending-up"
              />
              <KPICard
                label="Activities"
                value={cardioSummary.total_activities.toString()}
                subtitle="total"
                color={colors.amber}
                icon="checkmark-circle"
              />
            </View>
          )}

          {/* Cardio trend */}
          {cardioSummary && cardioSummary.trend.length > 0 && (
            <View style={styles.card}>
              <Text style={styles.cardTitle}>Distance Trend (Last 14 Activities)</Text>
              <BarChart
                data={cardioSummary.trend.slice(-14).map((c) => ({ date: c.date.slice(5), distance: c.distance_km }))}
                xKey="date"
                yKey="distance"
                color={colors.cyan}
                height={220}
              />
            </View>
          )}

          {/* Activity table */}
          {cardio.length > 0 ? (
            <View style={styles.card}>
              <Text style={styles.cardTitle}>Activity Log ({cardio.length})</Text>
              <ScrollView horizontal style={{ marginTop: 10 }}>
                <View>
                  <View style={styles.tableHeader}>
                    <Text style={[styles.tableHeaderText, { width: 180 }]}>Name</Text>
                    <Text style={[styles.tableHeaderText, { width: 80 }]}>Type</Text>
                    <Text style={[styles.tableHeaderText, { width: 90 }]}>Date</Text>
                    <Text style={[styles.tableHeaderText, { width: 70 }]}>Distance</Text>
                    <Text style={[styles.tableHeaderText, { width: 60 }]}>Time</Text>
                    <Text style={[styles.tableHeaderText, { width: 60 }]}>Avg HR</Text>
                    <Text style={[styles.tableHeaderText, { width: 60 }]}>Pace</Text>
                  </View>
                  {cardio.slice(0, 30).map((activity) => (
                    <View key={activity.id} style={styles.tableRow}>
                      <Text style={[styles.tableText, { width: 180 }]} numberOfLines={1}>
                        {activity.name}
                      </Text>
                      <Text style={[styles.tableText, { width: 80 }]}>{activity.activity_type}</Text>
                      <Text style={[styles.tableText, { width: 90 }]}>{activity.started_at.split('T')[0]}</Text>
                      <Text style={[styles.tableText, { width: 70 }]}>{activity.distance_km.toFixed(1)} km</Text>
                      <Text style={[styles.tableText, { width: 60 }]}>{activity.duration_minutes} min</Text>
                      <Text style={[styles.tableText, { width: 60 }]}>{activity.avg_hr ? `${activity.avg_hr} bpm` : '—'}</Text>
                      <Text style={[styles.tableText, { width: 60 }]}>
                        {activity.avg_pace_min_km ? `${activity.avg_pace_min_km.toFixed(1)}` : '—'}
                      </Text>
                    </View>
                  ))}
                </View>
              </ScrollView>
            </View>
          ) : (
            <View style={styles.card}>
              <Text style={styles.bodyText}>No cardio activities yet. Sync exercise sessions through Health Connect.</Text>
            </View>
          )}
        </>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 18, paddingBottom: 32, gap: 14 },
  card: { backgroundColor: colors.surface, borderRadius: 18, padding: 18, borderWidth: 1, borderColor: colors.border },
  cardTitle: { fontSize: 16, fontWeight: '700', color: colors.text, marginBottom: 6 },
  bodyText: { fontSize: 13, lineHeight: 19, color: colors.muted },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 },
  tabSwitcher: { flexDirection: 'row', gap: 10, backgroundColor: colors.surface, borderRadius: 12, padding: 6 },
  tab: { flex: 1, paddingVertical: 10, alignItems: 'center', borderRadius: 8 },
  tabActive: { backgroundColor: colors.pulse },
  tabText: { fontSize: 13, fontWeight: '600', color: colors.muted },
  tabTextActive: { color: colors.obsidian },
  prCard: { width: '48%', backgroundColor: colors.surfaceElevated, borderRadius: 12, padding: 12, borderWidth: 1, borderColor: colors.border },
  prExercise: { fontSize: 13, fontWeight: '700', color: colors.text },
  prMuscle: { fontSize: 11, color: colors.violet, marginTop: 2 },
  prValue: { fontSize: 16, fontWeight: '800', color: colors.pulse, marginTop: 6 },
  pr1RM: { fontSize: 11, color: colors.muted, marginTop: 2 },
  prDate: { fontSize: 10, color: colors.dim, marginTop: 4 },
  workoutCard: { backgroundColor: colors.surfaceElevated, borderRadius: 12, padding: 14, marginTop: 10, borderWidth: 1, borderColor: colors.border },
  workoutHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  workoutTitle: { fontSize: 14, fontWeight: '700', color: colors.text, flex: 1 },
  workoutDate: { fontSize: 11, color: colors.dim },
  workoutStats: { flexDirection: 'row', gap: 12, marginTop: 8 },
  workoutStat: { fontSize: 11, color: colors.muted, backgroundColor: colors.obsidian, paddingHorizontal: 8, paddingVertical: 4, borderRadius: 6 },
  setsTable: { marginTop: 12, backgroundColor: colors.obsidian, borderRadius: 8, padding: 8 },
  setsHeader: { flexDirection: 'row', paddingBottom: 6, borderBottomWidth: 1, borderBottomColor: colors.border },
  setsHeaderText: { fontSize: 10, fontWeight: '700', color: colors.muted, textTransform: 'uppercase' },
  setsRow: { flexDirection: 'row', paddingVertical: 6, borderBottomWidth: 1, borderBottomColor: colors.border },
  setsText: { fontSize: 11, color: colors.text },
  tableHeader: { flexDirection: 'row', backgroundColor: colors.surfaceElevated, padding: 10, borderRadius: 8 },
  tableHeaderText: { fontSize: 11, fontWeight: '700', color: colors.muted, textTransform: 'uppercase' },
  tableRow: { flexDirection: 'row', padding: 10, borderBottomWidth: 1, borderBottomColor: colors.border },
  tableText: { fontSize: 12, color: colors.text },
});
