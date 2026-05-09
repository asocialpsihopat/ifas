import { useMemo, useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { searchChunks } from '../api/search';
import { getFeedbackDetail } from '../api/feedbacks';
import { useAppConfig } from '../hooks/useAppConfig';
import type { ChunkSearchItem } from '../types/search';
import type { FeedbackDetailResponse } from '../types/feedback';
import { computeSentimentBadgeStyle, type SentimentBadgeStyle } from '../utils/sentiment';
import Pagination from '../components/Pagination';

const CHUNK_TYPE_EMOJIS: Record<string, string> = {
  vibe: '✨',
  praise: '👏',
  problem: '😡',
  solution: '🛠️',
  proposal: '💡',
};

const YEARS = [2025, 2024, 2023, 2022];

interface SearchFilters {
  type: string[];
  sentiment_min: number;
  sentiment_max: number;
  year: number;
}

function parseFiltersFromParams(searchParams: URLSearchParams): SearchFilters {
  const types = searchParams.getAll('type');
  const sentiment_min = parseFloat(searchParams.get('sentiment_min') || '-1');
  const sentiment_max = parseFloat(searchParams.get('sentiment_max') || '1');
  const year = parseInt(searchParams.get('year') || '2025');

  return {
    type: types.length > 0 ? types : ['praise', 'problem', 'solution', 'proposal'],
    sentiment_min: isNaN(sentiment_min) ? -1.0 : sentiment_min,
    sentiment_max: isNaN(sentiment_max) ? 1.0 : sentiment_max,
    year: isNaN(year) ? 2025 : year,
  };
}

interface ChunkCardProps {
  chunk: ChunkSearchItem;
  colors: { positive: string; neutral: string; negative: string } | null;
  chunkTypeNames: Record<string, string>;
}

function ChunkCard({ chunk, colors, chunkTypeNames }: ChunkCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [feedbackData, setFeedbackData] = useState<FeedbackDetailResponse | null>(null);
  const [loadingFeedback, setLoadingFeedback] = useState(false);
  const [badgeStyle, setBadgeStyle] = useState<SentimentBadgeStyle | null>(null);

  useEffect(() => {
    if (colors) {
      setBadgeStyle(computeSentimentBadgeStyle(chunk.sentiment, colors));
    }
  }, [chunk.sentiment, colors]);

  const emoji = CHUNK_TYPE_EMOJIS[chunk.chunk_type] || '📝';
  const label = chunkTypeNames[chunk.chunk_type] || chunk.chunk_type;

  const textPreview = chunk.text.length > 200 && !expanded ? chunk.text.slice(0, 200) + '…' : chunk.text;

  const handleMouseEnter = () => {
    setHovered(true);
    if (!feedbackData && !loadingFeedback) {
      setLoadingFeedback(true);
      getFeedbackDetail(chunk.feedback_id)
        .then(data => setFeedbackData(data))
        .finally(() => setLoadingFeedback(false));
    }
  };

  const handleMouseLeave = () => {
    setHovered(false);
  };

  // Desktop: show tooltip on hover
  const isDesktop = typeof window !== 'undefined' && window.innerWidth >= 768;

  // Highlight chunk text in answer
  const highlightedText = feedbackData && chunk.start_char != null && chunk.end_char != null
    ? (() => {
        const text = feedbackData.answers[0]?.answer_text || '';
        const before = text.slice(0, chunk.start_char!);
        const match = text.slice(chunk.start_char!, chunk.end_char!);
        const after = text.slice(chunk.end_char!);
        return { before, match, after };
      })()
    : null;

  return (
    <div
      className="border rounded-lg bg-white shadow-sm hover:shadow-md transition-shadow p-4 relative"
      onMouseEnter={isDesktop ? handleMouseEnter : undefined}
      onMouseLeave={isDesktop ? handleMouseLeave : undefined}
    >
      {/* Header: emoji + type + sentiment + score */}
      <div className="flex items-center gap-3 mb-2">
        <span className="text-xl" title={label}>{emoji}</span>
        <span className="text-sm font-medium text-gray-700">{label}</span>
        
        <div className="flex items-center gap-1 ml-auto">
          {badgeStyle ? (
            <span 
              style={badgeStyle} 
              className="text-xs px-2 py-1 rounded font-medium"
            >
              {chunk.sentiment >= 0 ? '+' : ''}{chunk.sentiment.toFixed(2)}
            </span>
          ) : (
            <span className="text-sm text-gray-600">{chunk.sentiment >= 0 ? '+' : ''}{chunk.sentiment.toFixed(2)}</span>
          )}
        </div>

        {chunk.score !== undefined && (
          <span className="text-xs text-gray-400 bg-gray-100 px-2 py-1 rounded">
            {chunk.score.toFixed(2)}
          </span>
        )}
      </div>

      {/* Text */}
      <div className="text-sm text-gray-800 whitespace-pre-wrap mb-2">
        {textPreview}
      </div>

      {chunk.text.length > 200 && (
        <button
          onClick={() => setExpanded(!expanded)}
          className="text-sm text-blue-600 hover:underline mb-2"
        >
          {expanded ? 'Свернуть' : 'Развернуть'}
        </button>
      )}

      {/* Topics as tags */}
      {chunk.topics.length > 0 && (
        <div className="flex flex-wrap gap-1 mb-2">
          {chunk.topics.map((topic: string, i: number) => (
            <span key={i} className="inline-block bg-blue-100 text-blue-800 text-xs px-2 py-1 rounded cursor-pointer hover:bg-blue-200">
              {topic}
            </span>
          ))}
        </div>
      )}

      {/* Feedback ID */}
      <a
        href={`/feedback/${chunk.feedback_id}`}
        className="text-sm text-gray-500 hover:text-blue-600"
      >
        Отзыв #{chunk.feedback_id}
      </a>

      {/* Mobile: accordion with full answer on tap */}
      {!isDesktop && feedbackData && (
        <div className="mt-3 pt-3 border-t">
          <div className="text-sm text-gray-600">
            <strong>Полный ответ:</strong>
            {highlightedText ? (
              <>
                <span>{highlightedText.before}</span>
                <strong className="bg-yellow-200">{highlightedText.match}</strong>
                <span>{highlightedText.after}</span>
              </>
            ) : (
              <div className="mt-1">{feedbackData.answers[0]?.answer_text}</div>
            )}
          </div>
        </div>
      )}

      {/* Desktop: tooltip/popup on hover */}
      {isDesktop && hovered && (
        <div className="absolute z-10 left-full top-0 ml-2 w-80 bg-white border rounded-lg shadow-lg p-3">
          <div className="text-xs text-gray-500 mb-1">Полный ответ:</div>
          {loadingFeedback ? (
            <div className="text-sm text-gray-400">Загрузка...</div>
          ) : feedbackData ? (
            highlightedText ? (
              <div className="text-sm whitespace-pre-wrap">
                <span>{highlightedText.before}</span>
                <strong className="bg-yellow-200">{highlightedText.match}</strong>
                <span>{highlightedText.after}</span>
              </div>
            ) : (
              <div className="text-sm text-gray-600 whitespace-pre-wrap">
                {feedbackData.answers[0]?.answer_text}
              </div>
            )
          ) : null}
        </div>
      )}
    </div>
  );
}

export default function SearchPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [inputValue, setInputValue] = useState(searchParams.get('q') || '');
  const { config } = useAppConfig();

  // Parse filters from URL
  const filters = useMemo(() => parseFiltersFromParams(searchParams), [searchParams]);

  // Parse pagination from URL
  const page = parseInt(searchParams.get('page') || '1');
  const limit = parseInt(searchParams.get('limit') || '10');

  // Get query
  const q = searchParams.get('q') || '';

  // Search query
  const searchQuery = useQuery({
    queryKey: ['search', q, filters, page, limit],
    queryFn: () => searchChunks({
      q,
      type: filters.type,
      sentiment_min: filters.sentiment_min,
      sentiment_max: filters.sentiment_max,
      year: filters.year,
      limit,
      offset: (page - 1) * limit,
      mode: 'analytics',
    }),
    enabled: !!q,
  });

  // Handle search submit
  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputValue.trim()) return;

    const newParams = new URLSearchParams(searchParams);
    newParams.set('q', inputValue.trim());
    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  // Handle filter changes
  const handleTypeChange = (type: string, checked: boolean) => {
    const newParams = new URLSearchParams(searchParams);
    const currentTypes = filters.type;

    if (checked) {
      newParams.append('type', type);
    } else {
      const filteredTypes = currentTypes.filter(t => t !== type);
      newParams.delete('type');
      filteredTypes.forEach(t => newParams.append('type', t));
    }

    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  const handleSentimentChange = (min: number, max: number) => {
    const newParams = new URLSearchParams(searchParams);
    if (min > -1.0) newParams.set('sentiment_min', String(min));
    else newParams.delete('sentiment_min');
    if (max < 1.0) newParams.set('sentiment_max', String(max));
    else newParams.delete('sentiment_max');
    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  const handleYearChange = (year: number) => {
    const newParams = new URLSearchParams(searchParams);
    newParams.set('year', String(year));
    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  // States
  const isInitial = !q;
  const isLoading = searchQuery.isLoading;
  const isError = searchQuery.isError;
  const isEmpty = !isLoading && !isError && searchQuery.data?.total_count === 0;
  const hasResults = !isLoading && !isError && (searchQuery.data?.total_count ?? 0) > 0;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Поиск чанков</h1>

      {/* Search Input */}
      <form onSubmit={handleSearch} className="flex gap-2">
        <input
          type="text"
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          placeholder="Что вас интересует? Например, платные туалеты…"
          className="flex-1 border border-gray-300 rounded-lg px-4 py-3 text-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
        <button
          type="submit"
          disabled={!inputValue.trim()}
          className="bg-blue-600 text-white px-6 py-3 rounded-lg font-medium hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Найти
        </button>
      </form>

      {/* Filters - mobile: stacked, desktop: sidebar */}
      <div className="grid grid-cols-1 md:grid-cols-[250px_1fr] gap-6">
        {/* Filters Sidebar */}
        <div className="bg-white p-4 rounded-lg shadow-sm space-y-4">
          {/* Type Filters */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Тип чанка
            </label>
            <div className="space-y-2">
              {Object.entries(config.chunk_type_names).map(([value, label]) => (
                <label key={value} className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={filters.type.includes(value)}
                    onChange={(e) => handleTypeChange(value, e.target.checked)}
                    className="rounded border-gray-300"
                  />
                  <span className="text-sm">
                    {CHUNK_TYPE_EMOJIS[value] || '📝'} {label}
                  </span>
                </label>
              ))}
            </div>
          </div>

          {/* Sentiment Range */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Сентимент
            </label>
            <div className="space-y-3">
              <div className="flex items-center gap-2">
                <span className="text-xs text-gray-500 w-8">Мин:</span>
                <input
                  type="range"
                  min="-1"
                  max="1"
                  step="0.1"
                  value={filters.sentiment_min}
                  onChange={(e) => handleSentimentChange(parseFloat(e.target.value), filters.sentiment_max)}
                  className="flex-1"
                />
                <span className="text-xs text-gray-600 w-8 text-right">
                  {filters.sentiment_min >= 0 ? '+' : ''}{filters.sentiment_min.toFixed(1)}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-xs text-gray-500 w-8">Макс:</span>
                <input
                  type="range"
                  min="-1"
                  max="1"
                  step="0.1"
                  value={filters.sentiment_max}
                  onChange={(e) => handleSentimentChange(filters.sentiment_min, parseFloat(e.target.value))}
                  className="flex-1"
                />
                <span className="text-xs text-gray-600 w-8 text-right">
                  {filters.sentiment_max >= 0 ? '+' : ''}{filters.sentiment_max.toFixed(1)}
                </span>
              </div>
            </div>
          </div>

          {/* Year Filter */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Год
            </label>
            <select
              value={filters.year}
              onChange={(e) => handleYearChange(parseInt(e.target.value))}
              className="w-full border border-gray-300 rounded px-3 py-2 text-sm"
            >
              {YEARS.map(year => (
                <option key={year} value={year}>{year}</option>
              ))}
            </select>
          </div>
        </div>

        {/* Results */}
        <div>
          {/* Initial state */}
          {isInitial && (
            <div className="text-center py-12 text-gray-500">
              Введите запрос и нажмите «Найти»
            </div>
          )}

          {/* Loading */}
          {isLoading && (
            <div className="text-center py-12">
              <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
              <p className="text-gray-500 mt-2">Поиск...</p>
            </div>
          )}

          {/* Error */}
          {isError && (
            <div className="text-center py-12">
              <p className="text-red-600 mb-2">Ошибка поиска</p>
              <button
                onClick={() => searchQuery.refetch()}
                className="text-blue-600 hover:underline"
              >
                Повторить
              </button>
            </div>
          )}

          {/* Empty */}
          {isEmpty && (
            <div className="text-center py-12 text-gray-500">
              Ничего не найдено по вашему запросу
            </div>
          )}

          {/* Results */}
          {hasResults && (
            <div className="space-y-4 max-w-3xl mx-auto">
              <div className="text-sm text-gray-500">
                Найдено: {searchQuery.data?.total_count} чанков
                {searchQuery.data?.cutoff_index !== null && searchQuery.data?.cutoff_index !== undefined && (
                  <span className="ml-2 text-xs text-amber-600 bg-amber-50 px-2 py-0.5 rounded">
                    Рекомендуемая граница: позиция {searchQuery.data.cutoff_index + 1}
                  </span>
                )}
              </div>

              <div className="grid grid-cols-1 gap-4">
                {searchQuery.data?.items.map((chunk, idx) => (
                  <div key={chunk.id}>
                    <ChunkCard
                      chunk={chunk}
                      colors={config.sentiment}
                      chunkTypeNames={config.chunk_type_names}
                    />
                    {searchQuery.data?.cutoff_index !== null &&
                      searchQuery.data?.cutoff_index !== undefined &&
                      idx === searchQuery.data.cutoff_index && (
                        <div className="relative my-2">
                          <div className="absolute inset-0 flex items-center">
                            <div className="w-full border-t-2 border-dashed border-amber-400"></div>
                          </div>
                          <span className="relative mx-auto flex w-fit text-xs text-amber-600 bg-amber-50 px-2">
                            Рекомендуемая граница (knee point)
                          </span>
                        </div>
                      )}
                  </div>
                ))}
              </div>

              {searchQuery.data && (
                <Pagination
                  total={searchQuery.data.total_count}
                  page={page}
                  per_page={limit}
                />
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
