/**
 * Общие утилиты для работы с цветами.
 *
 * Используются в sentiment.ts и chunk.ts.
 */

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
