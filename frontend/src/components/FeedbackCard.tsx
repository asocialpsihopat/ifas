import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import type { FeedbackItem } from '../types/feedback';
import { useFeedbackCollapse } from '../contexts/FeedbackCollapseContext';
import { getChunkTypeInfo } from '../utils/chunk';
import { getSentimentBadgeStyle, type SentimentBadgeStyle } from '../utils/sentiment';

interface FeedbackCardProps {
  feedback: FeedbackItem;
  selectedTypes?: string[];
}

const TYPE_ORDER = ['vibe', 'praise', 'problem', 'solution', 'proposal'];

export default function FeedbackCard({ feedback, selectedTypes }: FeedbackCardProps) {
  const { showMeta, showRightInfo, collapsedFeedbacks, toggleFeedback } = useFeedbackCollapse();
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
      {/* Per-feedback collapse toggle — always visible */}
      <div className="flex items-center gap-3 mb-2">
        <button
          onClick={() => toggleFeedback(feedback.id)}
          className="text-xs text-gray-400 hover:text-gray-600 transition"
          title={isCollapsed ? 'Развернуть отзыв' : 'Свернуть отзыв'}
        >
          {isCollapsed ? '▶' : '▼'}
        </button>
        <div className="flex-1 h-px bg-gray-100" />
      </div>

      {isCollapsed ? (
        /* Collapsed: thin strip with ID + date */
        <div className="flex items-center gap-3 text-sm text-gray-500">
          <Link to={`/feedback/${feedback.id}`} className="text-blue-600 hover:underline font-medium">
            ID: {feedback.id}
          </Link>
          {feedback.answered_at && (
            <span>{new Date(feedback.answered_at).toLocaleDateString('ru-RU')}</span>
          )}
          {overallBadgeStyle && feedback.overall_sentiment != null && (
            <span style={overallBadgeStyle} className="text-xs px-2 py-0.5 rounded font-medium">
              {feedback.overall_sentiment >= 0 ? '+' : ''}{feedback.overall_sentiment.toFixed(2)}
            </span>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-[200px_1fr] gap-4">
          {/* Left Column - Metadata */}
          <div className={`space-y-2 ${showMeta ? '' : 'hidden md:block md:opacity-0 md:h-0 md:overflow-hidden md:m-0 md:p-0'}`}>
            <Link to={`/feedback/${feedback.id}`} className="text-sm text-blue-600 hover:underline">
              ID: {feedback.id}
            </Link>
            {feedback.answered_at && (
              <div className="text-sm text-gray-500">
                <span className="font-medium">Дата:</span> {new Date(feedback.answered_at).toLocaleDateString('ru-RU')}
              </div>
            )}
            {feedback.age && (
              <div className="text-sm text-gray-600">
                <span className="font-medium">Возраст:</span> {feedback.age}
              </div>
            )}
            {feedback.occupation && (
              <div className="text-sm text-gray-600">
                <span className="font-medium">Сфера:</span> {feedback.occupation}
              </div>
            )}
            {feedback.position && (
              <div className="text-sm text-gray-600">
                <span className="font-medium">Должность:</span> {feedback.position}
              </div>
            )}
            {feedback.first_time !== null && feedback.first_time !== undefined && (
              <div className="text-sm text-gray-600">
                <span className="font-medium">Первый раз:</span> {feedback.first_time ? 'Да' : 'Нет'}
              </div>
            )}
            {feedback.willing_to_help !== null && feedback.willing_to_help !== undefined && (
              <div className="text-sm text-gray-600">
                <span className="font-medium">Готов помочь:</span> {feedback.willing_to_help ? 'Да' : 'Нет'}
              </div>
            )}

            {vibeAnswer && (
              <div className="mt-4 text-xs text-gray-700">
                <div className="font-medium">{vibeAnswer.question_text}</div>
                <div className="italic whitespace-pre-wrap">{vibeAnswer.answer_text}</div>
              </div>
            )}
          </div>

          {/* Always-visible ID + date when meta collapsed */}
          {!showMeta && (
            <div className="flex items-center gap-3 text-sm text-gray-500 col-span-1 -mt-2">
              <Link to={`/feedback/${feedback.id}`} className="text-blue-600 hover:underline font-medium">
                ID: {feedback.id}
              </Link>
              {feedback.answered_at && (
                <span>{new Date(feedback.answered_at).toLocaleDateString('ru-RU')}</span>
              )}
            </div>
          )}

          {/* Right Column - Content */}
          <div className="space-y-4">
            {feedback.headline && (
              <div className="flex items-center gap-2 flex-wrap">
                {feedback.overall_sentiment != null && overallBadgeStyle && (
                  <span style={overallBadgeStyle} className="text-xs px-2 py-1 rounded font-medium">
                    {feedback.overall_sentiment >= 0 ? '+' : ''}{feedback.overall_sentiment.toFixed(2)}
                  </span>
                )}
                <span className="font-medium text-gray-900">{feedback.headline}</span>
              </div>
            )}
            {feedback.headline && feedback.main_topics && feedback.main_topics.length > 0 && (
              <div className="flex flex-wrap gap-1 -mt-2">
                {feedback.main_topics.map((topic, i) => (
                  <span key={i} className="inline-block bg-gray-200 text-gray-700 text-xs px-2 py-1 rounded">
                    {topic}
                  </span>
                ))}
              </div>
            )}

            {sortedAnswers.map((answer, idx) => (
              <AnswerRow key={idx} answer={answer} showRightInfo={showRightInfo} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

interface AnswerRowProps {
  answer: {
    question_type: string;
    question_text: string;
    answer_text?: string | null;
    headline?: string | null;
    sentiment?: number | null;
    is_detailed?: boolean | null;
    detailed_topics?: string[] | null;
  };
  showRightInfo: boolean;
}

function AnswerRow({ answer, showRightInfo }: AnswerRowProps) {
  const [badgeStyle, setBadgeStyle] = useState<SentimentBadgeStyle | null>(null);
  const typeInfo = getChunkTypeInfo(answer.question_type);

  useEffect(() => {
    if (answer.sentiment != null) {
      getSentimentBadgeStyle(answer.sentiment).then(setBadgeStyle);
    }
  }, [answer.sentiment]);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-[1fr_300px] gap-4">
      <div>
        <div className="font-bold italic text-sm text-gray-700 mb-1">
          {answer.question_text}
        </div>
        <div className="text-sm text-gray-900 whitespace-pre-wrap">
          {answer.answer_text}
        </div>
      </div>

      <div className={`self-start space-y-2 ${showRightInfo ? '' : 'lg:opacity-0 lg:h-0 lg:overflow-hidden'}`}>
        {/* Emoji + type label on first line, headline on next line */}
        {answer.sentiment != null && badgeStyle && (
          <div className="space-y-1">
            {/* First line: emoji + type label + sentiment */}
            <div className="flex items-center gap-2">
              <span className="text-base">{typeInfo.emoji}</span>
              <span className="text-xs font-medium text-gray-600">{typeInfo.label}</span>
              <span style={badgeStyle} className="text-xs px-2 py-0.5 rounded font-medium">
                {answer.sentiment >= 0 ? '+' : ''}{answer.sentiment.toFixed(2)}
              </span>
            </div>
            {/* Second line: headline (if exists) */}
            {answer.headline && (
              <div className="text-sm font-medium text-gray-800">{answer.headline}</div>
            )}
          </div>
        )}
        {answer.sentiment != null && badgeStyle && !answer.headline && (
          <div className="flex items-center gap-2">
            <span className="text-base">{typeInfo.emoji}</span>
            <span className="text-xs font-medium text-gray-600">{typeInfo.label}</span>
            <span style={badgeStyle} className="text-xs px-2 py-0.5 rounded font-medium">
              {answer.sentiment >= 0 ? '+' : ''}{answer.sentiment.toFixed(2)}
            </span>
          </div>
        )}

        {answer.is_detailed && answer.detailed_topics && answer.detailed_topics.length > 0 && (
          <div className="space-y-1">
            {answer.detailed_topics.map((topic, i) => (
              <div key={i} className="text-xs text-blue-800">{topic}</div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
