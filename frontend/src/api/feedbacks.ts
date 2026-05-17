import { apiFetch } from './client';
import type {
  FeedbacksListResponse,
  FeedbackDetailResponse,
  TopicsCloudResponse,
  ConfigResponse,
} from '../types/feedback';

export interface GetFeedbacksParams {
  year: number;
  type?: string[];
  age?: string;
  occupation?: string;
  position?: string;
  first_time?: boolean;
  willing_to_help?: boolean;
  is_detailed?: boolean;
  sentiment_min?: number;
  sentiment_max?: number;
  page?: number;
  per_page?: number;
  sort_by?: string;
  sort_order?: string;
}

export async function getFeedbacks(params: GetFeedbacksParams): Promise<FeedbacksListResponse> {
  return apiFetch<FeedbacksListResponse>('/feedbacks', { params: params as Record<string, any> });
}

export async function getFeedbackDetail(id: number): Promise<FeedbackDetailResponse> {
  return apiFetch<FeedbackDetailResponse>(`/feedbacks/${id}`);
}

export interface GetTopicsCloudParams {
  year?: number;
  type?: string[];
  sentiment_min?: number;
  sentiment_max?: number;
  filter_topics?: string[];
  min_count?: number;
  limit?: number;
}

export async function getTopicsCloud(params?: GetTopicsCloudParams): Promise<TopicsCloudResponse> {
  return apiFetch<TopicsCloudResponse>('/topics/cloud', { params });
}

export async function getConfig(): Promise<ConfigResponse> {
  return apiFetch<ConfigResponse>('/config');
}

/**
 * @deprecated Use getConfig() instead. Kept for backward compatibility.
 */
export async function getConfigColors(): Promise<ConfigResponse['sentiment']> {
  const config = await getConfig();
  return config.sentiment;
}
