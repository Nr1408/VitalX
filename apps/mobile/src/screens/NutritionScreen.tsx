import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TextInput,
  TouchableOpacity,
  RefreshControl,
  ActivityIndicator,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { colors } from '../theme/colors';
import { KPICard } from '../components/KPICard';
import { ComposedChart } from '../components/ComposedChart';
import type { NutritionEntry, NutritionSummary } from '../types';
import type { MobileSettings } from '../services/vitalxApi';
import { logMeal } from '../services/vitalxApi';

interface NutritionScreenProps {
  nutrition: NutritionEntry[];
  nutritionSummary: NutritionSummary | null;
  latestWeightKg: number | null;
  refreshing: boolean;
  onRefresh: () => void;
  settings: MobileSettings;
}

export function NutritionScreen({
  nutrition,
  nutritionSummary,
  latestWeightKg,
  refreshing,
  onRefresh,
  settings,
}: NutritionScreenProps) {
  const [mealName, setMealName] = useState('Breakfast');
  const [calories, setCalories] = useState('');
  const [protein, setProtein] = useState('');
  const [carbs, setCarbs] = useState('');
  const [fat, setFat] = useState('');
  const [water, setWater] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const handleLogMeal = async () => {
    const cal = parseFloat(calories);
    const prot = parseFloat(protein);
    const carb = parseFloat(carbs);
    const fatVal = parseFloat(fat);
    if (Number.isNaN(cal) || Number.isNaN(prot) || Number.isNaN(carb) || Number.isNaN(fatVal)) {
      setMessage('Fill in all macro fields.');
      return;
    }
    setBusy(true);
    try {
      await logMeal(settings, {
        meal_name: mealName,
        calories: cal,
        protein_g: prot,
        carbs_g: carb,
        fat_g: fatVal,
        water_ml: water ? parseFloat(water) : null,
      });
      setCalories('');
      setProtein('');
      setCarbs('');
      setFat('');
      setWater('');
      setMessage(`Logged ${mealName} successfully.`);
      onRefresh();
    } catch (err: any) {
      setMessage(`Failed: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  const avg7d = nutritionSummary?.avg_7d;
  const proteinPerKg = latestWeightKg && avg7d ? avg7d.protein_g / latestWeightKg : null;
  const totalMacroG = avg7d ? avg7d.protein_g + avg7d.carbs_g + avg7d.fat_g : 1;
  const proteinPct = avg7d ? (avg7d.protein_g / totalMacroG) * 100 : 0;
  const carbsPct = avg7d ? (avg7d.carbs_g / totalMacroG) * 100 : 0;
  const fatPct = avg7d ? (avg7d.fat_g / totalMacroG) * 100 : 0;

  return (
    <ScrollView
      contentContainerStyle={styles.container}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.pulse} />}
    >
      {/* 7d avg KPI cards */}
      {avg7d && (
        <>
          <View style={styles.grid}>
            <KPICard
              label="Avg Calories"
              value={Math.round(avg7d.calories).toString()}
              subtitle="kcal/day (7d avg)"
              color={colors.amber}
              icon="flame"
            />
            <KPICard
              label="Avg Protein"
              value={Math.round(avg7d.protein_g).toString()}
              subtitle={proteinPerKg ? `${proteinPerKg.toFixed(1)} g/kg` : 'g/day'}
              color={colors.pulse}
              icon="nutrition"
            />
          </View>
          {/* Macro split bar */}
          <View style={styles.card}>
            <Text style={styles.cardTitle}>Macro Split (7d avg)</Text>
            <View style={styles.macroBar}>
              <View style={[styles.macroSegment, { flex: proteinPct, backgroundColor: colors.pulse }]}>
                <Text style={styles.macroText}>{proteinPct.toFixed(0)}% P</Text>
              </View>
              <View style={[styles.macroSegment, { flex: carbsPct, backgroundColor: colors.cyan }]}>
                <Text style={styles.macroText}>{carbsPct.toFixed(0)}% C</Text>
              </View>
              <View style={[styles.macroSegment, { flex: fatPct, backgroundColor: colors.amber }]}>
                <Text style={styles.macroText}>{fatPct.toFixed(0)}% F</Text>
              </View>
            </View>
          </View>
        </>
      )}

      {/* 14d calories/protein trend */}
      {nutritionSummary && nutritionSummary.daily_trend.length > 0 && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Calories & Protein (Last 14 Days)</Text>
          <ComposedChart
            data={nutritionSummary.daily_trend.slice(-14).map((d) => ({
              day: d.day.slice(5),
              calories: d.calories,
              protein: d.protein_g,
            }))}
            xKey="day"
            bars={[{ key: 'calories', color: colors.cyan }]}
            lines={[{ key: 'protein', color: colors.pulse }]}
            height={240}
          />
        </View>
      )}

      {/* Recent meals table */}
      {nutrition.length > 0 && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Recent Meals ({nutrition.length})</Text>
          <ScrollView horizontal style={{ marginTop: 10 }}>
            <View>
              <View style={styles.tableHeader}>
                <Text style={[styles.tableHeaderText, { width: 90 }]}>Date</Text>
                <Text style={[styles.tableHeaderText, { width: 120 }]}>Meal</Text>
                <Text style={[styles.tableHeaderText, { width: 70 }]}>Calories</Text>
                <Text style={[styles.tableHeaderText, { width: 70 }]}>Protein</Text>
                <Text style={[styles.tableHeaderText, { width: 70 }]}>Carbs</Text>
                <Text style={[styles.tableHeaderText, { width: 70 }]}>Fat</Text>
                <Text style={[styles.tableHeaderText, { width: 90 }]}>Source</Text>
              </View>
              {nutrition.slice(0, 30).map((entry) => (
                <View key={entry.id} style={styles.tableRow}>
                  <Text style={[styles.tableText, { width: 90 }]}>{entry.day}</Text>
                  <Text style={[styles.tableText, { width: 120 }]} numberOfLines={1}>
                    {entry.meal_name}
                  </Text>
                  <Text style={[styles.tableText, { width: 70 }]}>{Math.round(entry.calories)}</Text>
                  <Text style={[styles.tableText, { width: 70, color: colors.pulse }]}>{Math.round(entry.protein_g)}g</Text>
                  <Text style={[styles.tableText, { width: 70, color: colors.cyan }]}>{Math.round(entry.carbs_g)}g</Text>
                  <Text style={[styles.tableText, { width: 70, color: colors.amber }]}>{Math.round(entry.fat_g)}g</Text>
                  <Text style={[styles.tableText, { width: 90 }]} numberOfLines={1}>
                    {entry.source}
                  </Text>
                </View>
              ))}
            </View>
          </ScrollView>
        </View>
      )}

      {/* Quick meal log form */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>Quick Meal Log</Text>
        {message && <Text style={styles.message}>{message}</Text>}
        <Text style={styles.label}>Meal</Text>
        <View style={styles.mealPicker}>
          {['Breakfast', 'Lunch', 'Dinner', 'Snacks'].map((meal) => (
            <TouchableOpacity
              key={meal}
              onPress={() => setMealName(meal)}
              style={[styles.mealBtn, mealName === meal && styles.mealBtnActive]}
            >
              <Text style={[styles.mealBtnText, mealName === meal && styles.mealBtnTextActive]}>{meal}</Text>
            </TouchableOpacity>
          ))}
        </View>
        <Text style={styles.label}>Calories</Text>
        <TextInput
          placeholder="e.g. 650"
          placeholderTextColor={colors.dim}
          keyboardType="decimal-pad"
          value={calories}
          onChangeText={setCalories}
          style={styles.input}
        />
        <View style={styles.row}>
          <View style={{ flex: 1 }}>
            <Text style={styles.label}>Protein (g)</Text>
            <TextInput
              placeholder="e.g. 40"
              placeholderTextColor={colors.dim}
              keyboardType="decimal-pad"
              value={protein}
              onChangeText={setProtein}
              style={styles.input}
            />
          </View>
          <View style={{ flex: 1, marginLeft: 10 }}>
            <Text style={styles.label}>Carbs (g)</Text>
            <TextInput
              placeholder="e.g. 60"
              placeholderTextColor={colors.dim}
              keyboardType="decimal-pad"
              value={carbs}
              onChangeText={setCarbs}
              style={styles.input}
            />
          </View>
          <View style={{ flex: 1, marginLeft: 10 }}>
            <Text style={styles.label}>Fat (g)</Text>
            <TextInput
              placeholder="e.g. 20"
              placeholderTextColor={colors.dim}
              keyboardType="decimal-pad"
              value={fat}
              onChangeText={setFat}
              style={styles.input}
            />
          </View>
        </View>
        <Text style={styles.label}>Water (ml, optional)</Text>
        <TextInput
          placeholder="e.g. 500"
          placeholderTextColor={colors.dim}
          keyboardType="decimal-pad"
          value={water}
          onChangeText={setWater}
          style={styles.input}
        />
        <TouchableOpacity onPress={handleLogMeal} disabled={busy} style={[styles.primaryBtn, { marginTop: 12 }]}>
          {busy ? <ActivityIndicator color={colors.obsidian} /> : <Text style={styles.primaryBtnText}>Log Meal</Text>}
        </TouchableOpacity>
      </View>

      {nutrition.length === 0 && !nutritionSummary && (
        <View style={styles.card}>
          <Text style={styles.bodyText}>No nutrition data yet. Import MyFitnessPal CSV in Connections.</Text>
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
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 },
  macroBar: { flexDirection: 'row', height: 50, borderRadius: 12, overflow: 'hidden', marginTop: 10 },
  macroSegment: { justifyContent: 'center', alignItems: 'center' },
  macroText: { fontSize: 11, fontWeight: '700', color: colors.obsidian },
  message: { fontSize: 12, color: colors.cyan, marginBottom: 10, padding: 10, backgroundColor: `${colors.cyan}22`, borderRadius: 8 },
  label: { fontSize: 12, color: colors.muted, marginBottom: 6, marginTop: 12 },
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
  row: { flexDirection: 'row' },
  mealPicker: { flexDirection: 'row', gap: 8, marginTop: 6 },
  mealBtn: {
    flex: 1,
    paddingVertical: 10,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.obsidian,
    alignItems: 'center',
  },
  mealBtnActive: { backgroundColor: colors.pulse, borderColor: colors.pulse },
  mealBtnText: { fontSize: 12, fontWeight: '600', color: colors.muted },
  mealBtnTextActive: { color: colors.obsidian },
  primaryBtn: { backgroundColor: colors.pulse, borderRadius: 12, paddingVertical: 13, alignItems: 'center' },
  primaryBtnText: { color: colors.obsidian, fontWeight: '800', fontSize: 14 },
  tableHeader: { flexDirection: 'row', backgroundColor: colors.surfaceElevated, padding: 10, borderRadius: 8 },
  tableHeaderText: { fontSize: 11, fontWeight: '700', color: colors.muted, textTransform: 'uppercase' },
  tableRow: { flexDirection: 'row', padding: 10, borderBottomWidth: 1, borderBottomColor: colors.border },
  tableText: { fontSize: 12, color: colors.text },
});
