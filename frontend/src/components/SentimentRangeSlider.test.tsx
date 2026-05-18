import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { SentimentRangeSlider } from './SentimentRangeSlider';

const defaultColors = {
  positive: '#22c55e',
  neutral: '#6b7280',
  negative: '#ef4444',
  labels: {
    positive: '😍',
    neutral: '😐',
    negative: '😡',
  },
};

describe('SentimentRangeSlider', () => {
  const mockOnChange = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('рендерит emoji-метки', () => {
    render(
      <SentimentRangeSlider min={-1} max={1} onChange={mockOnChange} colors={defaultColors} />
    );

    expect(screen.getByText('😡')).toBeInTheDocument();
    expect(screen.getByText('😐')).toBeInTheDocument();
    expect(screen.getByText('😍')).toBeInTheDocument();
  });

  it('отображает текущие значения сентимента', () => {
    render(
      <SentimentRangeSlider min={-0.5} max={0.8} onChange={mockOnChange} colors={defaultColors} />
    );

    expect(screen.getByText('-0.5')).toBeInTheDocument();
    expect(screen.getByText('+0.8')).toBeInTheDocument();
  });

  it('вызывает onChange при изменении значения', async () => {
    const user = userEvent.setup();
    render(
      <SentimentRangeSlider min={-1} max={1} onChange={mockOnChange} colors={defaultColors} />
    );

    const thumbs = screen.getAllByRole('slider');
    expect(thumbs.length).toBe(2);

    await user.click(thumbs[0]);
    await user.keyboard('[ArrowRight]');

    expect(mockOnChange).toHaveBeenCalled();
  });

  it('отображает значения с правильными знаками', () => {
    render(
      <SentimentRangeSlider min={0} max={0.5} onChange={mockOnChange} colors={defaultColors} />
    );

    expect(screen.getByText('+0.0')).toBeInTheDocument();
    expect(screen.getByText('+0.5')).toBeInTheDocument();
  });
});
