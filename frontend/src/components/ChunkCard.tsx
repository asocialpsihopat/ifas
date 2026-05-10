import { useState, useEffect, useRef, useCallback } from 'react';
import { Link } from 'react-router-dom';
import type { ChunkWithAnswer } from '../types/topics';
import { computeSentimentBadgeStyle } from '../utils/sentiment';

const CHUNK_TYPE_EMOJIS: Record<string, string> = {
  vibe: '✨',
  praise: '👏',
  problem: '😡',
  solution: '🛠️',
  proposal: '💡',
};

interface ChunkCardProps {
  chunk: ChunkWithAnswer;
  colors: {
    positive: string;
    neutral: string;
    negative: string;
  };
  chunkTypeNames: Record<string, string>;
}

interface TooltipPosition {
  x: number;
  y: number;
  side: 'left' | 'right';
}

export function ChunkCard({ chunk, colors, chunkTypeNames }: ChunkCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [tooltipVisible, setTooltipVisible] = useState(false);
  const [tooltipPos, setTooltipPos] = useState<TooltipPosition>({ x: 0, y: 0, side: 'right' });
  const cardRef = useRef<HTMLDivElement>(null);

  const emoji = CHUNK_TYPE_EMOJIS[chunk.chunk_type] || '📝';
  const label = chunkTypeNames[chunk.chunk_type] || chunk.chunk_type;

  const badgeStyle = computeSentimentBadgeStyle(chunk.sentiment, colors);
  const textPreview =
    chunk.text.length > 200 && !expanded ? chunk.text.slice(0, 200) + '…' : chunk.text;

  const handleMouseMove = useCallback(
    (e: MouseEvent) => {
      const windowWidth = window.innerWidth;

      let side: 'left' | 'right' = 'right';
      let x = e.clientX + 16;
      if (x + 320 > windowWidth) {
        side = 'left';
        x = e.clientX - 320 - 16;
      }

      setTooltipPos({
        x: Math.max(8, x),
        y: Math.min(e.clientY - 16, window.innerHeight - 400),
        side,
      });
    },
    []
  );

  const handleMouseEnter = () => {
    setTooltipVisible(true);
    document.addEventListener('mousemove', handleMouseMove);
  };

  const handleMouseLeave = () => {
    setTooltipVisible(false);
    document.removeEventListener('mousemove', handleMouseMove);
  };

  useEffect(() => {
    return () => {
      document.removeEventListener('mousemove', handleMouseMove);
    };
  }, [handleMouseMove]);

  const highlightedText =
    chunk.answer && chunk.start_char != null && chunk.end_char != null
      ? (() => {
          const text = chunk.answer!.answer_text || '';
          const before = text.slice(0, chunk.start_char!);
          const match = text.slice(chunk.start_char!, chunk.end_char!);
          const after = text.slice(chunk.end_char!);
          return { before, match, after };
        })()
      : null;

  const answerSentimentBadge = chunk.answer?.sentiment != null
    ? computeSentimentBadgeStyle(chunk.answer.sentiment, colors)
    : null;

  return (
    <div
      ref={cardRef}
      className="border rounded-lg bg-white shadow-sm hover:shadow-md transition-shadow p-4 relative"
      onMouseEnter={handleMouseEnter}
      onMouseLeave={handleMouseLeave}
    >
      <div className="flex items-center gap-3 mb-2">
        <span className="text-xl" title={label}>
          {emoji}
        </span>
        <span className="text-sm font-medium text-gray-700">{label}</span>

        <div className="flex items-center gap-1 ml-auto">
          <span
            style={badgeStyle}
            className="text-xs px-2 py-1 rounded font-medium"
          >
            {chunk.sentiment >= 0 ? '+' : ''}
            {chunk.sentiment.toFixed(2)}
          </span>
        </div>
      </div>

      <div className="text-sm text-gray-800 whitespace-pre-wrap mb-2">{textPreview}</div>

      {chunk.text.length > 200 && (
        <button
          onClick={() => setExpanded(!expanded)}
          className="text-sm text-blue-600 hover:underline mb-2"
        >
          {expanded ? 'Свернуть' : 'Развернуть'}
        </button>
      )}

      {chunk.topics.length > 0 && (
        <div className="flex flex-wrap gap-1 mb-2">
          {chunk.topics.map((topic, i) => (
            <span
              key={i}
              className="inline-block bg-blue-100 text-blue-800 text-xs px-2 py-1 rounded"
            >
              {topic}
            </span>
          ))}
        </div>
      )}

      <Link
        to={`/feedback/${chunk.feedback_id}`}
        className="text-sm text-gray-500 hover:text-blue-600"
      >
        Отзыв #{chunk.feedback_id}
      </Link>

      {tooltipVisible && (
        <div
          className={`fixed z-50 w-80 bg-white border rounded-lg shadow-xl p-3 ${
            tooltipPos.side === 'right' ? 'left-0' : 'right-0'
          }`}
          style={{ left: tooltipPos.x, top: tooltipPos.y }}
        >
          {chunk.answer ? (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs text-gray-500">Сентимент ответа:</span>
                {answerSentimentBadge && (
                  <span
                    style={answerSentimentBadge}
                    className="text-xs px-2 py-0.5 rounded font-medium"
                  >
                    {chunk.answer.sentiment! >= 0 ? '+' : ''}
                    {chunk.answer.sentiment!.toFixed(2)}
                  </span>
                )}
              </div>

              {highlightedText ? (
                <div className="text-sm whitespace-pre-wrap">
                  <span>{highlightedText.before}</span>
                  <strong className="bg-yellow-200">{highlightedText.match}</strong>
                  <span>{highlightedText.after}</span>
                </div>
              ) : (
                <div className="text-sm text-gray-600 whitespace-pre-wrap">
                  {chunk.answer.answer_text}
                </div>
              )}

              {chunk.answer.headline && (
                <div className="text-sm font-medium text-gray-700 border-t pt-2 mt-2">
                  {chunk.answer.headline}
                </div>
              )}

              {chunk.answer.detailed_topics && chunk.answer.detailed_topics.length > 0 && (
                <div className="flex flex-wrap gap-1 pt-2 border-t mt-2">
                  {chunk.answer.detailed_topics.map((topic, i) => (
                    <span
                      key={i}
                      className="inline-block bg-purple-100 text-purple-800 text-xs px-2 py-0.5 rounded"
                    >
                      {topic}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="text-sm text-gray-400">Загрузка...</div>
          )}
        </div>
      )}
    </div>
  );
}
