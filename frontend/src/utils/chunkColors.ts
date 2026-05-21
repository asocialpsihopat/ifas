/**
 * Утилиты для расчёта цветов чанков по типу и сентименту.
 *
 * Зеркало логики из app/utils/colors.py (get_chunk_color).
 */

import type { ConfigResponse } from '../types/feedback';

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

/**
 * Возвращает цвет фона для бейджа чанка по типу и сентименту.
 *
 * Логика идентична app/utils/colors.py::get_chunk_color:
 * - proposal: всегда синий
 * - solution: всегда бирюзовый
 * - personal: всегда рыжий
 * - praise/problem: интерполяция по сентименту
 * - null/undefined sentiment: серый
 */
export function getChunkBadgeColor(
  chunkType: string,
  sentiment: number | null | undefined,
  colors: ConfigResponse['sentiment'],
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
