import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ChunkSortControls } from './ChunkSortControls';

describe('ChunkSortControls', () => {
  const mockOnChange = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('рендерит оба dropdown', () => {
    render(<ChunkSortControls sortBy="sentiment" sortOrder="asc" onChange={mockOnChange} />);

    const selects = screen.getAllByRole('combobox');
    expect(selects.length).toBe(2);
  });

  it('отображает текущие значения', () => {
    render(<ChunkSortControls sortBy="answered_at" sortOrder="desc" onChange={mockOnChange} />);

    const selects = screen.getAllByRole('combobox');
    expect(selects[0]).toHaveValue('answered_at');
    expect(selects[1]).toHaveValue('desc');
  });

  it('вызывает onChange при изменении поля сортировки', async () => {
    const user = userEvent.setup();
    render(<ChunkSortControls sortBy="sentiment" sortOrder="asc" onChange={mockOnChange} />);

    const selects = screen.getAllByRole('combobox');
    await user.selectOptions(selects[0], 'answered_at');

    expect(mockOnChange).toHaveBeenCalledWith('answered_at', 'asc');
  });

  it('вызывает onChange при изменении направления', async () => {
    const user = userEvent.setup();
    render(<ChunkSortControls sortBy="sentiment" sortOrder="asc" onChange={mockOnChange} />);

    const selects = screen.getAllByRole('combobox');
    await user.selectOptions(selects[1], 'desc');

    expect(mockOnChange).toHaveBeenCalledWith('sentiment', 'desc');
  });

  it('отображает метки сортировки', () => {
    render(<ChunkSortControls sortBy="sentiment" sortOrder="desc" onChange={mockOnChange} />);

    expect(screen.getByText('Сортировка:')).toBeInTheDocument();
    expect(screen.getByText('По сентименту')).toBeInTheDocument();
    expect(screen.getByText('По дате')).toBeInTheDocument();
  });
});
