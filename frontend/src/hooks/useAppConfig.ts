import { useCallback } from 'react';
import { useQuery } from '@tanstack/react-query';
import { getConfig } from '../api/feedbacks';
import type { ConfigResponse } from '../types/feedback';
import { getChunkBadgeColor } from '../utils/chunkColors';

const FALLBACK: ConfigResponse = {
  sentiment: {
    positive: '#22c55e',
    neutral: '#6b7280',
    negative: '#ef4444',
    labels: { positive: '😍', neutral: '😐', negative: '😡' },
  },
  chunk_type_names: {},
  chunk_type_emojis: {},
  chunk_type_colors: {
    proposal: '#3b82f6',
    solution: '#14b8a6',
    personal: '#f97316',
  },
  default_year: 2025,
  cloud_display_limit: 100,
};

function normalizeConfig(apiConfig: ConfigResponse): ConfigResponse {
  const sentimentLabels = (apiConfig as any).sentiment_labels;
  return {
    sentiment: {
      ...apiConfig.sentiment,
      labels: sentimentLabels ?? FALLBACK.sentiment.labels,
    },
    chunk_type_names: apiConfig.chunk_type_names,
    chunk_type_emojis: apiConfig.chunk_type_emojis,
    chunk_type_colors: apiConfig.chunk_type_colors ?? FALLBACK.chunk_type_colors,
    default_year: apiConfig.default_year ?? FALLBACK.default_year,
    cloud_display_limit: apiConfig.cloud_display_limit ?? FALLBACK.cloud_display_limit,
  };
}

export function useAppConfig() {
  const query = useQuery({
    queryKey: ['app-config'],
    queryFn: () => getConfig().then(normalizeConfig),
    staleTime: 300_000,
    retry: false,
  });

  return { config: query.data ?? FALLBACK, loaded: !query.isLoading };
}

export function useChunkBadgeStyle() {
  const { config } = useAppConfig();

  return useCallback(
    (chunkType: string, sentiment: number | null | undefined): { backgroundColor: string; color: string } => {
      const backgroundColor = getChunkBadgeColor(chunkType, sentiment, config.sentiment, config.chunk_type_colors);
      return { backgroundColor, color: '#ffffff' };
    },
    [config.sentiment, config.chunk_type_colors],
  );
}
