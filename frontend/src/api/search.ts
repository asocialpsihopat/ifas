import { apiFetch } from './client';
import type { SearchParams, SearchResponse } from '../types/search';

export async function searchChunks(params: SearchParams): Promise<SearchResponse> {
  return apiFetch<SearchResponse>('/search', { params: params as Record<string, any> });
}