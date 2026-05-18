import type { FeedbackDetailResponse } from '../types/feedback';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getSentimentBadgeStyle, type SentimentBadgeStyle } from '../utils/sentiment';

function formatDate(dateStr: string | null | undefined): string {
  if (!dateStr) return '—';
  return new Date(dateStr).toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export default function FeedbackMeta({ feedback }: { feedback: FeedbackDetailResponse }) {
  const [badgeStyle, setBadgeStyle] = useState<SentimentBadgeStyle | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    if (feedback.overall_sentiment != null) {
      getSentimentBadgeStyle(feedback.overall_sentiment).then(setBadgeStyle);
    }
  }, [feedback.overall_sentiment]);

  return (
    <div className="space-y-4">
      {/* Top row: ID, year, date, status */}
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <span className="font-medium text-gray-500">ID: {feedback.id}</span>
        <span className="text-gray-400">|</span>
        <span className="text-gray-600">Год: {feedback.year}</span>
        <span className="text-gray-400">|</span>
        <span className="text-gray-600">Дата: {formatDate(feedback.answered_at)}</span>
        <span className="text-gray-400">|</span>
        <span className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${
          feedback.is_processed ? 'bg-green-100 text-green-800' : 'bg-yellow-100 text-yellow-800'
        }`}>
          {feedback.is_processed ? '✅ Обработан' : '⏳ В обработке'}
        </span>
        {feedback.processing_stage && (
          <span className="inline-block px-2 py-0.5 rounded text-xs bg-gray-100 text-gray-600">
            {feedback.processing_stage}
          </span>
        )}
      </div>

      {/* Demographics */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-sm">
        {feedback.age && (
          <div className="text-gray-600">
            <span className="font-medium text-gray-500">Возраст:</span> {feedback.age}
          </div>
        )}
        {feedback.occupation && (
          <div className="text-gray-600">
            <span className="font-medium text-gray-500">Сфера:</span> {feedback.occupation}
          </div>
        )}
        {feedback.position && (
          <div className="text-gray-600">
            <span className="font-medium text-gray-500">Должность:</span> {feedback.position}
          </div>
        )}
        {feedback.first_time !== null && feedback.first_time !== undefined && (
          <div className="text-gray-600">
            <span className="font-medium text-gray-500">Первый раз:</span> {feedback.first_time ? 'Да' : 'Нет'}
          </div>
        )}
        {feedback.willing_to_help !== null && feedback.willing_to_help !== undefined && (
          <div className="text-gray-600">
            <span className="font-medium text-gray-500">Готов помочь:</span> {feedback.willing_to_help ? 'Да' : 'Нет'}
          </div>
        )}
      </div>

      {/* Headline + sentiment + topics */}
      {feedback.headline && (
        <div className="space-y-2">
          <div className="flex items-center gap-3 flex-wrap">
            {badgeStyle && (
              <span style={badgeStyle} className="text-sm px-3 py-1 rounded font-medium">
                {feedback.overall_sentiment != null ? (feedback.overall_sentiment >= 0 ? '+' : '') + feedback.overall_sentiment.toFixed(2) : ''}
              </span>
            )}
            <h2 className="text-xl font-semibold text-gray-900">{feedback.headline}</h2>
          </div>
          {feedback.main_topics && feedback.main_topics.length > 0 && (
            <div className="flex flex-wrap gap-1">
              {feedback.main_topics.map((topic, i) => (
                <span
                  key={i}
                  onClick={() => navigate(`/topics?tag=${encodeURIComponent(topic)}`)}
                  className="inline-block bg-gray-200 text-gray-700 text-xs px-2 py-1 rounded cursor-pointer hover:bg-gray-300"
                >
                  {topic}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Badges row */}
      <div className="flex flex-wrap gap-2 text-xs">
        {feedback.writing_style && (
          <span className="inline-block bg-blue-100 text-blue-800 px-2 py-1 rounded">
            ✍️ {feedback.writing_style}
          </span>
        )}
        {feedback.is_detailed !== null && feedback.is_detailed !== undefined && (
          <span className={`inline-block px-2 py-1 rounded ${
            feedback.is_detailed ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-600'
          }`}>
            {feedback.is_detailed ? '📝 Развёрнутый' : '📋 Краткий'}
          </span>
        )}
        <span className="inline-block bg-gray-100 text-gray-600 px-2 py-1 rounded">
          📝 Чанков: {feedback.chunks_count}
        </span>
        <span className="inline-block bg-gray-100 text-gray-600 px-2 py-1 rounded">
          🔤 {feedback.response_length} символов
        </span>
      </div>
    </div>
  );
}
