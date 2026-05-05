import { getConfigColors, type ConfigColors } from '../api/feedbacks';

let cachedColors: ConfigColors['sentiment'] | null = null;

async function loadColors(): Promise<ConfigColors['sentiment']> {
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

export async function getSentimentBadgeStyle(sentiment: number | null | undefined): Promise<SentimentBadgeStyle> {
  if (sentiment === null || sentiment === undefined) {
    return { backgroundColor: '#6b7280', color: '#ffffff' };
  }

  const clampedSentiment = Math.max(-1, Math.min(1, sentiment));
  const colors = await loadColors();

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
  const isDark = interpolated[0] < 128 && interpolated[1] < 128 && interpolated[2] < 128;

  return {
    backgroundColor,
    color: isDark ? '#ffffff' : '#000000',
  };
}