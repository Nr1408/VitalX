import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { colors } from '../theme/colors';

interface KPICardProps {
  label: string;
  value: string;
  subtitle?: string;
  color: string;
  icon?: keyof typeof Ionicons.glyphMap;
}

export function KPICard({ label, value, subtitle, color, icon }: KPICardProps) {
  return (
    <View style={styles.card}>
      <View style={styles.header}>
        {icon && (
          <View style={[styles.iconCircle, { backgroundColor: `${color}22` }]}>
            <Ionicons name={icon} size={16} color={color} />
          </View>
        )}
        <Text style={styles.label}>{label}</Text>
      </View>
      <Text style={[styles.value, { color }]}>{value}</Text>
      {subtitle && <Text style={styles.subtitle}>{subtitle}</Text>}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    width: '48%',
    backgroundColor: colors.surface,
    borderRadius: 16,
    padding: 16,
    borderWidth: 1,
    borderColor: colors.border,
  },
  header: { flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 8 },
  iconCircle: { width: 28, height: 28, borderRadius: 14, justifyContent: 'center', alignItems: 'center' },
  label: { fontSize: 11, color: colors.muted, textTransform: 'uppercase', flex: 1 },
  value: { fontSize: 22, fontWeight: '800' },
  subtitle: { fontSize: 10, color: colors.dim, marginTop: 4 },
});
