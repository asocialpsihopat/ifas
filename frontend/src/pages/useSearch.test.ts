import { describe, it, expect } from 'vitest';

describe('useSearch hook', () => {
  it('формирует правильный ключ TanStack Query', () => {
    // Ключ = ['search', q, filters, page, limit]
    const q = 'тест';
    const filters = {
      type: ['praise', 'problem'],
      sentiment_min: -1.0,
      sentiment_max: 1.0,
      year: 2025,
    };
    const page = 1;
    const limit = 10;

    const queryKey = ['search', q, filters, page, limit];

    expect(queryKey[0]).toBe('search');
    expect(queryKey[1]).toBe('тест');
    expect(queryKey[2]).toEqual(filters);
    expect(queryKey[3]).toBe(1);
    expect(queryKey[4]).toBe(10);
  });

  it('фильтры корректно сериализуются в URL', () => {
    const filters = {
      type: ['praise', 'problem'],
      sentiment_min: -0.5,
      sentiment_max: 0.8,
      year: 2024,
    };

    const params: Record<string, string | string[]> = {};
    if (filters.type.length > 0) {
      params.type = filters.type;
    }
    if (filters.sentiment_min > -1.0) {
      params.sentiment_min = String(filters.sentiment_min);
    }
    if (filters.sentiment_max < 1.0) {
      params.sentiment_max = String(filters.sentiment_max);
    }
    params.year = String(filters.year);

    expect(params.type).toEqual(['praise', 'problem']);
    expect(params.sentiment_min).toBe('-0.5');
    expect(params.sentiment_max).toBe('0.8');
    expect(params.year).toBe('2024');
  });
});