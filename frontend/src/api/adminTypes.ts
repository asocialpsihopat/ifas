export interface LoginRequest {
  password: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  role: string;
  expires_in: number;
}

export interface PaginationInfo {
  total: number;
  page: number;
  per_page: number;
  total_pages: number;
}

export interface FeedbackListItem {
  id: number;
  year: number | null;
  age: string | null;
  occupation: string | null;
  position: string | null;
  first_time: boolean | null;
  willing_to_help: boolean | null;
  overall_sentiment: number | null;
  processing_stage: string | null;
  headlines: string | null;
  topics: string | null;
  chunks_count: number | null;
  chars_count: number | null;
  batch_id: number | null;
  answered_at: string | null;
  created_at: string | null;
  is_detailed: boolean | null;
  writing_style: string | null;
  is_processed: boolean;
}

export interface AnswerItem {
  id: number;
  question_type: string;
  answer_text: string | null;
  sentiment: number | null;
  details_flag: boolean | null;
  detailed_topics: string[];
  headline: string | null;
}

export interface ChunkItem {
  id: number;
  feedback_id: number | null;
  chunk_type: string | null;
  chunk_text: string | null;
  sentiment: number | null;
  embedding_status: string | null;
  reasoning_text: string | null;
  topics: string[];
}

export interface ChunkWithScore {
  chunk: ChunkItem;
  similarity: number | null;
}

export interface FeedbackDetailResponse {
  feedback: FeedbackListItem;
  answers: AnswerItem[];
  answers_by_type: Record<string, AnswerItem>;
  chunks: ChunkItem[];
  questions_map: Record<string, string>;
  emojis: Record<string, string>;
  chunk_type_names: Record<string, string>;
}

export interface BatchListItem {
  id: number;
  stage: string | null;
  status: string | null;
  batch_count: number | null;
  total_chunks: number;
  model: string | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  reasoning_tokens: number | null;
  total_tokens: number | null;
  cost: number | null;
  duration_ms: number | null;
  created_at: string | null;
  completed_at: string | null;
}

export interface BatchDetailItem {
  id: number;
  stage: string | null;
  status: string | null;
  batch_count: number | null;
  total_chunks: number;
  model: string | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  reasoning_tokens: number | null;
  total_tokens: number | null;
  cost: number | null;
  duration_ms: number | null;
  reasoning_text: string | null;
  created_at: string | null;
  completed_at: string | null;
  feedbacks: FeedbackListItem[];
  feedback_chunks: Record<string, ChunkItem[]>;
  chunk_type_names: Record<string, string>;
  emojis: Record<string, string>;
}

export interface StatDict {
  sum: number | null;
  min: number | null;
  max: number | null;
  avg: number | null;
  median: number | null;
}

export interface StatsSummaryItem {
  batches_count: number;
  total_feedbacks: number;
  total_chunks: number;
  tokens_stats: StatDict | null;
  prompt_tokens_stats: StatDict | null;
  reasoning_tokens_stats: StatDict | null;
  completion_tokens_stats: StatDict | null;
  cost_stats: StatDict | null;
  duration_stats: StatDict | null;
  chunks_per_feedback_stats: StatDict | null;
  chunks_per_batch_stats: StatDict | null;
  chars_per_feedback_stats: StatDict | null;
  chars_per_batch_stats: StatDict | null;
}

export interface StatsResponse {
  all: StatsSummaryItem | null;
  stage1: StatsSummaryItem | null;
  stage2: StatsSummaryItem | null;
}

export interface TopicListItem {
  topic: string;
  count: number;
  median_sentiment: number | null;
  praise: number;
  problem: number;
  proposal: number;
  solution: number;
  personal: number;
  praise_median_sentiment: number | null;
  problem_median_sentiment: number | null;
  proposal_median_sentiment: number | null;
  solution_median_sentiment: number | null;
  personal_median_sentiment: number | null;
}

export interface TopicsTotals {
  total: number;
  praise: number;
  problem: number;
  proposal: number;
  solution: number;
  personal: number;
}

export interface TopicsListResponse {
  topics: TopicListItem[];
  filtered_topics: TopicListItem[] | null;
  pagination: PaginationInfo;
  filtered_pagination: PaginationInfo | null;
  totals: TopicsTotals;
  current_type: string | null;
}

export interface TopicDetailResponse {
  topic_name: string;
  current_type: string | null;
  chunks: ChunkItem[];
  total: number;
  unique_feedbacks: number;
  avg_sentiment: number | null;
  min_sentiment: number | null;
  max_sentiment: number | null;
  counts_by_type: Record<string, number>;
  emojis: Record<string, string>;
  chunk_type_names: Record<string, string>;
}

export interface QuestionListItem {
  id: number;
  text: string;
  cache_hits: number;
  created_at: string | null;
}

export interface QuestionsListResponse {
  questions: QuestionListItem[];
}

export interface CreateQuestionResponse {
  success: boolean;
  duplicate: boolean;
  question_id: number;
  message: string;
}

export interface QuestionDetailResponse {
  question: QuestionListItem;
  has_embedding: boolean;
  chunks: ChunkWithScore[];
  chunk_counts: Record<string, number>;
  current_type: string | null;
  emojis: Record<string, string>;
  chunk_type_names: Record<string, string>;
}

export interface ActionResponse {
  success: boolean;
  message: string;
}

export interface UploadResponse {
  success: boolean;
  message: string;
  year: number;
}

export interface MetricsSnapshot {
  feedbacks_processed: number;
  chunks_created: number;
  topics_total: number;
  avg_chunks_per_feedback: number;
  llm_requests: number;
  llm_cost_total: number;
  llm_tokens_prompt: number;
  llm_tokens_completion: number;
  llm_tokens_reasoning: number;
  errors_total: number;
  database_errors: number;
  celery_queue_length: number;
  batch_buffer_size: number;
}

export interface BatchSummaryDict {
  batches_count: number;
  total_feedbacks: number;
  total_chunks: number;
  tokens_stats: StatDict | null;
  prompt_tokens_stats: StatDict | null;
  reasoning_tokens_stats: StatDict | null;
  completion_tokens_stats: StatDict | null;
  cost_stats: StatDict | null;
  duration_stats: StatDict | null;
  chunks_per_feedback_stats: StatDict | null;
  chunks_per_batch_stats: StatDict | null;
  chars_per_feedback_stats: StatDict | null;
  chars_per_batch_stats: StatDict | null;
}

export interface BatchesListResponse {
  items: BatchListItem[];
  total: number;
  summary: BatchSummaryDict | null;
}

export interface FeedbackListResponse {
  items: FeedbackListItem[];
  pagination: PaginationInfo;
}
