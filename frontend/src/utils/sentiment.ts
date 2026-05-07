import { getConfigColors } from '../api/feedbacks';
import { hexToRgb, rgbToHex, interpolateColor } from './colors';

interface SentimentColors {
  positive: string;
  neutral: string;
  negative: string;
}

let cachedColors: SentimentColors | null = null;

export async function loadColors(): Promise<SentimentColors> {
  if (cachedColors) {
    return cachedColors;
  }
  try {
    const colors = await getConfigColors();
    cachedColors = colors;
    return cachedColors;
  } catch {
    return {
      positive: '#22c55e',
      neutral: '#6b7280',
      negative: '#ef4444',
    };
  }
}

export interface SentimentBadgeStyle {
  backgroundColor: string;
  color: string;
}

/**
 * Синхронная функция для вычисления стиля badge сентимента.
 * Принимает уже загруженные цвета из конфига.
 */
export function computeSentimentBadgeStyle(
  sentiment: number | null | undefined,
  colors: SentimentColors,
): SentimentBadgeStyle {
  if (sentiment === null || sentiment === undefined) {
    return { backgroundColor: colors.neutral, color: '#ffffff' };
  }

  const clampedSentiment = Math.max(-1, Math.min(1, sentiment));

  const positive = hexToRgb(colors.positive);
  const neutral = hexToRgb(colors.neutral);
  const negative = hexToRgb(colors.negative);

  let interpolated: [number, number, number];
  if (clampedSentiment >= 0) {
    interpolated = interpolateColor(neutral, positive, clampedSentiment);
  } else {
    const t = clampedSentiment + 1;
    interpolated = interpolateColor(negative, neutral, t);
  }

  const backgroundColor = rgbToHex(interpolated[0], interpolated[1], interpolated[2]);

  return {
    backgroundColor,
    color: '#ffffff',
  };
}

/**
 * Асинхронная функция — загружает цвета из конфига (кэширует) и вычисляет стиль.
 */
export async function getSentimentBadgeStyle(sentiment: number | null | undefined): Promise<SentimentBadgeStyle> {
  const colors = await loadColors();
  return computeSentimentBadgeStyle(sentiment, colors);
}
