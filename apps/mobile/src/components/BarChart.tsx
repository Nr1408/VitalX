import React from 'react';
import { Dimensions } from 'react-native';
import { BarChart as RNBarChart } from 'react-native-chart-kit';
import { colors } from '../theme/colors';

interface BarChartProps {
  data: any[];
  xKey: string;
  yKey?: string;
  color?: string;
  stacked?: boolean;
  stackKeys?: string[];
  stackColors?: string[];
  height?: number;
  horizontal?: boolean;
}

export function BarChart({
  data,
  xKey,
  yKey,
  color = colors.pulse,
  stacked = false,
  stackKeys = [],
  stackColors = [],
  height = 280,
  horizontal = false,
}: BarChartProps) {
  if (!data || data.length === 0) return null;

  const screenWidth = Dimensions.get('window').width - 36;

  // For stacked bars, sum all values
  const labels = data.map((d) => d[xKey] || '');
  const datasets = stacked && stackKeys.length > 0
    ? stackKeys.map((key, idx) => ({
        data: data.map((d) => d[key] || 0),
        color: () => stackColors[idx] || colors.pulse,
      }))
    : [{
        data: data.map((d) => d[yKey!] || 0),
      }];

  return (
    <RNBarChart
      data={{
        labels,
        datasets,
      }}
      width={screenWidth}
      height={height}
      yAxisLabel=""
      yAxisSuffix=""
      chartConfig={{
        backgroundColor: colors.surface,
        backgroundGradientFrom: colors.surface,
        backgroundGradientTo: colors.surface,
        decimalPlaces: 0,
        color: (opacity = 1) => color.replace(')', `, ${opacity})`).replace('#', 'rgba(').replace(/([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})/i, (_, r, g, b) => `${parseInt(r, 16)}, ${parseInt(g, 16)}, ${parseInt(b, 16)}`),
        labelColor: (opacity = 1) => `rgba(148, 163, 184, ${opacity})`,
        style: {
          borderRadius: 16,
        },
      }}
      style={{
        marginVertical: 8,
        borderRadius: 16,
      }}
      fromZero
    />
  );
}
