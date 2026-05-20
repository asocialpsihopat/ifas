import { useSearchParams } from 'react-router-dom';

interface PaginationProps {
  total: number;
  page: number;
  per_page: number;
  paramName?: string;
}

function getPageNumbers(currentPage: number, totalPages: number): (number | string)[] {
  if (totalPages <= 7) {
    return Array.from({ length: totalPages }, (_, i) => i + 1);
  }

  const pages: (number | string)[] = [];

  const windowStart = Math.max(2, currentPage - 1);
  const windowEnd = Math.min(totalPages - 1, currentPage + 1);

  pages.push(1);

  if (windowStart > 2) {
    pages.push('...');
  }

  for (let p = windowStart; p <= windowEnd; p++) {
    if (p > 1 && p < totalPages) {
      pages.push(p);
    }
  }

  if (windowEnd < totalPages - 1) {
    pages.push('...');
  }

  if (totalPages > 1) {
    pages.push(totalPages);
  }

  return pages;
}

export default function Pagination({ total, page, per_page, paramName = 'page' }: PaginationProps) {
  const [searchParams, setSearchParams] = useSearchParams();

  const totalPages = Math.ceil(total / per_page);

  if (totalPages <= 1) return null;

  const handlePageChange = (newPage: number) => {
    const newParams = new URLSearchParams(searchParams);
    newParams.set(paramName, String(newPage));
    setSearchParams(newParams);
  };

  const pageNumbers = getPageNumbers(page, totalPages);

  return (
    <div className="flex flex-wrap items-center justify-center gap-2 py-4">
      <button
        onClick={() => handlePageChange(page - 1)}
        disabled={page <= 1}
        className="px-3 py-2 text-sm border rounded hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
      >
        Назад
      </button>

      <div className="flex flex-wrap items-center justify-center gap-1">
        {pageNumbers.map((p, idx) => (
          typeof p === 'number' ? (
            <button
              key={p}
              onClick={() => handlePageChange(p)}
              className={`min-w-[2.5rem] h-10 px-2 rounded text-sm ${
                p === page ? 'bg-blue-600 text-white' : 'hover:bg-gray-100 text-gray-700'
              }`}
            >
              {p}
            </button>
          ) : (
            <span key={`ellipsis-${idx}`} className="px-2 text-gray-400">
              {p}
            </span>
          )
        ))}

        <span className="text-sm text-gray-500 ml-2">
          Страница {page} из {totalPages}
        </span>
      </div>

      <button
        onClick={() => handlePageChange(page + 1)}
        disabled={page >= totalPages}
        className="px-3 py-2 text-sm border rounded hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
      >
        Вперёд
      </button>
    </div>
  );
}
