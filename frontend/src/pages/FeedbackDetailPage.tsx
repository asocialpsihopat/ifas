import { useParams, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { getFeedbackDetail } from '../api/feedbacks';
import type { AnswerItem } from '../types/feedback';
import { useAppConfig } from '../hooks/useAppConfig';
import FeedbackMeta from '../components/FeedbackMeta';
import ChunkHighlighter from '../components/ChunkHighlighter';
import ChunkAccordion from '../components/ChunkAccordion';
import { getChunkTypeInfo } from '../utils/chunk';
import { useEffect, useState } from 'react';
import { getSentimentBadgeStyle, type SentimentBadgeStyle } from '../utils/sentiment';

function AnswerSection({ answer, chunks, typeNames }: { answer: AnswerItem; chunks: any[]; typeNames: Record<string, string> }) {
  const navigate = useNavigate();
  const [badgeStyle, setBadgeStyle] = useState<SentimentBadgeStyle | null>(null);

  useEffect(() => {
    if (answer.sentiment != null) {
      getSentimentBadgeStyle(answer.sentiment).then(setBadgeStyle);
    }
  }, [answer.sentiment]);

  const typeInfo = getChunkTypeInfo(answer.question_type);

  return (
    <div className="border rounded-lg p-4 space-y-3">
      <div className="flex items-center gap-2">
        <span className="text-lg">{typeInfo.emoji}</span>
        <span className="text-sm font-medium text-gray-700">{typeNames[answer.question_type] || typeInfo.label}</span>
        <span className="text-sm font-bold italic text-gray-500">— {answer.question_text}</span>
      </div>

      {answer.answer_text && (
        <ChunkHighlighter answerText={answer.answer_text} chunks={chunks} />
      )}

      <ChunkAccordion chunks={chunks} />

      <div className="flex items-center gap-3 flex-wrap">
        {badgeStyle && (
          <span style={badgeStyle} className="text-xs px-2 py-1 rounded font-medium">
            {answer.sentiment != null ? (answer.sentiment >= 0 ? '+' : '') + answer.sentiment.toFixed(2) : ''}
          </span>
        )}
        {answer.headline && (
          <span className="text-sm font-medium text-gray-800 italic">{answer.headline}</span>
        )}
        {answer.is_detailed !== null && answer.is_detailed !== undefined && (
          <span className="text-xs px-2 py-0.5 rounded bg-gray-100 text-gray-600">
            {answer.is_detailed ? '📝 Развёрнуто' : '📋 Кратко'}
          </span>
        )}
      </div>

      {answer.detailed_topics && answer.detailed_topics.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {answer.detailed_topics.map((topic, i) => (
            <span
              key={i}
              onClick={() => navigate(`/topics?tag=${encodeURIComponent(topic)}`)}
              className="inline-block bg-blue-100 text-blue-800 text-xs px-2 py-0.5 rounded cursor-pointer hover:bg-blue-200"
            >
              {topic}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

export default function FeedbackDetailPage() {
  const { id } = useParams<{ id: string }>();
  const feedbackId = parseInt(id || '0');
  const { config } = useAppConfig();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['feedback', feedbackId],
    queryFn: () => getFeedbackDetail(feedbackId),
    enabled: feedbackId > 0,
  });

  if (isLoading) {
    return (
      <div className="flex justify-center items-center py-12">
        <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600" />
        <p className="text-gray-500 ml-3">Загрузка отзыва...</p>
      </div>
    );
  }

  if (error) {
    const httpError = error as any;
    if (httpError?.status === 404) {
      return (
        <div className="text-center py-12">
          <p className="text-xl text-gray-600 mb-4">Отзыв с ID {feedbackId} не найден</p>
          <button
            onClick={() => window.history.back()}
            className="text-blue-600 hover:underline"
          >
            Вернуться назад
          </button>
        </div>
      );
    }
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

  if (!data) return null;

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold text-gray-900">Отзыв #{data.id}</h1>

      <FeedbackMeta feedback={data} />

      <div className="space-y-4">
        <h2 className="text-lg font-semibold text-gray-800">Ответы</h2>
        {data.answers.map((answer, idx) => (
          <AnswerSection
            key={idx}
            answer={answer}
            chunks={data.chunks.filter(c => c.text === answer.answer_text?.slice(c.start_char ?? 0, c.end_char ?? 0))}
            typeNames={config.chunk_type_names}
          />
        ))}
      </div>
    </div>
  );
}
