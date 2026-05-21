import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getBatches } from "../../api/adminClient";
import { BATCH_STATUS_COLORS } from "../../config/statusColors";

export default function AdminBatchesPage() {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-batches'],
    queryFn: () => getBatches(),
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
  if (!data) return <p className="text-red-500">Ошибка загрузки</p>;

  const { items: batches, total, summary } = data;

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Батчи</h1>
      <p className="text-sm text-gray-500 mb-4">Всего: {total}</p>

      {summary && (
        <div className="bg-white rounded-lg border p-4 mb-4 grid grid-cols-2 md:grid-cols-5 gap-4 text-sm">
          <div>
            <span className="text-gray-500">Батчей:</span>{" "}
            {summary.batches_count}
          </div>
          <div>
            <span className="text-gray-500">Отзывов:</span>{" "}
            {summary.total_feedbacks}
          </div>
          <div>
            <span className="text-gray-500">Чанков:</span>{" "}
            {summary.total_chunks}
          </div>
          <div>
            <span className="text-gray-500">Токенов:</span>{" "}
            {summary.tokens_stats?.sum?.toFixed(0) || "—"}
          </div>
          <div>
            <span className="text-gray-500">Стоимость:</span> $
            {summary.cost_stats?.sum?.toFixed(4) || "—"}
          </div>
        </div>
      )}

      <div className="overflow-x-auto">
        <table className="w-full text-sm border-collapse">
          <thead>
            <tr className="border-b bg-gray-50">
              <th className="text-left py-2 px-3">ID</th>
              <th className="text-left py-2 px-3">Стадия</th>
              <th className="text-left py-2 px-3">Статус</th>
              <th className="text-left py-2 px-3">Отзывов</th>
              <th className="text-left py-2 px-3">Чанков</th>
              <th className="text-left py-2 px-3">Токены</th>
              <th className="text-left py-2 px-3">Стоимость</th>
              <th className="text-left py-2 px-3">Время</th>
              <th className="text-left py-2 px-3">Создан</th>
              <th className="text-left py-2 px-3">Действия</th>
            </tr>
          </thead>
          <tbody>
            {batches.map((b: any) => (
              <tr key={b.id} className="border-b hover:bg-gray-50">
                <td className="py-2 px-3 font-mono">{b.id}</td>
                <td className="py-2 px-3">{b.stage || "—"}</td>
                <td className="py-2 px-3">
                  <span
                    className={`px-2 py-0.5 rounded text-xs ${
                      BATCH_STATUS_COLORS[b.status]?.bg ?? "bg-gray-100"
                    } ${BATCH_STATUS_COLORS[b.status]?.text ?? "text-gray-800"}`}
                  >
                    {b.status || "—"}
                  </span>
                </td>
                <td className="py-2 px-3">{b.batch_count ?? "—"}</td>
                <td className="py-2 px-3">{b.total_chunks}</td>
                <td className="py-2 px-3 font-mono text-xs">
                  {b.total_tokens?.toLocaleString() ?? "—"}
                </td>
                <td className="py-2 px-3">
                  {b.cost != null ? `$${b.cost.toFixed(4)}` : "—"}
                </td>
                <td className="py-2 px-3">
                  {b.duration_ms
                    ? `${(b.duration_ms / 1000).toFixed(1)}с`
                    : "—"}
                </td>
                <td className="py-2 px-3 text-xs">
                  {b.created_at ? new Date(b.created_at).toLocaleString() : "—"}
                </td>
                <td className="py-2 px-3">
                  <Link
                    to={`/admin/batches/${b.id}`}
                    className="text-blue-600 hover:underline text-xs"
                  >
                    Подробнее
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
