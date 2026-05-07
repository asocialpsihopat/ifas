import { useEffect, useState, useCallback } from 'react';
import { useAppConfig } from './useAppConfig';
import { hexToRgb, rgbToHex, interpolateColor } from '../utils/colors';

export function useSentimentColor(): (sentiment: number | null | undefined) => string {
  const { config } = useAppConfig();
  const [neutralRgb, setNeutralRgb] = useState<[number, number, number]>([107, 114, 128]);
  const [positiveRgb, setPositiveRgb] = useState<[number, number, number]>([34, 197, 94]);
  const [negativeRgb, setNegativeRgb] = useState<[number, number, number]>([239, 68, 68]);

  useEffect(() => {
    setNeutralRgb(hexToRgb(config.sentiment.neutral));
    setPositiveRgb(hexToRgb(config.sentiment.positive));
    setNegativeRgb(hexToRgb(config.sentiment.negative));
  }, [config.sentiment]);

  return useCallback((sentiment: number | null | undefined): string => {
    if (sentiment === null || sentiment === undefined) {
      return rgbToHex(...neutralRgb);
    }

    const clamped = Math.max(-1, Math.min(1, sentiment));

    let interpolated: [number, number, number];
    if (clamped >= 0) {
      interpolated = interpolateColor(neutralRgb, positiveRgb, clamped);
    } else {
      const t = clamped + 1;
      interpolated = interpolateColor(negativeRgb, neutralRgb, t);
    }

    return rgbToHex(interpolated[0], interpolated[1], interpolated[2]);
  }, [neutralRgb, positiveRgb, negativeRgb]);
}
