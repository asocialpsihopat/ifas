import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { TagInput } from './TagInput';

describe('TagInput', () => {
  const mockOnTagsChange = vi.fn();
  const suggestions = ['Организация', 'Питание', 'Музыка', 'Звук', 'Сцена'];

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('рендерит пустой инпут', () => {
    render(<TagInput selectedTags={[]} onTagsChange={mockOnTagsChange} suggestions={suggestions} />);

    expect(screen.getByPlaceholderText('Добавить тег...')).toBeInTheDocument();
  });

  it('отображает выбранные теги как бейджи', () => {
    render(
      <TagInput
        selectedTags={['Организация', 'Музыка']}
        onTagsChange={mockOnTagsChange}
        suggestions={suggestions}
      />
    );

    expect(screen.getByText('Организация')).toBeInTheDocument();
    expect(screen.getByText('Музыка')).toBeInTheDocument();
  });

  it('показывает подсказки при вводе', async () => {
    const user = userEvent.setup();
    render(
      <TagInput selectedTags={[]} onTagsChange={mockOnTagsChange} suggestions={suggestions} />
    );

    const input = screen.getByPlaceholderText('Добавить тег...');
    await user.type(input, 'Орг');

    expect(screen.getByText('Организация')).toBeInTheDocument();
  });

  it('фильтрует подсказки по вводу', async () => {
    const user = userEvent.setup();
    render(
      <TagInput selectedTags={[]} onTagsChange={mockOnTagsChange} suggestions={suggestions} />
    );

    const input = screen.getByPlaceholderText('Добавить тег...');
    await user.type(input, 'С');

    expect(screen.getByText('Сцена')).toBeInTheDocument();
    expect(screen.queryByText('Звук')).not.toBeInTheDocument();
  });

  it('скрывает уже выбранные теги из подсказок', async () => {
    const user = userEvent.setup();
    const { container } = render(
      <TagInput
        selectedTags={['Организация']}
        onTagsChange={mockOnTagsChange}
        suggestions={suggestions}
      />
    );

    const input = container.querySelector('.tag-input') as HTMLElement;
    await user.type(input, 'Орг');

    const suggestionsList = container.querySelector('.tag-suggestions');
    expect(suggestionsList).toBeNull();
  });

  it('добавляет тег при клике на подсказку', async () => {
    const user = userEvent.setup();
    render(
      <TagInput selectedTags={[]} onTagsChange={mockOnTagsChange} suggestions={suggestions} />
    );

    const input = screen.getByPlaceholderText('Добавить тег...');
    await user.type(input, 'Орг');

    const suggestion = screen.getByText('Организация');
    await user.click(suggestion);

    expect(mockOnTagsChange).toHaveBeenCalledWith(['Организация']);
  });

  it('удаляет тег по клику на крестик', async () => {
    const user = userEvent.setup();
    render(
      <TagInput
        selectedTags={['Организация', 'Музыка']}
        onTagsChange={mockOnTagsChange}
        suggestions={suggestions}
      />
    );

    const removeButtons = screen.getAllByRole('button', { name: /Удалить тег/ });
    await user.click(removeButtons[0]);

    expect(mockOnTagsChange).toHaveBeenCalledWith(['Музыка']);
  });

  it('не добавляет дубликаты', async () => {
    const user = userEvent.setup();
    const { container } = render(
      <TagInput
        selectedTags={['Организация']}
        onTagsChange={mockOnTagsChange}
        suggestions={suggestions}
      />
    );

    const input = container.querySelector('.tag-input') as HTMLElement;
    await user.type(input, 'Орг');

    // Already-selected tags are hidden from suggestions, so no way to duplicate
    const suggestionsList = container.querySelector('.tag-suggestions');
    expect(suggestionsList).toBeNull();
    expect(mockOnTagsChange).not.toHaveBeenCalled();
  });
});
