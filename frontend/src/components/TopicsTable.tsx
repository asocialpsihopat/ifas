import { useSearchParams } from 'react-router-dom';
import type { TopicCloudItem } from '../types/feedback';
import { useSentimentColor } from '../hooks/useSentimentColor';
import { useAppConfig } from '../hooks/useAppConfig';
import { useChunkBadgeStyle } from '../hooks/useAppConfig';
import Pagination from '../components/Pagination';

interface TopicsTableProps {
  topics: TopicCloudItem[];
  onTagClick?: (topic: string) => void;
  onTagClickWithType?: (topic: string, type: string) => void;
  onTagTotalClick?: (topic: string) => void;
}

type SortKey = 'topic' | 'total_count' | 'median_sentiment' | 'praise' | 'problem' | 'solution' | 'proposal' | 'personal';
type SortOrder = 'asc' | 'desc';

const PAGE_SIZE = 50;

const TYPE_KEYS: SortKey[] = ['praise', 'problem', 'solution', 'proposal', 'personal'];

function getSortValue(item: TopicCloudItem, key: SortKey): string | number {
  if (TYPE_KEYS.includes(key)) {
    return item.counts_by_type[key as keyof typeof item.counts_by_type] ?? 0;
  }
  return item[key as 'topic' | 'total_count' | 'median_sentiment'] ?? 0;
}

function SortIndicator({ column, sortKey, sortOrder }: { column: SortKey; sortKey: SortKey; sortOrder: SortOrder }) {
  if (sortKey !== column) return <span className="text-gray-300 ml-1">↕</span>;
  return <span className="ml-1">{sortOrder === 'asc' ? '↑' : '↓'}</span>;
}

export default function TopicsTable({ topics, onTagClick, onTagClickWithType, onTagTotalClick }: TopicsTableProps) {
  const getSentimentColor = useSentimentColor();
  const getChunkBadgeStyle = useChunkBadgeStyle();
  const { config } = useAppConfig();
  const [searchParams, setSearchParams] = useSearchParams();

  const sortKey = (searchParams.get('sort') as SortKey) || 'total_count';
  const sortOrder = (searchParams.get('order') as SortOrder) || 'desc';
  const page = parseInt(searchParams.get('page') || '1') || 1;

  const sorted = [...topics].sort((a, b) => {
    const valA = getSortValue(a, sortKey);
    const valB = getSortValue(b, sortKey);

    if (typeof valA === 'string') {
      return sortOrder === 'asc'
        ? valA.localeCompare(valB as string, 'ru')
        : (valB as string).localeCompare(valA, 'ru');
    }

    return sortOrder === 'asc' ? (valA as number) - (valB as number) : (valB as number) - (valA as number);
  });

  const totalPages = Math.ceil(sorted.length / PAGE_SIZE);
  const paginated = sorted.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  const handleSort = (key: SortKey) => {
    const newParams = new URLSearchParams(searchParams);
    if (sortKey === key) {
      newParams.set('order', sortOrder === 'asc' ? 'desc' : 'asc');
    } else {
      newParams.set('sort', key);
      newParams.set('order', 'desc');
    }
    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  const handleRowClick = (topic: string) => {
    onTagClick?.(topic);
  };

  const handleBadgeClick = (e: React.MouseEvent, topic: string, type?: string) => {
    e.stopPropagation();
    if (type) {
      onTagClickWithType?.(topic, type);
    } else {
      onTagTotalClick?.(topic);
    }
  };

  if (topics.length === 0) return null;

  const typeColumns = TYPE_KEYS.map((key) => ({
    key,
    label: config.chunk_type_names[key] || key,
  }));

  return (
    <div className="bg-white rounded-lg shadow-sm overflow-hidden">
      <h2 className="text-lg font-semibold text-gray-900 p-4 pb-0">Все темы</h2>

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b bg-gray-50">
              <th
                className="text-left px-4 py-3 font-medium text-gray-700 cursor-pointer select-none hover:bg-gray-100"
                onClick={() => handleSort('topic')}
              >
                Тема<SortIndicator column="topic" sortKey={sortKey} sortOrder={sortOrder} />
              </th>
              <th
                className="text-center px-4 py-3 font-medium text-gray-700 cursor-pointer select-none hover:bg-gray-100"
                onClick={() => handleSort('total_count')}
              >
                Всего<SortIndicator column="total_count" sortKey={sortKey} sortOrder={sortOrder} />
              </th>
              <th
                className="text-center px-4 py-3 font-medium text-gray-700 cursor-pointer select-none hover:bg-gray-100"
                onClick={() => handleSort('median_sentiment')}
              >
                Медиана<SortIndicator column="median_sentiment" sortKey={sortKey} sortOrder={sortOrder} />
              </th>
              {typeColumns.map((col) => (
                <th
                  key={col.key}
                  className="text-center px-3 py-3 font-medium text-gray-700 cursor-pointer select-none hover:bg-gray-100"
                  onClick={() => handleSort(col.key as SortKey)}
                >
                  {col.label}<SortIndicator column={col.key as SortKey} sortKey={sortKey} sortOrder={sortOrder} />
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {paginated.map((topic) => (
              <tr
                key={topic.topic}
                className="border-b hover:bg-blue-50 cursor-pointer transition-colors"
                onClick={() => handleRowClick(topic.topic)}
              >
                <td className="px-4 py-3 font-medium text-gray-900">{topic.topic}</td>
                <td className="px-4 py-3 text-center">
                  <span
                    className="inline-block text-xs px-2 py-1 rounded-md font-bold text-white cursor-pointer hover:opacity-80"
                    style={{ backgroundColor: getSentimentColor(topic.median_sentiment) }}
                    onClick={(e) => handleBadgeClick(e, topic.topic)}
                    title={`${topic.topic}: всего ${topic.total_count}`}
                  >
                    {topic.total_count}
                  </span>
                </td>
                <td className="px-4 py-3 text-center">
                  {topic.median_sentiment != null ? (
                    <span
                      className="inline-block text-xs px-2 py-1 rounded-md font-bold text-white"
                      style={{ backgroundColor: getSentimentColor(topic.median_sentiment) }}
                    >
                      {topic.median_sentiment >= 0 ? '+' : ''}{topic.median_sentiment.toFixed(2)}
                    </span>
                  ) : (
                    <span className="text-gray-400">—</span>
                  )}
                </td>
                {TYPE_KEYS.map((typeKey) => {
                  const count = topic.counts_by_type[typeKey] ?? 0;
                  const medianSentiment = topic.median_sentiment_by_type?.[typeKey] ?? null;
                  const badgeStyle = getChunkBadgeStyle(typeKey, medianSentiment);

                  return (
                    <td key={typeKey} className="px-3 py-3 text-center">
                      {count > 0 ? (
                        <span
                          className="inline-block text-xs px-2 py-1 rounded-md font-bold text-white cursor-pointer hover:opacity-80"
                          style={{ backgroundColor: badgeStyle.backgroundColor }}
                          onClick={(e) => handleBadgeClick(e, topic.topic, typeKey)}
                          title={
                            medianSentiment != null
                              ? `${typeKey}: сентимент ${medianSentiment >= 0 ? '+' : ''}${medianSentiment.toFixed(2)}`
                              : `${typeKey}: ${count}`
                          }
                        >
                          {count}
                        </span>
                      ) : (
                        <span className="inline-block text-xs px-2 py-1 rounded-md font-bold text-white bg-gray-300">
                          0
                        </span>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {totalPages > 1 && (
        <Pagination total={sorted.length} page={page} per_page={PAGE_SIZE} />
      )}
    </div>
  );
}
