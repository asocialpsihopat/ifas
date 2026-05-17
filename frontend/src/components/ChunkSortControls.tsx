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
  const isByDate = sortBy === 'answered_at';

  const labelDesc = isByDate ? 'Сначала новые' : 'Сначала негативные';
  const labelAsc = isByDate ? 'Сначала старые' : 'Сначала позитивные';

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
        <option value="desc">{isDesc ? '↓' : '↑'} {isDesc ? labelDesc : labelAsc}</option>
        <option value="asc">{isDesc ? '↑' : '↓'} {isDesc ? labelAsc : labelDesc}</option>
      </select>
    </div>
  );
}
