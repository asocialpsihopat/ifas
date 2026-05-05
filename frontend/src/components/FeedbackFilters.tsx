import { useSearchParams, useNavigate } from 'react-router-dom';
import { useEffect, useState } from 'react';

const YEARS = [2025, 2024, 2023, 2022];
const TYPE_OPTIONS = [
  { value: 'vibe', label: 'Vibe' },
  { value: 'praise', label: 'Praise' },
  { value: 'problem', label: 'Problem' },
  { value: 'solution', label: 'Solution' },
  { value: 'proposal', label: 'Proposal' },
];

export default function FeedbackFilters() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  
  // Initialize default type params on first visit if no type params exist
  const [initialized, setInitialized] = useState(false);
  
  useEffect(() => {
    if (initialized) return;
    
    // Check if no type params and no other filters
    const hasType = searchParams.has('type');
    const hasYear = searchParams.has('year');
    
    if (!hasType && !hasYear) {
      // First visit - set defaults: vibe unchecked, others checked
      const newParams = new URLSearchParams(searchParams);
      newParams.set('year', '2025');  // Default year
      newParams.delete('type');  // Clear any existing
      ['praise', 'problem', 'solution', 'proposal'].forEach(t => {
        newParams.append('type', t);
      });
      setSearchParams(newParams);
    } else if (!hasYear) {
      // Year is required, set default
      const newParams = new URLSearchParams(searchParams);
      newParams.set('year', '2025');
      setSearchParams(newParams);
    }
    
    setInitialized(true);
  }, [initialized, searchParams, setSearchParams]);

  const handleYearChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const newParams = new URLSearchParams(searchParams);
    newParams.set('year', e.target.value);
    newParams.set('page', '1');  // Reset page
    setSearchParams(newParams);
  };

  const handleTypeChange = (type: string, checked: boolean) => {
    const newParams = new URLSearchParams(searchParams);
    const currentTypes = searchParams.getAll('type');
    
    if (checked) {
      // Add type
      newParams.append('type', type);
    } else {
      // Remove type
      newParams.delete('type');
      currentTypes.filter(t => t !== type).forEach(t => newParams.append('type', t));
    }
    
    newParams.set('page', '1');  // Reset page
    setSearchParams(newParams);
  };

  const getSelectedTypes = (): string[] => {
    return searchParams.getAll('type');
  };

  const handleReset = () => {
    const newParams = new URLSearchParams();
    newParams.set('year', '2025');
    ['praise', 'problem', 'solution', 'proposal'].forEach(t => {
      newParams.append('type', t);
    });
    setSearchParams(newParams);
  };

  return (
    <div className="bg-white p-4 rounded-lg shadow-sm space-y-4">
      {/* Year Filter */}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Год *
        </label>
        <select
          value={searchParams.get('year') || '2025'}
          onChange={handleYearChange}
          className="w-full border border-gray-300 rounded px-3 py-2 text-sm"
        >
          {YEARS.map(year => (
            <option key={year} value={year}>{year}</option>
          ))}
        </select>
      </div>

      {/* Type Filters */}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Типы ответов
        </label>
        <div className="space-y-2">
          {TYPE_OPTIONS.map(({ value, label }) => {
            const checked = getSelectedTypes().includes(value);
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

      {/* Demographics - Placeholders */}
      <div className="pt-2 border-t">
        <p className="text-sm text-gray-500 mb-2">Демография (в разработке):</p>
        <div className="space-y-2">
          <input
            type="text"
            placeholder="Возраст (age)"
            disabled
            className="w-full border border-gray-200 rounded px-3 py-2 text-sm bg-gray-50"
          />
          <input
            type="text"
            placeholder="Сфера деятельности"
            disabled
            className="w-full border border-gray-200 rounded px-3 py-2 text-sm bg-gray-50"
          />
          <input
            type="text"
            placeholder="Должность"
            disabled
            className="w-full border border-gray-200 rounded px-3 py-2 text-sm bg-gray-50"
          />
          <label className="flex items-center gap-2 cursor-not-allowed">
            <input type="checkbox" disabled className="rounded" />
            <span className="text-sm text-gray-400">Первый раз</span>
          </label>
          <label className="flex items-center gap-2 cursor-not-allowed">
            <input type="checkbox" disabled className="rounded" />
            <span className="text-sm text-gray-400">Готов помочь</span>
          </label>
        </div>
      </div>

      {/* Reset Button */}
      <button
        onClick={handleReset}
        className="w-full bg-gray-100 text-gray-700 px-4 py-2 rounded text-sm hover:bg-gray-200 transition"
      >
        Сбросить фильтры
      </button>
    </div>
  );
}
