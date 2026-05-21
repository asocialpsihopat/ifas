export interface AnswerItem {
  question_type: string;
  question_text: string;
  answer_text?: string | null;
  headline?: string | null;
  sentiment?: number | null;
  is_detailed?: boolean | null;
  detailed_topics?: string[] | null;
}

export interface FeedbackItem {
  id: number;
  year: number;
  age?: string | null;
  occupation?: string | null;
  position?: string | null;
  first_time?: boolean | null;
  willing_to_help?: boolean | null;
  answered_at?: string | null;
  is_processed: boolean;
  overall_sentiment?: number | null;
  headline?: string | null;
  main_topics?: string[] | null;
  is_detailed?: boolean | null;
  writing_style?: string | null;
  chunks_count: number;
  response_length: number;
  answers: AnswerItem[];
}

export interface FeedbacksListResponse {
  total: number;
  page: number;
  per_page: number;
  feedbacks: FeedbackItem[];
}

export interface ChunkItem {
  id: number;
  chunk_type: string;
  text: string;
  sentiment: number;
  topics: string[];
  position?: number | null;
  start_char?: number | null;
  end_char?: number | null;
}

export interface FeedbackDetailResponse extends FeedbackItem {
  processing_stage?: string | null;
  chunks: ChunkItem[];
}

export interface TopicCloudItem {
  topic: string;
  total_count: number;
  median_sentiment?: number | null;
  counts_by_type: Record<string, number>;
  median_sentiment_by_type: Record<string, number | null>;
}

export interface TopicsCloudResponse {
  topics: TopicCloudItem[];
}

export interface SentimentLabels {
  positive: string;
  neutral: string;
  negative: string;
}

export interface SentimentColors {
  positive: string;
  neutral: string;
  negative: string;
}

export interface ConfigResponse {
  sentiment: SentimentColors & { labels: SentimentLabels };
  chunk_type_names: Record<string, string>;
  chunk_type_emojis: Record<string, string>;
  chunk_type_colors: Record<string, string>;
  default_year: number;
  cloud_display_limit: number;
}
