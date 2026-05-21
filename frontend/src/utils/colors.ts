// ─── Base color utilities ─────────────────────────────────────────────────────

export function hexToRgb(hex: string): [number, number, number] {
  const h = hex.replace('#', '');
  return [
    parseInt(h.slice(0, 2), 16),
    parseInt(h.slice(2, 4), 16),
    parseInt(h.slice(4, 6), 16),
  ];
}

export function rgbToHex(r: number, g: number, b: number): string {
  return `#${r.toString(16).padStart(2, '0')}${g.toString(16).padStart(2, '0')}${b.toString(16).padStart(2, '0')}`;
}

export function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

export function interpolateColor(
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

// ─── Sentiment badge style (from sentiment.ts) ────────────────────────────────

export interface SentimentBadgeStyle {
  backgroundColor: string;
  color: string;
}

interface SentimentColors {
  positive: string;
  neutral: string;
  negative: string;
}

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

  return {
    backgroundColor: rgbToHex(interpolated[0], interpolated[1], interpolated[2]),
    color: '#ffffff',
  };
}

// ─── Chunk badge color (from chunkColors.ts) ──────────────────────────────────

export function getChunkBadgeColor(
  chunkType: string,
  sentiment: number | null | undefined,
  colors: SentimentColors,
  chunkColors?: Record<string, string>,
): string {
  if (chunkType === 'proposal' && chunkColors?.proposal) {
    return chunkColors.proposal;
  }
  if (chunkType === 'solution' && chunkColors?.solution) {
    return chunkColors.solution;
  }
  if (chunkType === 'personal' && chunkColors?.personal) {
    return chunkColors.personal;
  }

  if (sentiment === null || sentiment === undefined) {
    return colors.neutral;
  }

  const clamped = Math.max(-1, Math.min(1, sentiment));
  const positive = hexToRgb(colors.positive);
  const neutral = hexToRgb(colors.neutral);
  const negative = hexToRgb(colors.negative);

  let interpolated: [number, number, number];
  if (clamped >= 0) {
    interpolated = interpolateColor(neutral, positive, clamped);
  } else {
    const t = clamped + 1;
    interpolated = interpolateColor(negative, neutral, t);
  }

  return rgbToHex(interpolated[0], interpolated[1], interpolated[2]);
}

// ─── Hardcoded chunk colors (from chunk.ts) ───────────────────────────────────

const FIXED_COLORS: Record<string, string> = {
  proposal: '#3b82f6',
  solution: '#14b8a6',
  personal: '#f97316',
};

export function getChunkColor(chunkType: string, sentiment: number): string {
  if (chunkType in FIXED_COLORS) {
    return FIXED_COLORS[chunkType];
  }

  const clamped = Math.max(-1, Math.min(1, sentiment));
  const positive = hexToRgb('#22c55e');
  const neutral = hexToRgb('#6b7280');
  const negative = hexToRgb('#ef4444');

  let interpolated: [number, number, number];
  if (clamped >= 0) {
    interpolated = interpolateColor(neutral, positive, clamped);
  } else {
    const t = clamped + 1;
    interpolated = interpolateColor(negative, neutral, t);
  }

  return rgbToHex(interpolated[0], interpolated[1], interpolated[2]);
}

export function getChunkHighlightColor(chunkType: string, sentiment: number): string {
  const hex = getChunkColor(chunkType, sentiment);
  const rgb = hexToRgb(hex);
  return `rgba(${rgb[0]}, ${rgb[1]}, ${rgb[2]}, 0.25)`;
}

// ─── Async config-based sentiment (from sentiment.ts) ─────────────────────────

let cachedSentimentColors: SentimentColors | null = null;

async function loadSentimentColors(): Promise<SentimentColors> {
  if (cachedSentimentColors) {
    return cachedSentimentColors;
  }
  try {
    const { getConfigColors } = await import('../api/feedbacks');
    const colors = await getConfigColors();
    cachedSentimentColors = colors;
    return cachedSentimentColors;
  } catch {
    return { positive: '#22c55e', neutral: '#6b7280', negative: '#ef4444' };
  }
}

export async function getSentimentBadgeStyle(sentiment: number | null | undefined): Promise<SentimentBadgeStyle> {
  const colors = await loadSentimentColors();
  return computeSentimentBadgeStyle(sentiment, colors);
}
