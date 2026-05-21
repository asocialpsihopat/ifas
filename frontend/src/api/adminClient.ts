import type {
  LoginResponse,
  FeedbackListResponse,
  FeedbackDetailResponse,
  BatchesListResponse,
  BatchDetailItem,
  StatsResponse,
  TopicsListResponse,
  TopicDetailResponse,
  QuestionsListResponse,
  CreateQuestionResponse,
  QuestionDetailResponse,
  ActionResponse,
  UploadResponse,
  MetricsSnapshot,
} from './adminTypes';

const ADMIN_BASE = '/api/admin';

interface FetchOptions extends RequestInit {
  params?: Record<string, unknown>;
}

function getToken(): string | null {
  return sessionStorage.getItem('admin_token');
}

export function setToken(token: string): void {
  sessionStorage.setItem('admin_token', token);
}

export function clearToken(): void {
  sessionStorage.removeItem('admin_token');
}

export function isAuthenticated(): boolean {
  return !!getToken();
}

async function adminFetch<T>(endpoint: string, options: FetchOptions = {}): Promise<T> {
  const url = new URL(ADMIN_BASE + endpoint, window.location.origin);

  if (options.params) {
    Object.entries(options.params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') {
        if (Array.isArray(value)) {
          value.forEach((v) => url.searchParams.append(key, String(v)));
        } else {
          url.searchParams.append(key, String(value));
        }
      }
    });
  }

  const { params, ...fetchOptions } = options;
  const token = getToken();

  const headers: Record<string, string> = {
    ...(fetchOptions.headers as Record<string, string>),
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  if (!(options.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }

  const response = await fetch(url.toString(), {
    ...fetchOptions,
    headers,
  });

  if (response.status === 401) {
    clearToken();
    window.location.href = '/admin/login';
    throw new Error('Unauthorized');
  }

  if (!response.ok) {
    const err = new Error(`API Error: ${response.status}`) as Error & { status: number };
    err.status = response.status;
    throw err;
  }

  return response.json();
}

// Auth
export async function login(password: string): Promise<LoginResponse> {
  return adminFetch<LoginResponse>('/login', {
    method: 'POST',
    body: JSON.stringify({ password }),
  });
}

// Feedbacks
export async function getFeedbacks(params?: { year?: number; page?: number; sort?: string; order?: string }): Promise<FeedbackListResponse> {
  return adminFetch<FeedbackListResponse>('/feedbacks', { params });
}

export async function getFeedback(id: number): Promise<FeedbackDetailResponse> {
  return adminFetch<FeedbackDetailResponse>(`/feedbacks/${id}`);
}

export async function deleteFeedback(id: number): Promise<ActionResponse> {
  return adminFetch<ActionResponse>(`/feedbacks/${id}/delete`, { method: 'POST' });
}

export async function rechunkFeedback(id: number): Promise<ActionResponse> {
  return adminFetch<ActionResponse>(`/feedbacks/${id}/rechunk`, { method: 'POST' });
}

export async function retryStage2(id: number): Promise<ActionResponse> {
  return adminFetch<ActionResponse>(`/feedbacks/${id}/retry-stage2`, { method: 'POST' });
}

// Chunks
export async function regenerateChunkEmbedding(id: number): Promise<ActionResponse> {
  return adminFetch<ActionResponse>(`/chunks/${id}/regenerate-embedding`, { method: 'POST' });
}

// Batches
export async function getBatches(params?: { year?: number }): Promise<BatchesListResponse> {
  return adminFetch<BatchesListResponse>('/batches', { params });
}

export async function getBatch(id: number): Promise<BatchDetailItem> {
  return adminFetch<BatchDetailItem>(`/batches/${id}`);
}

// Stats
export async function getStats(params?: { year?: number }): Promise<StatsResponse> {
  return adminFetch<StatsResponse>('/stats', { params });
}

// Topics
export async function getTopics(params?: { type?: string; page?: number; sort?: string; order?: string }): Promise<TopicsListResponse> {
  return adminFetch<TopicsListResponse>('/topics', { params });
}

export async function getTopic(name: string, params?: { type?: string; page?: number }): Promise<TopicDetailResponse> {
  return adminFetch<TopicDetailResponse>(`/topics/${encodeURIComponent(name)}`, { params });
}

// Questions
export async function getQuestions(): Promise<QuestionsListResponse> {
  return adminFetch<QuestionsListResponse>('/questions');
}

export async function createQuestion(text: string): Promise<CreateQuestionResponse> {
  return adminFetch<CreateQuestionResponse>('/questions', {
    method: 'POST',
    body: JSON.stringify({ text }),
  });
}

export async function getQuestion(id: number, params?: { type?: string }): Promise<QuestionDetailResponse> {
  return adminFetch<QuestionDetailResponse>(`/questions/${id}`, { params });
}

// Upload
export async function uploadCsv(file: File, year: number): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('year', String(year));
  return adminFetch<UploadResponse>('/upload', { method: 'POST', body: formData });
}

// Metrics
export async function getAdminMetrics(): Promise<MetricsSnapshot> {
  return adminFetch<MetricsSnapshot>('/metrics');
}
