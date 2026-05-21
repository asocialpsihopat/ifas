/**
 * Утилиты для работы с чанками на фронтенде.
 *
 * Цвета синхронизированы с backend (app/utils/colors.py).
 */

import { hexToRgb, rgbToHex, interpolateColor } from './colors';

const CHUNK_TYPE_INFO: Record<string, { emoji: string; label: string }> = {
  praise: { emoji: '👏', label: 'Praise' },
  problem: { emoji: '😡', label: 'Problem' },
  solution: { emoji: '🛠️', label: 'Solution' },
  proposal: { emoji: '💡', label: 'Proposal' },
  personal: { emoji: '💖', label: 'Личное' },
};

const FIXED_COLORS: Record<string, string> = {
  proposal: '#3b82f6',
  solution: '#14b8a6',
  personal: '#f97316',
};

export function getChunkTypeInfo(chunkType: string): { emoji: string; label: string } {
  return CHUNK_TYPE_INFO[chunkType] || { emoji: '📝', label: chunkType };
}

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
