import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import type { FeedbackItem } from '../types/feedback';
import { useAppConfig } from '../hooks/useAppConfig';
import { useFeedbackCollapse } from '../contexts/FeedbackCollapseContext';
import { getChunkTypeInfo } from '../utils/chunk';
import { getSentimentBadgeStyle, type SentimentBadgeStyle } from '../utils/sentiment';

interface FeedbackCardProps {
  feedback: FeedbackItem;
  selectedTypes?: string[];
}

const TYPE_ORDER = ['vibe', 'praise', 'problem', 'solution', 'proposal'];

function formatDate(dateStr: string | null | undefined): string {
  if (!dateStr) return '—';
  return new Date(dateStr).toLocaleDateString('ru-RU');
}

function writingStyleEmoji(style: string | null | undefined): string {
  if (!style) return '';
  const map: Record<string, string> = {
    'восторженный': '🤩', 'позитивный': '😊', 'сдержанный': '😐',
    'негативный': '😞', 'критический': '🤔', 'конструктивный': '💡',
    'нейтральный': '😶',
  };
  return map[style.toLowerCase()] || '✍️';
}

export default function FeedbackCard({ feedback, selectedTypes }: FeedbackCardProps) {
  const { showMeta, showRightInfo, collapsedFeedbacks, toggleFeedback } = useFeedbackCollapse();
  const { config } = useAppConfig();
  const [overallBadgeStyle, setOverallBadgeStyle] = useState<SentimentBadgeStyle | null>(null);
  const isCollapsed = collapsedFeedbacks.has(feedback.id);

  useEffect(() => {
    if (feedback.overall_sentiment != null) {
      getSentimentBadgeStyle(feedback.overall_sentiment).then(setOverallBadgeStyle);
    }
  }, [feedback.overall_sentiment]);

  const vibeAnswer = feedback.answers.find(a => a.question_type === 'vibe' && a.answer_text);

  const sortedAnswers = [...feedback.answers]
    .sort((a, b) => {
      const aIdx = TYPE_ORDER.indexOf(a.question_type);
      const bIdx = TYPE_ORDER.indexOf(b.question_type);
      return (aIdx === -1 ? 99 : aIdx) - (bIdx === -1 ? 99 : bIdx);
    })
    .filter(a => a.answer_text)
    .filter(a => !selectedTypes || selectedTypes.length === 0 || selectedTypes.includes(a.question_type));

  return (
    <div className="border rounded-lg bg-white shadow-sm hover:shadow-md transition-shadow p-4">
      {/* Top row — always visible. Headline visible when showRightInfo */}
      <div className="flex items-center gap-2 text-sm text-gray-500 flex-wrap">
        <button
          onClick={() => toggleFeedback(feedback.id)}
          className="text-xs text-gray-400 hover:text-gray-600 transition"
        >
          {isCollapsed ? '▶' : '▼'}
        </button>

        <Link to={`/feedback/${feedback.id}`} className="text-blue-600 hover:underline font-medium">
          ID: {feedback.id}
        </Link>
        <span className="text-gray-300">|</span>
        <span>{formatDate(feedback.answered_at)}</span>
        <span className="text-gray-300">|</span>
        <span>{feedback.response_length} симв.</span>

        {showRightInfo && overallBadgeStyle && feedback.overall_sentiment != null && (
          <>
            <span className="text-gray-300">|</span>
            <span style={overallBadgeStyle} className="text-xs px-2 py-0.5 rounded font-medium">
              {feedback.overall_sentiment >= 0 ? '+' : ''}{feedback.overall_sentiment.toFixed(2)}
            </span>
          </>
        )}
        {showRightInfo && feedback.headline && (
          <span className="text-gray-900 font-medium truncate max-w-[300px]">{feedback.headline}</span>
        )}

        {showRightInfo && feedback.writing_style && (
          <>
            <span className="text-gray-300">|</span>
            <span className="inline-flex items-center gap-1">
              {writingStyleEmoji(feedback.writing_style)} {feedback.writing_style}
            </span>
          </>
        )}
        {showRightInfo && feedback.is_detailed !== null && feedback.is_detailed !== undefined && (
          <>
            <span className="text-gray-300">|</span>
            <span className={`inline-block px-1.5 py-0.5 rounded text-xs ${
              feedback.is_detailed ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-600'
            }`}>
              {feedback.is_detailed ? '📝 Развёрнутый' : '📋 Краткий'}
            </span>
          </>
        )}
      </div>

      {!isCollapsed && (
        <div className={`grid grid-cols-1 gap-4 mt-4 ${
          showMeta && showRightInfo
            ? 'md:grid-cols-[200px_1fr_300px]'
            : showMeta
              ? 'md:grid-cols-[200px_1fr]'
              : showRightInfo
                ? 'md:grid-cols-[1fr_300px]'
                : ''
        }`}>
          {/* Left Column - Metadata */}
          <div className={`space-y-2 ${showMeta ? '' : 'hidden'}`}>
            {feedback.age && (
              <div className="text-sm text-gray-600"><span className="font-medium">Возраст:</span> {feedback.age}</div>
            )}
            {feedback.occupation && (
              <div className="text-sm text-gray-600"><span className="font-medium">Сфера:</span> {feedback.occupation}</div>
            )}
            {feedback.position && (
              <div className="text-sm text-gray-600"><span className="font-medium">Должность:</span> {feedback.position}</div>
            )}
            {feedback.first_time !== null && feedback.first_time !== undefined && (
              <div className="text-sm text-gray-600"><span className="font-medium">Первый раз:</span> {feedback.first_time ? 'Да' : 'Нет'}</div>
            )}
            {feedback.willing_to_help !== null && feedback.willing_to_help !== undefined && (
              <div className="text-sm text-gray-600"><span className="font-medium">Готов помочь:</span> {feedback.willing_to_help ? 'Да' : 'Нет'}</div>
            )}

            {vibeAnswer && (
              <div className="mt-4 text-xs text-gray-700">
                <div className="font-medium">{vibeAnswer.question_text}</div>
                <div className="italic whitespace-pre-wrap">{vibeAnswer.answer_text}</div>
              </div>
            )}
          </div>

          {/* Center Column - Original texts only */}
          <div className="space-y-4">
            {sortedAnswers.map((answer, idx) => (
              <div key={idx}>
                <div className="font-bold italic text-sm text-gray-700 mb-1">{answer.question_text}</div>
                <div className="text-sm text-gray-900 whitespace-pre-wrap">{answer.answer_text}</div>
              </div>
            ))}
          </div>

          {/* Right Column - AI info (headline + per-answer) — hidden on md when showRightInfo=false, stacked underneath on mobile */}
          <div className={`space-y-4 ${showRightInfo ? '' : 'hidden'}`}>
            {feedback.headline && (
              <div className="space-y-2">
                <div className="flex items-center gap-2 flex-wrap">
                  {feedback.overall_sentiment != null && overallBadgeStyle && (
                    <span style={overallBadgeStyle} className="text-xs px-2 py-1 rounded font-medium">
                      {feedback.overall_sentiment >= 0 ? '+' : ''}{feedback.overall_sentiment.toFixed(2)}
                    </span>
                  )}
                  <span className="font-medium text-gray-900">{feedback.headline}</span>
                </div>
                {feedback.main_topics && feedback.main_topics.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {feedback.main_topics.map((topic, i) => (
                      <span key={i} className="inline-block bg-gray-200 text-gray-700 text-xs px-2 py-1 rounded">{topic}</span>
                    ))}
                  </div>
                )}
              </div>
            )}

            {sortedAnswers.map((answer, idx) => (
              <div key={idx}>
                <AiInfoBlock answer={answer} typeNames={config.chunk_type_names} />
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function AiInfoBlock({ answer, typeNames }: {
  answer: { question_type: string; headline?: string | null; sentiment?: number | null; is_detailed?: boolean | null; detailed_topics?: string[] | null };
  typeNames: Record<string, string>;
}) {
  const [badgeStyle, setBadgeStyle] = useState<SentimentBadgeStyle | null>(null);

  useEffect(() => {
    if (answer.sentiment != null) {
      getSentimentBadgeStyle(answer.sentiment).then(setBadgeStyle);
    }
  }, [answer.sentiment]);

  if (answer.sentiment == null || !badgeStyle) return null;

  const label = typeNames[answer.question_type] || getChunkTypeInfo(answer.question_type).label;
  const emoji = getChunkTypeInfo(answer.question_type).emoji;

  return (
    <div className="space-y-1">
      <div className="flex items-center gap-2">
        <span className="text-base">{emoji}</span>
        <span className="text-xs font-medium text-gray-600">{label}</span>
        <span style={badgeStyle} className="text-xs px-2 py-0.5 rounded font-medium">
          {answer.sentiment >= 0 ? '+' : ''}{answer.sentiment.toFixed(2)}
        </span>
      </div>
      {answer.headline && <div className="text-sm font-medium text-gray-800">{answer.headline}</div>}
      {answer.is_detailed && answer.detailed_topics && answer.detailed_topics.length > 0 && (
        <div className="space-y-1">
          {answer.detailed_topics.map((topic, i) => (
            <div key={i} className="text-xs text-blue-800">{topic}</div>
          ))}
        </div>
      )}
    </div>
  );
}
