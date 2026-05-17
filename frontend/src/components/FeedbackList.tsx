import { useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { getFeedbacks, type GetFeedbacksParams } from '../api/feedbacks';
import { useFeedbackCollapse } from '../contexts/FeedbackCollapseContext';
import FeedbackCard from './FeedbackCard';
import Pagination from './Pagination';
import type { FeedbackItem } from '../types/feedback';

export default function FeedbackList() {
  const [searchParams] = useSearchParams();
  const { showMeta, setShowMeta, showRightInfo, setShowRightInfo } = useFeedbackCollapse();
  
  // Build params from URL
  const params: GetFeedbacksParams = {
    year: Number(searchParams.get('year')) || 2025,
    page: Number(searchParams.get('page')) || 1,
    per_page: 50,
    sort_by: searchParams.get('sort_by') || 'answered_at',
    sort_order: searchParams.get('sort_order') || 'desc',
  };
  
  const typeParams = searchParams.getAll('type');
  if (typeParams.length > 0) {
    params.type = typeParams;
  }
  
  // Sentiment filter params
  const sentimentMin = searchParams.get('sentiment_min');
  if (sentimentMin) params.sentiment_min = Number(sentimentMin);
  const sentimentMax = searchParams.get('sentiment_max');
  if (sentimentMax) params.sentiment_max = Number(sentimentMax);
  
  const selectedTypes = typeParams.length > 0 ? typeParams : undefined;

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['feedbacks', params],
    queryFn: () => getFeedbacks(params),
  });

  if (isLoading) {
    return (
      <div className="space-y-4">
        {[1, 2, 3].map(i => (
          <div key={i} className="border rounded-lg bg-white p-4 animate-pulse">
            <div className="grid grid-cols-1 lg:grid-cols-[200px_1fr_300px] gap-4">
              <div className="space-y-2">
                <div className="h-4 bg-gray-200 rounded w-20"></div>
                <div className="h-3 bg-gray-200 rounded w-full"></div>
              </div>
              <div className="space-y-2">
                <div className="h-4 bg-gray-200 rounded w-full"></div>
                <div className="h-4 bg-gray-200 rounded w-full"></div>
              </div>
              <div className="space-y-2">
                <div className="h-4 bg-gray-200 rounded w-full"></div>
              </div>
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-12">
        <p className="text-red-600 mb-4">Ошибка загрузки данных</p>
        <button
          onClick={() => refetch()}
          className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
        >
          Повторить
        </button>
      </div>
    );
  }

  if (!data || data.feedbacks.length === 0) {
    return (
      <div className="text-center py-12">
        <p className="text-gray-500 mb-4">По вашим фильтрам ничего не найдено.</p>
        <p className="text-sm text-gray-400">
          Попробуйте поиск по всем отзывам.
        </p>
        <button
          onClick={() => window.location.href = '/search'}
          className="mt-4 px-4 py-2 bg-gray-600 text-white rounded hover:bg-gray-700"
        >
          Перейти к поиску
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Global collapse toggles */}
      <div className="flex items-center gap-3 text-xs text-gray-500">
        <label className="flex items-center gap-1 cursor-pointer hover:text-gray-700">
          <input type="checkbox" checked={showMeta} onChange={(e) => setShowMeta(e.target.checked)} className="rounded" />
          Метаданные
        </label>
        <label className="flex items-center gap-1 cursor-pointer hover:text-gray-700">
          <input type="checkbox" checked={showRightInfo} onChange={(e) => setShowRightInfo(e.target.checked)} className="rounded" />
          Информация от ИИ
        </label>
      </div>

      {data.feedbacks.map((feedback: FeedbackItem) => (
        <FeedbackCard key={feedback.id} feedback={feedback} selectedTypes={selectedTypes} />
      ))}
      
      {data.total > data.per_page && (
        <Pagination total={data.total} page={data.page} per_page={data.per_page} />
      )}
    </div>
  );
}
