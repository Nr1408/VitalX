import React from 'react';
import { Dimensions } from 'react-native';
import { LineChart as RNLineChart } from 'react-native-chart-kit';
import { colors } from '../theme/colors';

interface LineChartProps {
  data: any[];
  xKey: string;
  yKeys: string[];
  chartColors: string[];
  height?: number;
  area?: boolean;
}

export function LineChart({ data, xKey, yKeys, chartColors, height = 280 }: LineChartProps) {
  if (!data || data.length === 0) return null;

  const screenWidth = Dimensions.get('window').width - 36;

  const datasets = yKeys.map((key, idx) => ({
    data: data.map((d) => d[key] || 0),
    color: () => chartColors[idx] || colors.pulse,
    strokeWidth: 2,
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
