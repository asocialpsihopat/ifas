import { getConfigColors, type ConfigColors } from '../api/feedbacks';

let cachedColors: ConfigColors['sentiment'] | null = null;

export async function loadColors(): Promise<ConfigColors['sentiment']> {
  if (cachedColors) {
    return cachedColors;
  }
  try {
    const config = await getConfigColors();
    cachedColors = config.sentiment;
    return cachedColors!;
  } catch {
    return {
      positive: '#22c55e',
      neutral: '#6b7280',
      negative: '#ef4444',
    };
  }
}

function hexToRgb(hex: string): [number, number, number] {
  const h = hex.replace('#', '');
  return [
    parseInt(h.slice(0, 2), 16),
    parseInt(h.slice(2, 4), 16),
    parseInt(h.slice(4, 6), 16),
  ];
}

function rgbToHex(r: number, g: number, b: number): string {
  return `#${r.toString(16).padStart(2, '0')}${g.toString(16).padStart(2, '0')}${b.toString(16).padStart(2, '0')}`;
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function interpolateColor(
  colorFrom: [number, number, number],
  colorTo: [number, number, number],
  t: number,
): [number, number, number] {
  return [
    Math.round(lerp(colorFrom[0], colorTo[0], t)),
    Math.round(lerp(colorFrom[1], colorTo[1], t)),
    Math.round(lerp(colorFrom[2], colorTo[2], t)),
  ];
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
  colors: ConfigColors['sentiment'],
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
 * Для производительности предпочтительно использовать computeSentimentBadgeStyle
 * с заранее загруженными цветами.
 */
export async function getSentimentBadgeStyle(sentiment: number | null | undefined): Promise<SentimentBadgeStyle> {
  const colors = await loadColors();
  return computeSentimentBadgeStyle(sentiment, colors);
}
