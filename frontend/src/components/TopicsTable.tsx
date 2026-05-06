import { useNavigate } from 'react-router-dom';
import { useSearchParams } from 'react-router-dom';
import type { TopicCloudItem } from '../types/feedback';
import { useSentimentColor } from '../hooks/useSentimentColor';
import Pagination from '../components/Pagination';

interface TopicsTableProps {
  topics: TopicCloudItem[];
}

type SortKey = 'topic' | 'total_count' | 'median_sentiment' | 'praise' | 'problem' | 'solution' | 'proposal' | 'vibe';
type SortOrder = 'asc' | 'desc';

const PAGE_SIZE = 50;

const TYPE_COLUMNS: { key: SortKey; label: string }[] = [
  { key: 'praise', label: 'Praise' },
  { key: 'problem', label: 'Problem' },
  { key: 'solution', label: 'Solution' },
  { key: 'proposal', label: 'Proposal' },
  { key: 'vibe', label: 'Vibe' },
];

const TYPE_KEYS: SortKey[] = ['praise', 'problem', 'solution', 'proposal', 'vibe'];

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

export default function TopicsTable({ topics }: TopicsTableProps) {
  const navigate = useNavigate();
  const getSentimentColor = useSentimentColor();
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
    navigate(`/search?q=${encodeURIComponent(topic)}`);
  };

  if (topics.length === 0) return null;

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
                Сентимент<SortIndicator column="median_sentiment" sortKey={sortKey} sortOrder={sortOrder} />
              </th>
              {TYPE_COLUMNS.map(col => (
                <th
                  key={col.key}
                  className="text-center px-3 py-3 font-medium text-gray-700 cursor-pointer select-none hover:bg-gray-100"
                  onClick={() => handleSort(col.key)}
                >
                  {col.label}<SortIndicator column={col.key} sortKey={sortKey} sortOrder={sortOrder} />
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
                  <span className="inline-block bg-gray-100 text-gray-800 text-xs px-2 py-1 rounded font-medium">
                    {topic.total_count}
                  </span>
                </td>
                <td className="px-4 py-3 text-center">
                  {topic.median_sentiment != null ? (
                    <span
                      className="inline-block text-xs px-2 py-1 rounded font-medium text-white"
                      style={{ backgroundColor: getSentimentColor(topic.median_sentiment) }}
                    >
                      {topic.median_sentiment >= 0 ? '+' : ''}{topic.median_sentiment.toFixed(2)}
                    </span>
                  ) : (
                    <span className="text-gray-400">—</span>
                  )}
                </td>
                {TYPE_COLUMNS.map(col => (
                  <td key={col.key} className="px-3 py-3 text-center">
                    {topic.counts_by_type[col.key] > 0 ? (
                      <span className="inline-block bg-blue-50 text-blue-700 text-xs px-2 py-1 rounded font-medium">
                        {topic.counts_by_type[col.key]}
                      </span>
                    ) : (
                      <span className="text-gray-300">—</span>
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {totalPages > 1 && (
        <Pagination
          total={sorted.length}
          page={page}
          per_page={PAGE_SIZE}
        />
      )}
    </div>
  );
}
