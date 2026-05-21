import type { FallbackProps } from 'react-error-boundary';

export default function ErrorFallback({ error, resetErrorBoundary }: FallbackProps) {
  const err = error as Error | null;
  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <div className="max-w-md p-8 bg-white rounded-lg shadow-md border">
        <h2 className="text-xl font-bold text-red-600 mb-2">Что-то пошло не так</h2>
        <p className="text-sm text-gray-600 mb-4">
          {err?.message || 'Неизвестная ошибка'}
        </p>
        <details className="mb-4">
          <summary className="text-xs text-gray-500 cursor-pointer">Технические детали</summary>
          <pre className="mt-2 text-xs bg-gray-100 p-2 rounded overflow-auto max-h-32">
            {err?.stack || '—'}
          </pre>
        </details>
        <button
          onClick={resetErrorBoundary}
          className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 text-sm"
        >
          Попробовать снова
        </button>
      </div>
    </div>
  );
}
