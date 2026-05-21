import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import type { ChunkItem } from '../types/feedback';
import { getChunkTypeInfo } from '../utils/chunk';
import { getChunkColor } from '../utils/colors';

export default function ChunkAccordion({ chunks }: { chunks: ChunkItem[] }) {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();

  if (chunks.length === 0) return null;

  return (
    <div className="mt-3 lg:hidden">
      <button
        onClick={() => setOpen(!open)}
        className="w-full text-left text-sm font-medium text-blue-600 hover:underline flex items-center gap-1"
      >
        {open ? '▲' : '▼'} Что ИИ увидел в этом ответе
      </button>

      {open && (
        <div className="mt-2 space-y-3">
          {chunks.map(chunk => (
            <div key={chunk.id} className="border rounded-lg p-3 bg-gray-50">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-base">{getChunkTypeInfo(chunk.chunk_type).emoji}</span>
                <span className="text-sm font-medium text-gray-700">
                  {getChunkTypeInfo(chunk.chunk_type).label}
                </span>
                <span
                  className="text-xs px-2 py-0.5 rounded font-medium text-white"
                  style={{ backgroundColor: getChunkColor(chunk.chunk_type, chunk.sentiment) }}
                >
                  {(chunk.sentiment ?? 0) >= 0 ? '+' : ''}{(chunk.sentiment ?? 0).toFixed(2)}
                </span>
              </div>
              <div className="text-sm text-gray-800 whitespace-pre-wrap mb-2">{chunk.text}</div>
              {chunk.topics.length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {chunk.topics.map((topic, i) => (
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
          ))}
        </div>
      )}
    </div>
  );
}
