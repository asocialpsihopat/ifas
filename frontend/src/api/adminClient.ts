const ADMIN_BASE = '/api/admin';

interface FetchOptions extends RequestInit {
  params?: Record<string, any>;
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
          value.forEach((v: any) => url.searchParams.append(key, String(v)));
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
export async function login(password: string): Promise<{ access_token: string }> {
  const data = await adminFetch<{ access_token: string }>('/login', {
    method: 'POST',
    body: JSON.stringify({ password }),
  });
  return data;
}

// Feedbacks
export async function getFeedbacks(params?: Record<string, any>) {
  return adminFetch<any>('/feedbacks', { params });
}

export async function getFeedback(id: number) {
  return adminFetch<any>(`/feedbacks/${id}`);
}

export async function deleteFeedback(id: number) {
  return adminFetch<any>(`/feedbacks/${id}/delete`, { method: 'POST' });
}

export async function rechunkFeedback(id: number) {
  return adminFetch<any>(`/feedbacks/${id}/rechunk`, { method: 'POST' });
}

export async function retryStage2(id: number) {
  return adminFetch<any>(`/feedbacks/${id}/retry-stage2`, { method: 'POST' });
}

// Chunks
export async function regenerateChunkEmbedding(id: number) {
  return adminFetch<any>(`/chunks/${id}/regenerate-embedding`, { method: 'POST' });
}

// Batches
export async function getBatches(params?: Record<string, any>) {
  return adminFetch<any>('/batches', { params });
}

export async function getBatch(id: number) {
  return adminFetch<any>(`/batches/${id}`);
}

// Stats
export async function getStats(params?: Record<string, any>) {
  return adminFetch<any>('/stats', { params });
}

// Topics
export async function getTopics(params?: Record<string, any>) {
  return adminFetch<any>('/topics', { params });
}

export async function getTopic(name: string, params?: Record<string, any>) {
  return adminFetch<any>(`/topics/${encodeURIComponent(name)}`, { params });
}

// Questions
export async function getQuestions() {
  return adminFetch<any>('/questions');
}

export async function createQuestion(text: string) {
  return adminFetch<any>('/questions', {
    method: 'POST',
    body: JSON.stringify({ text }),
  });
}

export async function getQuestion(id: number, params?: Record<string, any>) {
  return adminFetch<any>(`/questions/${id}`, { params });
}

// Upload
export async function uploadCsv(file: File, year: number) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('year', String(year));

  const token = getToken();
  const response = await fetch(`${ADMIN_BASE}/upload`, {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: formData,
  });

  if (response.status === 401) {
    clearToken();
    window.location.href = '/admin/login';
    throw new Error('Unauthorized');
  }

  if (!response.ok) {
    throw new Error(`Upload failed: ${response.status}`);
  }

  return response.json();
}

// Metrics
export async function getAdminMetrics() {
  return adminFetch<any>('/metrics');
}
