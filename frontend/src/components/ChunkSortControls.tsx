import './ChunkSortControls.css';

interface ChunkSortControlsProps {
  sortBy: 'sentiment' | 'answered_at';
  sortOrder: 'asc' | 'desc';
  onChange: (sortBy: 'sentiment' | 'answered_at', sortOrder: 'asc' | 'desc') => void;
}

export function ChunkSortControls({ sortBy, sortOrder, onChange }: ChunkSortControlsProps) {
  const handleSortByChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    onChange(e.target.value as 'sentiment' | 'answered_at', sortOrder);
  };

  const handleSortOrderChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    onChange(sortBy, e.target.value as 'asc' | 'desc');
  };

  const isDesc = sortOrder === 'desc';

  return (
    <div className="chunk-sort-controls">
      <span className="sort-label">Сортировка:</span>
      <select
        value={sortBy}
        onChange={handleSortByChange}
        className="sort-select"
      >
        <option value="sentiment">По сентименту</option>
        <option value="answered_at">По дате</option>
      </select>
      <select
        value={sortOrder}
        onChange={handleSortOrderChange}
        className="sort-select"
      >
        <option value="desc">{isDesc ? '↓' : '↑'} {isDesc ? 'Сначала негативные' : 'Сначала позитивные'}</option>
        <option value="asc">{isDesc ? '↑' : '↓'} {isDesc ? 'Сначала позитивные' : 'Сначала негативные'}</option>
      </select>
    </div>
  );
}
