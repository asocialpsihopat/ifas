const BASE_URL = '/api';  // proxy handles the rest

interface FetchOptions extends RequestInit {
  params?: Record<string, any>;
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

  const { params, ...fetchOptions } = options;
  const response = await fetch(url.toString(), fetchOptions);
  
  if (!response.ok) {
    throw new Error(`API Error: ${response.status}`);
  }
  
  return response.json();
}
