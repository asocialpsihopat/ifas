import { useState } from 'react';
import type { ChunkItem } from '../types/feedback';
import { getChunkHighlightColor } from '../utils/colors';
import { getChunkTypeInfo } from '../utils/chunk';

interface ChunkSegment {
  text: string;
  chunk: ChunkItem | null;
}

function buildSegments(answerText: string, chunks: ChunkItem[]): ChunkSegment[] {
  const validChunks = chunks
    .filter(c => c.start_char != null && c.end_char != null)
    .map(c => ({ ...c, start_char: c.start_char!, end_char: c.end_char! }))
    .sort((a, b) => a.start_char - b.start_char);

  if (validChunks.length === 0) {
    return [{ text: answerText, chunk: null }];
  }

  const segments: ChunkSegment[] = [];
  let cursor = 0;

  for (const chunk of validChunks) {
    const start = Math.max(chunk.start_char, cursor);
    const end = Math.min(chunk.end_char, answerText.length);

    if (start > cursor) {
      segments.push({ text: answerText.slice(cursor, start), chunk: null });
    }

    if (end > start) {
      segments.push({ text: answerText.slice(start, end), chunk });
    }

    cursor = Math.max(cursor, end);
  }

  if (cursor < answerText.length) {
    segments.push({ text: answerText.slice(cursor), chunk: null });
  }

  return segments;
}

export default function ChunkHighlighter({
  answerText,
  chunks,
}: {
  answerText: string;
  chunks: ChunkItem[];
}) {
  const [hoveredChunkId, setHoveredChunkId] = useState<number | null>(null);

  const segments = buildSegments(answerText, chunks);
  const hoveredChunk = chunks.find(c => c.id === hoveredChunkId);

  const hasHighlights = segments.some(s => s.chunk !== null);
  if (!hasHighlights) {
    return <div className="text-sm text-gray-900 whitespace-pre-wrap">{answerText}</div>;
  }

  return (
    <div className="relative">
      <div className="text-sm text-gray-900 whitespace-pre-wrap">
        {segments.map((seg, idx) =>
          seg.chunk ? (
            <span
              key={idx}
              className="rounded px-0.5 cursor-pointer transition-colors"
              style={{
                backgroundColor: hoveredChunkId === seg.chunk?.id
                  ? getChunkHighlightColor(seg.chunk.chunk_type, seg.chunk.sentiment)
                  : 'transparent',
              }}
              onMouseEnter={() => seg.chunk && setHoveredChunkId(seg.chunk.id)}
              onMouseLeave={() => setHoveredChunkId(null)}
            >
              {seg.text}
            </span>
          ) : (
            <span key={idx}>{seg.text}</span>
          ),
        )}
      </div>

      {hoveredChunk && (
        <div className="absolute z-20 left-0 top-full mt-1 w-72 bg-white border rounded-lg shadow-lg p-3 pointer-events-none">
          <div className="flex items-center gap-2 mb-2">
            <span className="text-lg">{getChunkTypeInfo(hoveredChunk.chunk_type).emoji}</span>
            <span className="text-sm font-medium text-gray-800">
              {getChunkTypeInfo(hoveredChunk.chunk_type).label}
            </span>
            <span
              className="text-xs px-2 py-0.5 rounded font-medium text-white"
              style={{ backgroundColor: getChunkHighlightColor(hoveredChunk.chunk_type, hoveredChunk.sentiment).replace('0.25', '1') }}
            >
              {(hoveredChunk.sentiment ?? 0) >= 0 ? '+' : ''}{(hoveredChunk.sentiment ?? 0).toFixed(2)}
            </span>
          </div>
          {hoveredChunk.topics.length > 0 && (
            <div className="flex flex-wrap gap-1">
              {hoveredChunk.topics.map((topic, i) => (
                <span key={i} className="inline-block bg-blue-100 text-blue-800 text-xs px-2 py-0.5 rounded">
                  {topic}
                </span>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
