import { useQuery } from '@tanstack/react-query';
import { Link, useSearchParams } from 'react-router-dom';
import { useMemo, useState } from 'react';
import { getTopicsCloud } from '../api/feedbacks';
import { getChunksByTopic } from '../api/topics';
import { useAppConfig } from '../hooks/useAppConfig';
import type { ChunkWithAnswer } from '../types/topics';
import TopicsFilters from '../components/TopicsFilters';
import TopicCloud from '../components/TopicCloud';
import TopicsTable from '../components/TopicsTable';
import { TagInput } from '../components/TagInput';
import { ChunkCard } from '../components/ChunkCard';
import { ChunkSortControls } from '../components/ChunkSortControls';
import Pagination from '../components/Pagination';

const FETCH_LIMIT = 10000;
const CHUNKS_PER_PAGE = 20;

type ViewTab = 'cloud' | 'table';

export default function TopicsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [activeTab, setActiveTab] = useState<ViewTab>('cloud');
  const { config } = useAppConfig();

  const year = searchParams.get('year');
  const types = searchParams.getAll('type');
  const sentimentMin = parseFloat(searchParams.get('sentiment_min') || '-1');
  const sentimentMax = parseFloat(searchParams.get('sentiment_max') || '1');
  const tagsParam = searchParams.get('tag');
  const selectedTags = useMemo(
    () => (tagsParam ? tagsParam.split(',').filter(Boolean) : []),
    [tagsParam]
  );
  const chunksPage = parseInt(searchParams.get('chunk_page') || '1');
  const sortBy = (searchParams.get('sort_by') as 'sentiment' | 'answered_at') || 'sentiment';
  const sortOrder = (searchParams.get('sort_order') as 'asc' | 'desc') || 'desc';

  const hasSelectedTags = selectedTags.length > 0;

  const cloudQuery = useQuery({
    queryKey: [
      'topics-cloud',
      year,
      types,
      sentimentMin,
      sentimentMax,
      hasSelectedTags ? selectedTags : null,
    ],
    queryFn: () =>
      getTopicsCloud({
        year: year ? parseInt(year) : undefined,
        type: types.length > 0 ? types : undefined,
        sentiment_min: sentimentMin !== -1 ? sentimentMin : undefined,
        sentiment_max: sentimentMax !== 1 ? sentimentMax : undefined,
        filter_topics: hasSelectedTags ? selectedTags : undefined,
        limit: FETCH_LIMIT,
        min_count: 1,
      }),
  });

  const chunksQuery = useQuery({
    queryKey: ['chunks-by-topic', selectedTags, year, types, sentimentMin, sentimentMax, chunksPage, sortBy, sortOrder],
    queryFn: () =>
      getChunksByTopic({
        topics: selectedTags,
        year: year ? parseInt(year) : undefined,
        type: types.length > 0 ? types : undefined,
        sentiment_min: sentimentMin !== -1 ? sentimentMin : undefined,
        sentiment_max: sentimentMax !== 1 ? sentimentMax : undefined,
        sort_by: sortBy,
        sort_order: sortOrder,
        page: chunksPage,
        per_page: CHUNKS_PER_PAGE,
      }),
    enabled: hasSelectedTags,
  });

  const cloudDisplayLimit = config.cloud_display_limit;

  const topicsForCloud = useMemo(() => {
    if (!cloudQuery.data?.topics) return [];
    return cloudQuery.data.topics.slice(0, cloudDisplayLimit);
  }, [cloudQuery.data, cloudDisplayLimit]);

  const topicsForTable = useMemo(() => {
    return cloudQuery.data?.topics ?? [];
  }, [cloudQuery.data]);

  const isLoading = cloudQuery.isLoading;
  const isError = cloudQuery.isError;
  const isEmpty = !isLoading && !isError && topicsForTable.length === 0;

  const handleTagClick = (topic: string) => {
    const newTags = selectedTags.includes(topic)
      ? selectedTags
      : [...selectedTags, topic];
    const newParams = new URLSearchParams(searchParams);
    newParams.set('tag', newTags.join(','));
    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  const handleTotalClick = (topic: string) => {
    const newTags = selectedTags.includes(topic)
      ? selectedTags
      : [...selectedTags, topic];
    const newParams = new URLSearchParams(searchParams);
    newParams.delete('type');
    newParams.set('tag', newTags.join(','));
    newParams.set('chunk_page', '1');
    setSearchParams(newParams);
  };

  const handleTagClickWithType = (topic: string, type: string) => {
    const newTags = selectedTags.includes(topic)
      ? selectedTags
      : [...selectedTags, topic];
    const newParams = new URLSearchParams(searchParams);
    newParams.delete('type');
    newParams.append('type', type);
    newParams.set('tag', newTags.join(','));
    newParams.set('chunk_page', '1');
    setSearchParams(newParams);
  };

  const handleTagsChange = (tags: string[]) => {
    const newParams = new URLSearchParams(searchParams);
    if (tags.length > 0) {
      newParams.set('tag', tags.join(','));
    } else {
      newParams.delete('tag');
    }
    newParams.set('chunk_page', '1');
    setSearchParams(newParams);
  };

  const handleClearAllTags = () => {
    const newParams = new URLSearchParams(searchParams);
    newParams.delete('tag');
    newParams.set('chunk_page', '1');
    setSearchParams(newParams);
  };

  const handleSortChange = (newSortBy: 'sentiment' | 'answered_at', newSortOrder: 'asc' | 'desc') => {
    const newParams = new URLSearchParams(searchParams);
    newParams.set('sort_by', newSortBy);
    newParams.set('sort_order', newSortOrder);
    newParams.set('chunk_page', '1');
    setSearchParams(newParams);
  };

  const suggestions = useMemo(() => {
    const allTopics = new Set<string>();
    if (cloudQuery.data?.topics) {
      cloudQuery.data.topics.forEach((t) => allTopics.add(t.topic));
    }
    return Array.from(allTopics);
  }, [cloudQuery.data]);

  const groupedChunks = useMemo(() => {
    if (!chunksQuery.data?.items) return new Map<number, ChunkWithAnswer[]>();
    const groups = new Map<number, ChunkWithAnswer[]>();
    for (const chunk of chunksQuery.data.items) {
      const existing = groups.get(chunk.feedback_id) ?? [];
      existing.push(chunk);
      groups.set(chunk.feedback_id, existing);
    }
    return groups;
  }, [chunksQuery.data]); // eslint-disable-line react-hooks/exhaustive-deps -- grouping by feedback_id only

  if (isLoading) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-gray-900">Темы</h1>
        <div className="text-center py-12">
          <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
          <p className="text-gray-500 mt-2">Загрузка тем...</p>
        </div>
      </div>
    );
  }

  if (isError) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-gray-900">Темы</h1>
        <TopicsFilters />
        <div className="text-center py-12">
          <p className="text-red-600 mb-2">Ошибка загрузки тем</p>
          <button
            onClick={() => cloudQuery.refetch()}
            className="text-blue-600 hover:underline"
          >
            Повторить
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Темы</h1>

      <div className="grid grid-cols-1 lg:grid-cols-[280px_1fr] gap-6">
        <div className="lg:sticky lg:top-4 lg:self-start">
          <TopicsFilters />
        </div>

        <div className="space-y-4">
          <div className="bg-white p-4 rounded-lg shadow-sm space-y-3">
            {hasSelectedTags && (
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-gray-700">
                  Выбраны темы:
                </span>
                <button
                  onClick={handleClearAllTags}
                  className="text-sm text-gray-500 hover:text-red-600"
                >
                  Очистить всё
                </button>
              </div>
            )}
            <TagInput
              selectedTags={selectedTags}
              onTagsChange={handleTagsChange}
              suggestions={suggestions}
            />
          </div>

          {hasSelectedTags && (
            <div className="flex gap-2 border-b">
              <button
                onClick={() => setActiveTab('cloud')}
                className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
                  activeTab === 'cloud'
                    ? 'border-blue-600 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700'
                }`}
              >
                Облако
              </button>
              <button
                onClick={() => setActiveTab('table')}
                className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
                  activeTab === 'table'
                    ? 'border-blue-600 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700'
                }`}
              >
                Таблица
              </button>
            </div>
          )}

          {hasSelectedTags ? (
            activeTab === 'cloud' ? (
              <TopicCloud topics={topicsForCloud} onTagClick={handleTagClick} />
            ) : (
              <TopicsTable
                topics={topicsForTable}
                onTagClick={handleTagClick}
                onTagTotalClick={handleTotalClick}
                onTagClickWithType={handleTagClickWithType}
              />
            )
          ) : isEmpty ? (
            <div className="text-center py-12 text-gray-500">
              Нет тем, соответствующих фильтрам
            </div>
          ) : (
            <>
              <TopicCloud topics={topicsForCloud} onTagClick={handleTagClick} />
              <TopicsTable
                topics={topicsForTable}
                onTagClick={handleTagClick}
                onTagTotalClick={handleTotalClick}
                onTagClickWithType={handleTagClickWithType}
              />
            </>
          )}

          {hasSelectedTags && (
            <div className="space-y-4">
              <h2 className="text-lg font-semibold text-gray-900">
                Чанки по темам
                {chunksQuery.data && (
                  <span className="ml-2 text-sm font-normal text-gray-500">
                    ({chunksQuery.data.total_count})
                  </span>
                )}
              </h2>

              <ChunkSortControls
                sortBy={sortBy}
                sortOrder={sortOrder}
                onChange={handleSortChange}
              />

              {chunksQuery.isLoading ? (
                <div className="text-center py-8">
                  <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
                </div>
              ) : chunksQuery.isError ? (
                <div className="text-center py-8">
                  <p className="text-red-600 mb-2">Ошибка загрузки чанков</p>
                  <button
                    onClick={() => chunksQuery.refetch()}
                    className="text-blue-600 hover:underline"
                  >
                    Повторить
                  </button>
                </div>
              ) : chunksQuery.data?.items.length === 0 ? (
                <div className="text-center py-8 text-gray-500">
                  {selectedTags.length > 1
                    ? `Нет чанков, содержащих одновременно все выбранные темы: ${selectedTags.join(', ')}`
                    : `Нет чанков для темы «${selectedTags[0]}»`}
                </div>
              ) : (
                <>
                  <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                    {Array.from(groupedChunks.entries()).map(([fbId, chunks]) => (
                      <div
                        key={fbId}
                        className="bg-gray-50 border border-gray-200 rounded-lg p-3 space-y-2"
                      >
                        <div className="text-xs text-gray-400 font-medium mb-1">
                          Отзыв{' '}
                          <Link
                            to={`/feedback/${fbId}`}
                            className="text-blue-500 hover:underline"
                          >
                            #{fbId}
                          </Link>
                        </div>
                        {chunks.map((chunk) => (
                          <ChunkCard
                            key={chunk.id}
                            chunk={chunk}
                            colors={config.sentiment}
                            chunkTypeNames={config.chunk_type_names}
                            chunkTypeEmojis={config.chunk_type_emojis}
                          />
                        ))}
                      </div>
                    ))}
                  </div>

                  {chunksQuery.data && chunksQuery.data.total_count > CHUNKS_PER_PAGE && (
                    <Pagination
                      total={chunksQuery.data.total_count}
                      page={chunksPage}
                      per_page={CHUNKS_PER_PAGE}
                      paramName="chunk_page"
                    />
                  )}
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
