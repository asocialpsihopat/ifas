import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import ChunkHighlighter from '../components/ChunkHighlighter';
import type { ChunkItem } from '../types/feedback';

const renderComponent = (answerText: string, chunks: ChunkItem[]) => {
  return render(<ChunkHighlighter answerText={answerText} chunks={chunks} />);
};

describe('ChunkHighlighter', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('рендерит текст без подсветки, если чанков нет', () => {
    const { container } = renderComponent('Простой текст без чанков', []);
    expect(container.textContent).toContain('Простой текст без чанков');
  });

  it('подсвечивает один чанк в тексте', () => {
    const chunks: ChunkItem[] = [{
      id: 1,
      chunk_type: 'praise',
      text: 'круто',
      sentiment: 0.8,
      topics: ['тема'],
      start_char: 10,
      end_char: 15,
    }];

    const { container } = renderComponent('Это очень круто работает', chunks);
    const highlighted = container.querySelector('span.cursor-pointer');
    expect(highlighted).toBeInTheDocument();
    expect(highlighted?.textContent).toBe('круто');
  });

  it('не применяет подсветку к чанкам с null позициями', () => {
    const chunks: ChunkItem[] = [{
      id: 1,
      chunk_type: 'praise',
      text: 'круто',
      sentiment: 0.8,
      topics: [],
      start_char: null,
      end_char: null,
    }];

    const { container } = renderComponent('Это очень круто работает', chunks);
    const highlighted = container.querySelector('span[style*="rgba"]');
    expect(highlighted).not.toBeInTheDocument();
    expect(screen.getByText('Это очень круто работает')).toBeInTheDocument();
  });

  it('корректно обрабатывает пересекающиеся чанки', () => {
    const chunks: ChunkItem[] = [
      {
        id: 1,
        chunk_type: 'praise',
        text: 'очень круто',
        sentiment: 0.5,
        topics: [],
        start_char: 4,
        end_char: 15,
      },
      {
        id: 2,
        chunk_type: 'problem',
        text: 'круто',
        sentiment: -0.3,
        topics: [],
        start_char: 10,
        end_char: 15,
      },
    ];

    const { container } = renderComponent('Это очень круто работает', chunks);
    expect(container.textContent).toContain('работает');
  });

  it('рендерит текст с несколькими отдельными чанками', () => {
    const chunks: ChunkItem[] = [
      {
        id: 1,
        chunk_type: 'praise',
        text: 'хорошо',
        sentiment: 0.7,
        topics: [],
        start_char: 0,
        end_char: 6,
      },
      {
        id: 2,
        chunk_type: 'problem',
        text: 'плохо',
        sentiment: -0.5,
        topics: [],
        start_char: 12,
        end_char: 17,
      },
    ];

    const { container } = renderComponent('хорошо и не плохо', chunks);
    const highlighted = container.querySelectorAll('span.cursor-pointer');
    expect(highlighted.length).toBe(2);
  });
});
