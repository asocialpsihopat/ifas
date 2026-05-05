import { useSearchParams, useNavigate } from 'react-router-dom';

interface PaginationProps {
  total: number;
  page: number;
  per_page: number;
}

export default function Pagination({ total, page, per_page }: PaginationProps) {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const totalPages = Math.ceil(total / per_page);

  if (totalPages <= 1) return null;

  const handlePageChange = (newPage: number) => {
    const newParams = new URLSearchParams(searchParams);
    newParams.set('page', String(newPage));
    setSearchParams(newParams);
  };

  return (
    <div className="flex items-center justify-center gap-2 py-4">
      <button
        onClick={() => handlePageChange(page - 1)}
        disabled={page <= 1}
        className="px-3 py-2 text-sm border rounded hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
      >
        Назад
      </button>

      <div className="flex items-center gap-1">
        {Array.from({ length: totalPages }, (_, i) => i + 1).map((p) => (
          <button
            key={p}
            onClick={() => handlePageChange(p)}
            className={`w-10 h-10 rounded text-sm ${
              p === page ? 'bg-blue-600 text-white' : 'hover:bg-gray-100 text-gray-700'
            }`}
          >
            {p}
          </button>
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
