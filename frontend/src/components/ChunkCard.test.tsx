import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { ChunkCard } from './ChunkCard';
import { BrowserRouter } from 'react-router-dom';

const defaultColors = {
  positive: '#22c55e',
  neutral: '#6b7280',
  negative: '#ef4444',
};

const defaultChunkTypeNames = {
  praise: 'Похвала',
  problem: 'Проблема',
  solution: 'Решение',
  proposal: 'Предложение',
  vibe: 'Атмосфера',
};

const defaultChunkTypeEmojis: Record<string, string> = {
  vibe: '✨',
  praise: '👏',
  problem: '😡',
  solution: '🛠️',
  proposal: '💡',
};

const mockChunk = {
  id: 1,
  text: 'Отличная организация мероприятия, всё было на высшем уровне',
  chunk_type: 'praise',
  sentiment: 0.8,
  topics: ['Организация', 'Мероприятие'],
  feedback_id: 100,
  position: 0,
  start_char: 0,
  end_char: 25,
  answered_at: '2024-01-15T10:30:00Z',
  answer: {
    answer_text: 'Мне очень понравилась организация мероприятия, всё было на высшем уровне. Отдельное спасибо организаторам!',
    headline: 'Превосходно!',
    sentiment: 0.9,
    detailed_topics: ['Организация', 'Мероприятие'],
  },
};

const renderWithRouter = (component: React.ReactElement) => {
  return render(<BrowserRouter>{component}</BrowserRouter>);
};

describe('ChunkCard', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('отображает текст чанка', () => {
    renderWithRouter(
      <ChunkCard chunk={mockChunk} colors={defaultColors} chunkTypeNames={defaultChunkTypeNames} chunkTypeEmojis={defaultChunkTypeEmojis} />
    );

    expect(screen.getByText(/Отличная организация/)).toBeInTheDocument();
  });

  it('отображает emoji типа чанка', () => {
    renderWithRouter(
      <ChunkCard chunk={mockChunk} colors={defaultColors} chunkTypeNames={defaultChunkTypeNames} chunkTypeEmojis={defaultChunkTypeEmojis} />
    );

    expect(screen.getByText('👏')).toBeInTheDocument();
  });

  it('отображает название типа чанка', () => {
    renderWithRouter(
      <ChunkCard chunk={mockChunk} colors={defaultColors} chunkTypeNames={defaultChunkTypeNames} chunkTypeEmojis={defaultChunkTypeEmojis} />
    );

    expect(screen.getByText('Похвала')).toBeInTheDocument();
  });

  it('отображает значение сентимента', () => {
    renderWithRouter(
      <ChunkCard chunk={mockChunk} colors={defaultColors} chunkTypeNames={defaultChunkTypeNames} chunkTypeEmojis={defaultChunkTypeEmojis} />
    );

    expect(screen.getByText('+0.80')).toBeInTheDocument();
  });

  it('отображает теги чанка', () => {
    renderWithRouter(
      <ChunkCard chunk={mockChunk} colors={defaultColors} chunkTypeNames={defaultChunkTypeNames} chunkTypeEmojis={defaultChunkTypeEmojis} />
    );

    expect(screen.getByText('Организация')).toBeInTheDocument();
    expect(screen.getByText('Мероприятие')).toBeInTheDocument();
  });

  it('отображает ссылку на отзыв', () => {
    renderWithRouter(
      <ChunkCard chunk={mockChunk} colors={defaultColors} chunkTypeNames={defaultChunkTypeNames} chunkTypeEmojis={defaultChunkTypeEmojis} />
    );

    const link = screen.getByRole('link', { name: /Отзыв #100/ });
    expect(link).toHaveAttribute('href', '/feedback/100');
  });

  it('обрезает длинный текст с кнопкой развернуть', () => {
    const longChunk = {
      ...mockChunk,
      text: 'А'.repeat(250),
    };

    renderWithRouter(
      <ChunkCard chunk={longChunk} colors={defaultColors} chunkTypeNames={defaultChunkTypeNames} chunkTypeEmojis={defaultChunkTypeEmojis} />
    );

    expect(screen.getByText('Развернуть')).toBeInTheDocument();
  });

  it('показывает кнопку свернуть для развёрнутого текста', async () => {
    const longChunk = {
      ...mockChunk,
      text: 'А'.repeat(250),
    };

    renderWithRouter(
      <ChunkCard chunk={longChunk} colors={defaultColors} chunkTypeNames={defaultChunkTypeNames} chunkTypeEmojis={defaultChunkTypeEmojis} />
    );

    expect(screen.queryByText('Свернуть')).not.toBeInTheDocument();
  });

  it('отображает разные emoji для разных типов', () => {
    const problemChunk = { ...mockChunk, chunk_type: 'problem', sentiment: -0.5 };
    renderWithRouter(
      <ChunkCard chunk={problemChunk} colors={defaultColors} chunkTypeNames={defaultChunkTypeNames} chunkTypeEmojis={defaultChunkTypeEmojis} />
    );

    expect(screen.getByText('😡')).toBeInTheDocument();
    expect(screen.getByText('Проблема')).toBeInTheDocument();
  });
});
