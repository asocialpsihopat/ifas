import { useEffect, useState, useCallback } from 'react';
import { getConfig } from '../api/feedbacks';
import type { ConfigResponse } from '../types/feedback';
import { getChunkBadgeColor } from '../utils/chunkColors';

const DEFAULT_COLORS: ConfigResponse = {
  sentiment: {
    positive: '#22c55e',
    neutral: '#6b7280',
    negative: '#ef4444',
    labels: {
      positive: '😍',
      neutral: '😐',
      negative: '😡',
    },
  },
  chunk_type_names: {
    praise: 'Похвала',
    problem: 'Проблема',
    proposal: 'Предложение',
    solution: 'Решение',
    vibe: 'Атмосфера',
  },
};

export function useAppConfig() {
  const [config, setConfig] = useState<ConfigResponse>(DEFAULT_COLORS);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    getConfig().then((apiConfig) => {
      const sentimentLabels = (apiConfig as any).sentiment_labels;
      setConfig({
        sentiment: {
          ...apiConfig.sentiment,
          labels: sentimentLabels ?? DEFAULT_COLORS.sentiment.labels,
        },
        chunk_type_names: apiConfig.chunk_type_names,
      });
    }).catch(() => {}).finally(() => setLoaded(true));
  }, []);

  return { config, loaded };
}

export function useChunkBadgeStyle() {
  const { config } = useAppConfig();

  return useCallback(
    (chunkType: string, sentiment: number | null | undefined): { backgroundColor: string; color: string } => {
      const backgroundColor = getChunkBadgeColor(chunkType, sentiment, config.sentiment);
      return { backgroundColor, color: '#ffffff' };
    },
    [config.sentiment],
  );
}
