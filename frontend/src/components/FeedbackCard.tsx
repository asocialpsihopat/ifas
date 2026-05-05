import type { FeedbackItem } from '../types/feedback';

interface FeedbackCardProps {
  feedback: FeedbackItem;
}

const TYPE_ORDER = ['vibe', 'praise', 'problem', 'solution', 'proposal'];

function getSentimentColor(sentiment: number | null | undefined): string {
  if (sentiment === null || sentiment === undefined) return 'bg-gray-400';
  if (sentiment >= 0.6) return 'bg-green-500';
  if (sentiment <= -0.6) return 'bg-red-500';
  // Linear interpolation between gray (0.0) and green/red
  if (sentiment > 0) {
    const intensity = Math.round(sentiment * 100);
    return `bg-green-${intensity}`;
  }
  const intensity = Math.round(Math.abs(sentiment) * 100);
  return `bg-red-${intensity}`;
}

function getSentimentText(sentiment: number | null | undefined): string {
  if (sentiment === null || sentiment === undefined) return 'N/A';
  return sentiment.toFixed(2);
}

export default function FeedbackCard({ feedback }: FeedbackCardProps) {
  const sortedAnswers = [...feedback.answers]
    .sort((a, b) => {
      const aIdx = TYPE_ORDER.indexOf(a.question_type);
      const bIdx = TYPE_ORDER.indexOf(b.question_type);
      return (aIdx === -1 ? 99 : aIdx) - (bIdx === -1 ? 99 : bIdx);
    })
    .filter(a => a.answer_text);  // Only show answers with text

  return (
    <div className="border rounded-lg bg-white shadow-sm hover:shadow-md transition-shadow p-4">
      {/* Desktop: 3 columns, Tablet: 2 columns, Mobile: 1 column */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-[200px_1fr_300px] gap-4">
        
        {/* Left Column - Narrow (Desktop) */}
        <div className="space-y-2">
          <div className="text-sm text-gray-500">ID: {feedback.id}</div>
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
          
          {/* Vibe text at bottom of left column - only on desktop */}
          {feedback.answers.find(a => a.question_type === 'vibe' && a.answer_text) && (
            <div className="hidden md:block mt-4 italic text-sm text-gray-700 border-t pt-2">
              "{feedback.answers.find(a => a.question_type === 'vibe')?.answer_text?.substring(0, 100)}..."
            </div>
          )}
        </div>

        {/* Center Column - Wide */}
        <div className="space-y-3">
          {sortedAnswers.map((answer, idx) => (
            <div key={idx} className="border-b pb-3 last:border-0">
              <div className="font-bold italic text-sm text-gray-700 mb-1">
                *{answer.question_type}*
              </div>
              <div className="text-sm text-gray-900">
                {answer.answer_text}
              </div>
              
              {/* Detailed topics for detailed answers */}
              {answer.is_detailed && answer.detailed_topics && answer.detailed_topics.length > 0 && (
                <div className="mt-2">
                  {answer.headline && (
                    <div className="text-sm font-medium text-gray-800 mb-1">
                      {answer.headline}
                    </div>
                  )}
                  <div className="flex flex-wrap gap-1">
                    {answer.detailed_topics.map((topic, i) => (
                      <span key={i} className="inline-block bg-blue-100 text-blue-800 text-xs px-2 py-1 rounded">
                        {topic}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>

        {/* Right Column - Medium */}
        <div className="space-y-3">
          {/* Headline + Main Topics */}
          {feedback.headline && (
            <div>
              <div className="font-medium text-gray-900 mb-2">{feedback.headline}</div>
              {feedback.main_topics && feedback.main_topics.length > 0 && (
                <div className="flex flex-wrap gap-1 mb-3">
                  {feedback.main_topics.map((topic, i) => (
                    <span key={i} className="inline-block bg-gray-200 text-gray-700 text-xs px-2 py-1 rounded">
                      {topic}
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}
          
          {/* Sentiment */}
          <div className="flex items-center gap-2">
            <div className={`w-4 h-4 rounded-full ${getSentimentColor(feedback.overall_sentiment)}`} />
            <span className="text-sm text-gray-700">
              {getSentimentText(feedback.overall_sentiment)}
            </span>
          </div>
          
          {/* Detailed answers with headlines */}
          {sortedAnswers.filter(a => a.is_detailed).map((answer, idx) => (
            <div key={idx} className="border-t pt-2 mt-2">
              {answer.headline && (
                <div className="text-sm font-medium text-gray-800 mb-1">
                  {answer.headline}
                </div>
              )}
              {answer.detailed_topics && answer.detailed_topics.length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {answer.detailed_topics.map((topic, i) => (
                    <span key={i} className="inline-block bg-green-100 text-green-800 text-xs px-2 py-1 rounded">
                      {topic}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
