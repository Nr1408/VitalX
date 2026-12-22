import React from 'react';
import { Dimensions } from 'react-native';
import { LineChart as RNLineChart } from 'react-native-chart-kit';
import { colors } from '../theme/colors';

interface ComposedChartProps {
  data: any[];
  xKey: string;
  bars?: { key: string; color: string }[];
  lines?: { key: string; color: string }[];
  height?: number;
}

export function ComposedChart({ data, xKey, bars = [], lines = [], height = 280 }: ComposedChartProps) {
  if (!data || data.length === 0) return null;

  const screenWidth = Dimensions.get('window').width - 36;

  // For now, just show lines since react-native-chart-kit doesn't support composed charts well
  // We'll combine bar and line data into multiple line datasets
  const allKeys = [...bars.map(b => ({ key: b.key, color: b.color })), ...lines.map(l => ({ key: l.key, color: l.color }))];
  
  const datasets = allKeys.map((item) => ({
    data: data.map((d) => d[item.key] || 0),
    color: () => item.color,
    strokeWidth: lines.some(l => l.key === item.key) ? 2 : 3,
  }));

  const labels = data.map((d) => d[xKey] || '');

  return (
    <RNLineChart
      data={{
        labels,
        datasets,
      }}
      width={screenWidth}
      height={height}
      chartConfig={{
        backgroundColor: colors.surface,
        backgroundGradientFrom: colors.surface,
        backgroundGradientTo: colors.surface,
        decimalPlaces: 0,
        color: (opacity = 1) => `rgba(241, 245, 249, ${opacity})`,
        labelColor: (opacity = 1) => `rgba(148, 163, 184, ${opacity})`,
        style: {
          borderRadius: 16,
        },
        propsForDots: {
          r: '3',
          strokeWidth: '1',
        },
      }}
      bezier
      style={{
        marginVertical: 8,
        borderRadius: 16,
      }}
    />
  );
}
