import { useParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { getBatch } from "../../api/adminClient";

export default function AdminBatchDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: batch, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-batch', id],
    queryFn: () => getBatch(Number(id)),
    enabled: !!id,
    retry: 1,
  });

  if (isLoading) return <p className="text-gray-500">Загрузка...</p>;
  if (isError) return (
    <div className="text-center py-8">
      <p className="text-red-500 mb-4">{error instanceof Error ? error.message : 'Ошибка загрузки'}</p>
      <button onClick={() => refetch()} className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 text-sm">
        Попробовать снова
      </button>
    </div>
  );
  if (!batch) return <p className="text-red-500">Батч не найден</p>;

  const chunkTypeNames = batch.chunk_type_names || {};

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-2xl font-bold">Батч #{batch.id}</h1>
        <Link
          to="/admin/batches"
          className="text-sm text-blue-600 hover:underline"
        >
          ← К списку
        </Link>
      </div>

      <div className="bg-white rounded-lg border p-4 mb-4 grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
        <div>
          <span className="text-gray-500">Стадия:</span> {batch.stage || "—"}
        </div>
        <div>
          <span className="text-gray-500">Статус:</span> {batch.status || "—"}
        </div>
        <div>
          <span className="text-gray-500">Модель:</span> {batch.model || "—"}
        </div>
        <div>
          <span className="text-gray-500">Отзывов:</span>{" "}
          {batch.batch_count ?? "—"}
        </div>
        <div>
          <span className="text-gray-500">Чанков:</span> {batch.total_chunks}
        </div>
        <div>
          <span className="text-gray-500">Prompt токены:</span>{" "}
          {batch.prompt_tokens?.toLocaleString() || "—"}
        </div>
        <div>
          <span className="text-gray-500">Completion токены:</span>{" "}
          {batch.completion_tokens?.toLocaleString() || "—"}
        </div>
        <div>
          <span className="text-gray-500">Reasoning токены:</span>{" "}
          {batch.reasoning_tokens?.toLocaleString() || "—"}
        </div>
        <div>
          <span className="text-gray-500">Всего токенов:</span>{" "}
          {batch.total_tokens?.toLocaleString() || "—"}
        </div>
        <div>
          <span className="text-gray-500">Стоимость:</span>{" "}
          {batch.cost != null ? `$${batch.cost.toFixed(6)}` : "—"}
        </div>
        <div>
          <span className="text-gray-500">Длительность:</span>{" "}
          {batch.duration_ms
            ? `${(batch.duration_ms / 1000).toFixed(2)}с`
            : "—"}
        </div>
        <div>
          <span className="text-gray-500">Создан:</span>{" "}
          {batch.created_at ? new Date(batch.created_at).toLocaleString() : "—"}
        </div>
      </div>

      {batch.reasoning_text && (
        <div className="bg-white rounded-lg border p-4 mb-4">
          <h3 className="font-semibold mb-2">Reasoning текст</h3>
          <div className="text-xs text-gray-600 prose prose-sm max-w-none max-h-40 overflow-y-auto">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {batch.reasoning_text}
            </ReactMarkdown>
          </div>
        </div>
      )}

      <h2 className="text-lg font-semibold mb-2">
        Отзывы в батче ({batch.feedbacks?.length || 0})
      </h2>
      {!batch.feedbacks || batch.feedbacks.length === 0 ? (
        <p className="text-gray-400 text-sm">Нет отзывов</p>
      ) : (
        <div className="space-y-3">
          {batch.feedbacks.map((fb: any) => {
            const chunks = batch.feedback_chunks?.[String(fb.id)] || [];
            return (
              <div key={fb.id} className="bg-white rounded-lg border p-3">
                <div className="flex items-center justify-between mb-2">
                  <Link
                    to={`/admin/feedbacks/${fb.id}`}
                    className="font-mono text-blue-600 hover:underline text-sm"
                  >
                    Отзыв #{fb.id}
                  </Link>
                  <span className="text-xs text-gray-500">
                    {chunks.length} чанков
                  </span>
                </div>
                {chunks.length > 0 && (
                  <div className="space-y-1">
                    {chunks.map((c: any) => (
                      <details
                        key={c.id}
                        className="text-xs border rounded p-2"
                      >
                        <summary className="cursor-pointer text-gray-600">
                          Чанк #{c.id} — {chunkTypeNames[c.chunk_type] || c.chunk_type || "—"} — sentiment:{" "}
                          {c.sentiment?.toFixed(3) ?? "—"}
                        </summary>
                        <p className="mt-1 text-gray-700 whitespace-pre-wrap">
                          {c.chunk_text || "—"}
                        </p>
                        {c.reasoning_text && (
                          <pre className="mt-1 text-gray-500 text-xs whitespace-pre-wrap">
                            {c.reasoning_text}
                          </pre>
                        )}
                      </details>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
