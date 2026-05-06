import { useSearchParams } from 'react-router-dom';
import { useRef, useEffect } from 'react';

const YEARS = [2025, 2024, 2023, 2022];
const TYPE_OPTIONS = [
  { value: 'praise', label: 'Praise' },
  { value: 'problem', label: 'Problem' },
  { value: 'solution', label: 'Solution' },
  { value: 'proposal', label: 'Proposal' },
  { value: 'vibe', label: 'Vibe' },
];

const DEFAULT_YEAR = 2025;
const DEFAULT_TYPES = ['praise', 'problem', 'solution', 'proposal'];

export default function TopicsFilters() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialized = useRef(false);

  useEffect(() => {
    if (initialized.current) return;

    const hasType = searchParams.has('type');
    const hasYear = searchParams.has('year');

    if (!hasType && !hasYear) {
      const newParams = new URLSearchParams();
      newParams.set('year', String(DEFAULT_YEAR));
      DEFAULT_TYPES.forEach(t => newParams.append('type', t));
      setSearchParams(newParams);
    } else if (!hasYear) {
      const newParams = new URLSearchParams(searchParams);
      newParams.set('year', String(DEFAULT_YEAR));
      setSearchParams(newParams);
    }

    initialized.current = true;
  }, [searchParams, setSearchParams]);

  const selectedYear = parseInt(searchParams.get('year') || String(DEFAULT_YEAR)) || DEFAULT_YEAR;
  const selectedTypes = searchParams.getAll('type');

  const handleYearChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const newParams = new URLSearchParams(searchParams);
    newParams.set('year', e.target.value);
    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  const handleTypeChange = (type: string, checked: boolean) => {
    const newParams = new URLSearchParams(searchParams);
    const currentTypes = selectedTypes;

    if (checked) {
      newParams.append('type', type);
    } else {
      newParams.delete('type');
      currentTypes.filter(t => t !== type).forEach(t => newParams.append('type', t));
    }

    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  const handleReset = () => {
    const newParams = new URLSearchParams();
    newParams.set('year', String(DEFAULT_YEAR));
    DEFAULT_TYPES.forEach(t => newParams.append('type', t));
    setSearchParams(newParams);
  };

  return (
    <div className="bg-white p-4 rounded-lg shadow-sm space-y-4">
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Год
        </label>
        <select
          value={selectedYear}
          onChange={handleYearChange}
          className="w-full border border-gray-300 rounded px-3 py-2 text-sm"
        >
          <option value="">Все года</option>
          {YEARS.map(year => (
            <option key={year} value={year}>{year}</option>
          ))}
        </select>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Типы чанков
        </label>
        <div className="space-y-2">
          {TYPE_OPTIONS.map(({ value, label }) => {
            const checked = selectedTypes.includes(value);
            return (
              <label key={value} className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={(e) => handleTypeChange(value, e.target.checked)}
                  className="rounded border-gray-300"
                />
                <span className={`text-sm ${checked ? 'text-gray-900 font-medium' : 'text-gray-500'}`}>
                  {label}
                </span>
              </label>
            );
          })}
        </div>
      </div>

      <button
        onClick={handleReset}
        className="w-full bg-gray-100 text-gray-700 px-4 py-2 rounded text-sm hover:bg-gray-200 transition"
      >
        Сбросить фильтры
      </button>
    </div>
  );
}
