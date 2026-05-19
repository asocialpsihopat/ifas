import { useSearchParams } from 'react-router-dom';
import { useEffect, useState, useMemo } from 'react';
import { useAppConfig } from '../hooks/useAppConfig';
import { SentimentRangeSlider } from './SentimentRangeSlider';

function parseSentiment(value: string | null, fallback: number): number {
  if (value === null) return fallback;
  const n = parseFloat(value);
  return isNaN(n) ? fallback : n;
}

export default function FeedbackFilters() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { config } = useAppConfig();
  const [initialized, setInitialized] = useState(false);

  const DEFAULT_YEAR = config.default_year;
  const YEARS = useMemo(() => {
    const cy = DEFAULT_YEAR;
    return [cy, cy - 1, cy - 2, cy - 3].filter((y, i, a) => a.indexOf(y) === i).sort((a, b) => b - a);
  }, [DEFAULT_YEAR]);
  
  useEffect(() => {
    if (initialized) return;
    
    const hasType = searchParams.has('type');
    const hasYear = searchParams.has('year');
    
    const defaultYear = String(DEFAULT_YEAR);

    if (!hasType && !hasYear) {
      const newParams = new URLSearchParams(searchParams);
      newParams.set('year', defaultYear);
      newParams.delete('type');
      ['praise', 'problem', 'solution', 'proposal'].forEach(t => {
        newParams.append('type', t);
      });
      setSearchParams(newParams);
    } else if (!hasYear) {
      const newParams = new URLSearchParams(searchParams);
      newParams.set('year', defaultYear);
      setSearchParams(newParams);
    }
    
    setInitialized(true);
  }, [initialized, searchParams, setSearchParams, DEFAULT_YEAR]);

  const handleYearChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const newParams = new URLSearchParams(searchParams);
    newParams.set('year', e.target.value);
    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  const handleTypeChange = (type: string, checked: boolean) => {
    const newParams = new URLSearchParams(searchParams);
    const currentTypes = searchParams.getAll('type');
    
    if (checked) {
      newParams.append('type', type);
    } else {
      newParams.delete('type');
      currentTypes.filter(t => t !== type).forEach(t => newParams.append('type', t));
    }
    
    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  const handleSentimentChange = (sMin: number, sMax: number) => {
    const newParams = new URLSearchParams(searchParams);
    if (sMin > -1) {
      newParams.set('sentiment_min', String(sMin));
    } else {
      newParams.delete('sentiment_min');
    }
    if (sMax < 1) {
      newParams.set('sentiment_max', String(sMax));
    } else {
      newParams.delete('sentiment_max');
    }
    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  const handleSortByChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const newParams = new URLSearchParams(searchParams);
    newParams.set('sort_by', e.target.value);
    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  const handleSortOrderChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const newParams = new URLSearchParams(searchParams);
    newParams.set('sort_order', e.target.value);
    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  const getSelectedTypes = (): string[] => searchParams.getAll('type');
  const sortBy = searchParams.get('sort_by') || 'answered_at';
  const sortOrder = searchParams.get('sort_order') || 'desc';
  const sentimentMin = parseSentiment(searchParams.get('sentiment_min'), -1);
  const sentimentMax = parseSentiment(searchParams.get('sentiment_max'), 1);

  const handleReset = () => {
    const newParams = new URLSearchParams();
    newParams.set('year', String(DEFAULT_YEAR));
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
          value={searchParams.get('year') || String(DEFAULT_YEAR)}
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
          {Object.entries(config.chunk_type_names).map(([value, label]) => {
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
                  {config.chunk_type_emojis[value] || ''} {label}
                </span>
              </label>
            );
          })}
        </div>
      </div>

      {/* Sentiment Filter */}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Общий сентимент
        </label>
        <SentimentRangeSlider
          min={sentimentMin}
          max={sentimentMax}
          onChange={handleSentimentChange}
          colors={config.sentiment}
        />
      </div>

      {/* Sort Controls */}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Сортировка
        </label>
        <div className="flex gap-2">
          <select
            value={sortBy}
            onChange={handleSortByChange}
            className="flex-1 border border-gray-300 rounded px-3 py-2 text-sm min-w-0"
          >
            <option value="answered_at">По дате</option>
            <option value="overall_sentiment">По сентименту</option>
            <option value="response_length">По размеру</option>
          </select>
          <select
            value={sortOrder}
            onChange={handleSortOrderChange}
            className="flex-1 border border-gray-300 rounded px-3 py-2 text-sm min-w-0"
          >
            <option value="desc">↓ {sortBy === 'answered_at' ? 'Сначала новые' : sortBy === 'response_length' ? 'Сначала длинные' : 'Сначала позитивные'}</option>
            <option value="asc">↑ {sortBy === 'answered_at' ? 'Сначала старые' : sortBy === 'response_length' ? 'Сначала короткие' : 'Сначала негативные'}</option>
          </select>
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
