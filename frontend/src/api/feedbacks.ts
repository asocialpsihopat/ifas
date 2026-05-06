import { apiFetch } from './client';
import type { 
  FeedbacksListResponse, 
  FeedbackDetailResponse, 
  TopicsCloudResponse 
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
  min_count?: number;
  limit?: number;
}

export async function getTopicsCloud(params?: GetTopicsCloudParams): Promise<TopicsCloudResponse> {
  return apiFetch<TopicsCloudResponse>('/topics/cloud', { params });
}

export interface ConfigColors {
  sentiment: {
    positive: string;
    neutral: string;
    negative: string;
  };
}

export async function getConfigColors(): Promise<ConfigColors> {
  return apiFetch<ConfigColors>('/config');
}
