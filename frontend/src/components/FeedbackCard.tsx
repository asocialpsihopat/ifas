import type { FeedbackItem } from '../types/feedback';

interface FeedbackCardProps {
  feedback: FeedbackItem;
  selectedTypes?: string[];
}

const TYPE_ORDER = ['vibe', 'praise', 'problem', 'solution', 'proposal'];

export default function FeedbackCard({ feedback, selectedTypes }: FeedbackCardProps) {
  const sortedAnswers = [...feedback.answers]
    .sort((a, b) => {
      const aIdx = TYPE_ORDER.indexOf(a.question_type);
      const bIdx = TYPE_ORDER.indexOf(b.question_type);
      return (aIdx === -1 ? 99 : aIdx) - (bIdx === -1 ? 99 : bIdx);
    })
    .filter(a => a.answer_text)
    // Фильтрация по выбранным типам (если переданы)
    .filter(a => !selectedTypes || selectedTypes.length === 0 || selectedTypes.includes(a.question_type));

  // Находим vibe для левой колонки
  const vibeAnswer = sortedAnswers.find(a => a.question_type === 'vibe');

  return (
    <div className="border rounded-lg bg-white shadow-sm hover:shadow-md transition-shadow p-4">
      {/* Desktop: 2 columns (left + rest) */}
      <div className="grid grid-cols-1 md:grid-cols-[200px_1fr] gap-4">
        
        {/* Left Column - Narrow */}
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
          
          {/* Vibe text at bottom of left column - FULL text, with question text, no truncation */}
          {vibeAnswer && (
            <div className="mt-4 text-sm text-gray-700">
              <div className="font-medium">{vibeAnswer.question_text}</div>
              <div className="italic whitespace-pre-wrap">{vibeAnswer.answer_text}</div>
            </div>
          )}
        </div>

        {/* Right Part - Content with answer-summary pairs */}
        <div className="space-y-4">
          {/* Overall headline + main topics (once at top) */}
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
          
          {/* For each answer - pair of question-answer (center) and summary (right) */}
          {sortedAnswers.map((answer, idx) => (
            <div key={idx} className="grid grid-cols-1 lg:grid-cols-[1fr_300px] gap-4">
              
              {/* Center Column - ONLY question + answer, preserve newlines */}
              <div>
                <div className="font-bold italic text-sm text-gray-700 mb-1">
                  *{answer.question_text}*
                </div>
                <div className="text-sm text-gray-900 whitespace-pre-wrap">
                  {answer.answer_text}
                </div>
              </div>
              
              {/* Right Column - Summary for THIS answer (headline + topics list + sentiment) */}
              <div className="self-start space-y-2">
                {answer.headline && (
                  <div className="text-sm font-medium text-gray-800">
                    {answer.headline}
                  </div>
                )}
                
                {/* Topics as list: one per line */}
                {answer.is_detailed && answer.detailed_topics && answer.detailed_topics.length > 0 && (
                  <div className="space-y-1">
                    {answer.detailed_topics.map((topic, i) => (
                      <div key={i} className="text-xs text-blue-800">
                        {topic}
                      </div>
                    ))}
                  </div>
                )}
                
                {/* Sentiment for this answer */}
                {answer.sentiment !== null && answer.sentiment !== undefined && (
                  <div className="flex items-center gap-2">
                    <div 
                      className={`w-4 h-4 rounded-full ${
                        answer.sentiment >= 0.6 ? 'bg-green-500' : 
                        answer.sentiment <= -0.6 ? 'bg-red-500' : 
                        'bg-gray-400'
                      }`} 
                    />
                    <span className="text-sm text-gray-700">
                      {answer.sentiment.toFixed(2)}
                    </span>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
