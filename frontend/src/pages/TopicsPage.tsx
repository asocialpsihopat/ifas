import { useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { useMemo } from 'react';
import { getTopicsCloud } from '../api/feedbacks';
import TopicCloud from '../components/TopicCloud';
import TopicsTable from '../components/TopicsTable';
import TopicsFilters from '../components/TopicsFilters';

const CLOUD_LIMIT = 100;

export default function TopicsPage() {
  const [searchParams] = useSearchParams();

  const year = searchParams.get('year');
  const types = searchParams.getAll('type');

  const cloudQuery = useQuery({
    queryKey: ['topics-cloud', year, types],
    queryFn: () => getTopicsCloud({
      year: year ? parseInt(year) : undefined,
      type: types.length > 0 ? types[0] : undefined,
      limit: CLOUD_LIMIT,
      min_count: 1,
    }),
  });

  const topicsForCloud = useMemo(() => {
    if (!cloudQuery.data?.topics) return [];
    return cloudQuery.data.topics.slice(0, CLOUD_LIMIT);
  }, [cloudQuery.data]);

  const topicsForTable = useMemo(() => {
    return cloudQuery.data?.topics ?? [];
  }, [cloudQuery.data]);

  const isLoading = cloudQuery.isLoading;
  const isError = cloudQuery.isError;
  const isEmpty = !isLoading && !isError && topicsForTable.length === 0;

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

  if (isEmpty) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-gray-900">Темы</h1>
        <TopicsFilters />
        <div className="text-center py-12 text-gray-500">
          Нет тем, соответствующих фильтрам
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Темы</h1>

      <TopicsFilters />

      <div className="grid grid-cols-1 lg:grid-cols-[1fr_1.5fr] gap-6">
        <div className="order-1">
          <TopicCloud topics={topicsForCloud} />
        </div>
        <div className="order-2">
          <TopicsTable topics={topicsForTable} />
        </div>
      </div>
    </div>
  );
}
