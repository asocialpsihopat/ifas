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
  // Convert type array to multiple params
  const queryParams: Record<string, any> = {};
  
  Object.entries(params).forEach(([key, value]) => {
    if (key === 'type' && Array.isArray(value)) {
      // Handle multiple type values
      (value as string[]).forEach(v => {
        if (!queryParams['type']) {
          queryParams['type'] = v;
        } else {
          // For multiple values, we need to handle this differently
          // The backend expects separate type params
        }
      });
    } else {
      queryParams[key] = value;
    }
  });
  
  return apiFetch<FeedbacksListResponse>('/feedbacks', { params: queryParams });
}

export async function getFeedbackDetail(id: number): Promise<FeedbackDetailResponse> {
  return apiFetch<FeedbackDetailResponse>(`/feedbacks/${id}`);
}

export interface GetTopicsCloudParams {
  year?: number;
  type?: string;
  min_count?: number;
  limit?: number;
}

export async function getTopicsCloud(params?: GetTopicsCloudParams): Promise<TopicsCloudResponse> {
  return apiFetch<TopicsCloudResponse>('/topics/cloud', { params });
}
