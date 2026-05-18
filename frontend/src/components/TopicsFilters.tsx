import { useSearchParams } from 'react-router-dom';
import { useRef, useEffect } from 'react';
import { useAppConfig } from '../hooks/useAppConfig';
import { SentimentRangeSlider } from './SentimentRangeSlider';

const currentYear = new Date().getFullYear();
const YEAR_RANGE = new Set([
  currentYear, currentYear - 1, currentYear - 2, currentYear - 3,
]);
const YEARS = Array.from(YEAR_RANGE).sort((a, b) => b - a);

const DEFAULT_YEAR = currentYear;
const DEFAULT_TYPES = ['vibe', 'praise', 'problem', 'solution', 'proposal'];
const DEFAULT_SENTIMENT_MIN = -1;
const DEFAULT_SENTIMENT_MAX = 1;

export default function TopicsFilters() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialized = useRef(false);
  const { config } = useAppConfig();

  useEffect(() => {
    if (initialized.current) return;

    const hasType = searchParams.has('type');
    const hasYear = searchParams.has('year');
    const hasSentimentMin = searchParams.has('sentiment_min');
    const hasSentimentMax = searchParams.has('sentiment_max');

    const newParams = new URLSearchParams();

    if (!hasSentimentMin) newParams.set('sentiment_min', String(DEFAULT_SENTIMENT_MIN));
    if (!hasSentimentMax) newParams.set('sentiment_max', String(DEFAULT_SENTIMENT_MAX));

    if (!hasYear) {
      newParams.set('year', String(DEFAULT_YEAR));
    }

    if (!hasType) {
      DEFAULT_TYPES.forEach((t) => newParams.append('type', t));
    }

    if (newParams.toString()) {
      const mergedParams = new URLSearchParams(searchParams);
      newParams.forEach((value, key) => {
        if (!mergedParams.has(key)) {
          mergedParams.set(key, value);
        }
      });
      setSearchParams(mergedParams);
    }

    initialized.current = true;
  }, [searchParams, setSearchParams]);

  const selectedYear = parseInt(searchParams.get('year') || String(DEFAULT_YEAR)) || DEFAULT_YEAR;
  const selectedTypes = searchParams.getAll('type');
  const sentimentMin = parseFloat(searchParams.get('sentiment_min') || String(DEFAULT_SENTIMENT_MIN));
  const sentimentMax = parseFloat(searchParams.get('sentiment_max') || String(DEFAULT_SENTIMENT_MAX));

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
      currentTypes.filter((t) => t !== type).forEach((t) => newParams.append('type', t));
    }

    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  const handleSentimentChange = (min: number, max: number) => {
    const newParams = new URLSearchParams(searchParams);
    newParams.set('sentiment_min', String(min));
    newParams.set('sentiment_max', String(max));
    newParams.set('page', '1');
    setSearchParams(newParams);
  };

  const handleReset = () => {
    const newParams = new URLSearchParams();
    newParams.set('year', String(DEFAULT_YEAR));
    newParams.set('sentiment_min', String(DEFAULT_SENTIMENT_MIN));
    newParams.set('sentiment_max', String(DEFAULT_SENTIMENT_MAX));
    DEFAULT_TYPES.forEach((t) => newParams.append('type', t));
    setSearchParams(newParams);
  };

  const typeOptions = Object.entries(config.chunk_type_names).map(([value, label]) => ({
    value,
    label,
  }));

  return (
    <div className="bg-white p-4 rounded-lg shadow-sm space-y-4">
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">Год</label>
        <select
          value={selectedYear}
          onChange={handleYearChange}
          className="w-full border border-gray-300 rounded px-3 py-2 text-sm"
        >
          <option value="">Все года</option>
          {YEARS.map((year) => (
            <option key={year} value={year}>
              {year}
            </option>
          ))}
        </select>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700 mb-2">Типы чанков</label>
        <div className="space-y-2">
          {typeOptions.map(({ value, label }) => {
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
                  {config.chunk_type_emojis[value] || ''} {label}
                </span>
              </label>
            );
          })}
        </div>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700 mb-2">Эмоция</label>
        <SentimentRangeSlider
          min={sentimentMin}
          max={sentimentMax}
          onChange={handleSentimentChange}
          colors={config.sentiment}
        />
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
