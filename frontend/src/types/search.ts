export interface SearchParams {
  q: string;
  type?: string[];
  sentiment_min?: number;
  sentiment_max?: number;
  year?: number;
  mode?: 'analytics' | 'quick';
  limit?: number;
  offset?: number;
}

export interface ChunkSearchItem {
  id: number;
  text: string;
  chunk_type: string;
  sentiment: number;
  topics: string[];
  feedback_id: number;
  score?: number;
  start_char?: number | null;
  end_char?: number | null;
}

export interface SearchResponse {
  total_count: number;
  items: ChunkSearchItem[];
  cutoff_index: number | null;
}