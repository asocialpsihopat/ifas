export interface SentimentLabels {
  positive: string;
  neutral: string;
  negative: string;
}

export interface SentimentColors {
  positive: string;
  neutral: string;
  negative: string;
  labels: SentimentLabels;
}

export interface ConfigResponse {
  sentiment: SentimentColors;
  chunk_type_names: Record<string, string>;
}

export interface ChunkWithAnswer {
  id: number;
  text: string;
  chunk_type: string;
  sentiment: number;
  topics: string[];
  feedback_id: number;
  start_char: number | null;
  end_char: number | null;
  answered_at: string | null;
  answer: {
    answer_text: string | null;
    headline: string | null;
    sentiment: number | null;
    detailed_topics: string[];
  } | null;
}

export interface FeedbackGroup {
  feedback_id: number;
  min_sentiment: number;
  max_sentiment: number;
  chunks: ChunkWithAnswer[];
}

export interface ChunksByTopicResponse {
  total_count: number;
  items: FeedbackGroup[];
}

export interface GetChunksByTopicParams {
  topics: string[];
  year?: number;
  type?: string[];
  sentiment_min?: number;
  sentiment_max?: number;
  sort_by?: 'sentiment' | 'answered_at';
  sort_order?: 'asc' | 'desc';
  page?: number;
  per_page?: number;
}
