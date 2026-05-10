import type { TopicCloudItem } from '../types/feedback';
import { useSentimentColor } from '../hooks/useSentimentColor';

interface TopicCloudProps {
  topics: TopicCloudItem[];
  onTagClick?: (topic: string) => void;
}

export default function TopicCloud({ topics, onTagClick }: TopicCloudProps) {
  const getSentimentColor = useSentimentColor();

  if (topics.length === 0) return null;

  const maxCount = Math.max(...topics.map((t) => t.total_count));
  const minCount = Math.min(...topics.map((t) => t.total_count));

  const MIN_FONT = 0.8;
  const MAX_FONT = 2.5;

  function getFontSize(count: number): number {
    if (maxCount === minCount) return (MIN_FONT + MAX_FONT) / 2;
    return MIN_FONT + ((count - minCount) / (maxCount - minCount)) * (MAX_FONT - MIN_FONT);
  }

  const handleClick = (topic: string) => {
    if (onTagClick) {
      onTagClick(topic);
    }
  };

  return (
    <div className="bg-white p-6 rounded-lg shadow-sm">
      <h2 className="text-lg font-semibold text-gray-900 mb-4">Облако тем</h2>
      <div className="flex flex-wrap items-center justify-center gap-3 min-h-[120px]">
        {topics.map((topic) => {
          const fontSize = getFontSize(topic.total_count);
          const color = getSentimentColor(topic.median_sentiment);

          return (
            <button
              key={topic.topic}
              onClick={() => handleClick(topic.topic)}
              className="hover:opacity-75 transition-opacity cursor-pointer leading-tight"
              style={{
                fontSize: `${fontSize}rem`,
                color: color,
                fontWeight: topic.total_count > maxCount * 0.7 ? 600 : 400,
              }}
              title={`${topic.topic} (${topic.total_count} упоминаний)`}
            >
              {topic.topic}
            </button>
          );
        })}
      </div>
    </div>
  );
}
