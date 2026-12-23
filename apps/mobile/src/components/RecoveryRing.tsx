import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import Svg, { Circle } from 'react-native-svg';
import { colors } from '../theme/colors';

interface RecoveryRingProps {
  score: number | null;
  status: 'optimal' | 'moderate' | 'low' | 'unknown';
  headline?: string;
}

export function RecoveryRing({ score, status, headline }: RecoveryRingProps) {
  const r = 64;
  const circ = 2 * Math.PI * r;
  const offset = circ - ((score ?? 0) / 100) * circ;

  const ringColor =
    status === 'optimal' ? colors.pulse
      : status === 'moderate' ? colors.amber
        : status === 'low' ? colors.rose
          : colors.dim;

  return (
    <View style={styles.container}>
      <View style={styles.ringWrap}>
        <Svg width={152} height={152} style={{ transform: [{ rotate: '-90deg' }] }}>
          <Circle cx={76} cy={76} r={r} stroke={colors.border} strokeWidth={12} fill="none" />
          <Circle
            cx={76}
            cy={76}
            r={r}
            stroke={ringColor}
            strokeWidth={12}
            strokeLinecap="round"
            fill="none"
            strokeDasharray={circ}
            strokeDashoffset={offset}
          />
        </Svg>
        <View style={styles.ringCenter}>
          <Text style={styles.scoreText}>{score ?? '—'}</Text>
          <Text style={styles.scoreSub}>{score == null ? 'insufficient data' : '/ 100'}</Text>
        </View>
      </View>
      {headline && <Text style={[styles.headline, { color: ringColor }]}>{headline}</Text>}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { alignItems: 'center' },
  ringWrap: { width: 152, height: 152, justifyContent: 'center', alignItems: 'center', marginVertical: 14 },
  ringCenter: { position: 'absolute', alignItems: 'center' },
  scoreText: { fontSize: 44, fontWeight: '800', color: colors.text },
  scoreSub: { fontSize: 12, color: colors.dim },
  headline: { fontSize: 16, fontWeight: '700', marginTop: 8 },
});
