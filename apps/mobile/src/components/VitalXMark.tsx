import React from 'react';
import Svg, { Path } from 'react-native-svg';

export function VitalXMark({ size = 24 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="27 32 54 48">
      <Path fill="#22E58B" d="M29,35 L40,35 L53,62 L66,35 L78,35 L56,77 L49,77 Z" />
      <Path fill="#38BDF8" d="M58,39 L66,39 L79,61 L75,69 Z" />
    </Svg>
  );
}
