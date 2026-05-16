const BASE_URL = '/api';  // proxy handles the rest

interface FetchOptions extends RequestInit {
  params?: Record<string, any>;
  timeout?: number;
}

export async function apiFetch<T>(endpoint: string, options: FetchOptions = {}): Promise<T> {
  const url = new URL(BASE_URL + endpoint, window.location.origin);
  
  if (options.params) {
    Object.entries(options.params).forEach(([key, value]) => {
      if (value !== undefined && value !== null) {
        if (Array.isArray(value)) {
          value.forEach((v: any) => url.searchParams.append(key, String(v)));
        } else {
          url.searchParams.append(key, String(value));
        }
      }
    });
  }

  const { params, timeout, ...fetchOptions } = options;
  
  // Default timeout 55 seconds (before nginx 60s timeout)
  const timeoutMs = timeout ?? 55000;
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
  
  try {
    const response = await fetch(url.toString(), {
      ...fetchOptions,
      signal: controller.signal,
    });
    
    if (!response.ok) {
      const err = new Error(`API Error: ${response.status}`) as Error & { status: number };
      err.status = response.status;
      throw err;
    }
    
    return response.json();
  } finally {
    clearTimeout(timeoutId);
  }
}
