import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import type { FeedbackItem } from '../types/feedback';
import { getSentimentBadgeStyle, type SentimentBadgeStyle } from '../utils/sentiment';

interface FeedbackCardProps {
  feedback: FeedbackItem;
  selectedTypes?: string[];
}

const TYPE_ORDER = ['vibe', 'praise', 'problem', 'solution', 'proposal'];

export default function FeedbackCard({ feedback, selectedTypes }: FeedbackCardProps) {
  const [overallBadgeStyle, setOverallBadgeStyle] = useState<SentimentBadgeStyle | null>(null);

  useEffect(() => {
    if (feedback.overall_sentiment != null) {
      getSentimentBadgeStyle(feedback.overall_sentiment).then(setOverallBadgeStyle);
    }
  }, [feedback.overall_sentiment]);

  // Vibe для левой колонки — всегда показывается, если есть ответ
  const vibeAnswer = feedback.answers.find(a => a.question_type === 'vibe' && a.answer_text);

  // Ответы для центральной колонки — с фильтрацией по типам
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
      <div className="grid grid-cols-1 md:grid-cols-[200px_1fr] gap-4">
        
        {/* Left Column - Metadata */}
        <div className="space-y-2">
          <Link to={`/feedback/${feedback.id}`} className="text-sm text-blue-600 hover:underline">ID: {feedback.id}</Link>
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
          
          {/* Vibe text at bottom of left column — smaller text */}
          {vibeAnswer && (
            <div className="mt-4 text-xs text-gray-700">
              <div className="font-medium">{vibeAnswer.question_text}</div>
              <div className="italic whitespace-pre-wrap">{vibeAnswer.answer_text}</div>
            </div>
          )}
        </div>

        {/* Right Column - Content */}
        <div className="space-y-4">
          {/* Overall headline with sentiment badge on same line */}
          {feedback.headline && (
            <div className="flex items-center gap-2 flex-wrap">
              {feedback.overall_sentiment != null && overallBadgeStyle && (
                <span 
                  style={overallBadgeStyle} 
                  className="text-xs px-2 py-1 rounded font-medium"
                >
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
          
          {/* Answer rows */}
          {sortedAnswers.map((answer, idx) => (
            <AnswerRow key={idx} answer={answer} />
          ))}
        </div>
      </div>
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
}

function AnswerRow({ answer }: AnswerRowProps) {
  const [badgeStyle, setBadgeStyle] = useState<SentimentBadgeStyle | null>(null);

  useEffect(() => {
    if (answer.sentiment != null) {
      getSentimentBadgeStyle(answer.sentiment).then(setBadgeStyle);
    }
  }, [answer.sentiment]);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-[1fr_300px] gap-4">
      {/* Center - question + answer */}
      <div>
        <div className="font-bold italic text-sm text-gray-700 mb-1">
          {answer.question_text}
        </div>
        <div className="text-sm text-gray-900 whitespace-pre-wrap">
          {answer.answer_text}
        </div>
      </div>
      
      {/* Right - sentiment + headline + topics */}
      <div className="self-start space-y-2">
        {answer.sentiment != null && badgeStyle && answer.headline && (
          <div className="flex items-center gap-2">
            <span 
              style={badgeStyle} 
              className="text-xs px-2 py-1 rounded font-medium"
            >
              {answer.sentiment >= 0 ? '+' : ''}{answer.sentiment.toFixed(2)}
            </span>
            <span className="text-sm font-medium text-gray-800">
              {answer.headline}
            </span>
          </div>
        )}
        {answer.sentiment != null && badgeStyle && !answer.headline && (
          <span 
            style={badgeStyle} 
            className="text-xs px-2 py-1 rounded font-medium inline-block"
          >
            {answer.sentiment >= 0 ? '+' : ''}{answer.sentiment.toFixed(2)}
          </span>
        )}
        
        {answer.is_detailed && answer.detailed_topics && answer.detailed_topics.length > 0 && (
          <div className="space-y-1">
            {answer.detailed_topics.map((topic, i) => (
              <div key={i} className="text-xs text-blue-800">
                {topic}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
