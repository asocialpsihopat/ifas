import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { getFeedbacks } from "../../api/adminClient";

export default function AdminFeedbacksPage() {
  const [feedbacks, setFeedbacks] = useState<any[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [sort, setSort] = useState("id");
  const [order, setOrder] = useState("asc");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    getFeedbacks({ page, sort, order })
      .then((data) => {
        setFeedbacks(data.items || []);
        setTotal(data.pagination?.total || 0);
        setTotalPages(data.pagination?.total_pages || 1);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [page, sort, order]);

  const toggleSort = (field: string) => {
    if (sort === field) {
      setOrder(order === "asc" ? "desc" : "asc");
    } else {
      setSort(field);
      setOrder("asc");
    }
  };

  const SortIcon = ({ field }: { field: string }) => {
    if (sort !== field) return <span className="text-gray-300 ml-1">↕</span>;
    return (
      <span className="text-blue-600 ml-1">{order === "asc" ? "↑" : "↓"}</span>
    );
  };

  const SortableHeader = ({ field, children }: { field: string; children: React.ReactNode }) => (
    <th
      className="text-left py-2 px-3 cursor-pointer select-none whitespace-nowrap"
      onClick={() => toggleSort(field)}
    >
      {children} <SortIcon field={field} />
    </th>
  );

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Отзывы</h1>
      <p className="text-sm text-gray-500 mb-4">Всего: {total}</p>

      {loading ? (
        <p className="text-gray-500">Загрузка...</p>
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="border-b bg-gray-50">
                  <SortableHeader field="id">ID</SortableHeader>
                  <th className="text-left py-2 px-3 whitespace-nowrap">Заголовок</th>
                  <th className="text-left py-2 px-3 whitespace-nowrap">Год</th>
                  <th className="text-left py-2 px-3">Сентимент</th>
                  <th className="text-left py-2 px-3">Статус</th>
                  <SortableHeader field="chunks_count">Чанков</SortableHeader>
                  <SortableHeader field="response_length">Символов</SortableHeader>
                  <SortableHeader field="created_at">Дата</SortableHeader>
                  <th className="text-left py-2 px-3">Батч</th>
                  <th className="text-left py-2 px-3">Действия</th>
                </tr>
              </thead>
              <tbody>
                {feedbacks.map((fb: any) => (
                  <tr key={fb.id} className="border-b hover:bg-gray-50">
                    <td className="py-2 px-3 font-mono">{fb.id}</td>
                    <td className="py-2 px-3 max-w-xs truncate">{fb.headlines || "—"}</td>
                    <td className="py-2 px-3">{fb.year}</td>
                    <td className="py-2 px-3">
                      <span
                        className="px-2 py-0.5 rounded text-xs font-mono"
                        style={{
                          backgroundColor: sentimentColor(fb.overall_sentiment),
                          color: "#fff",
                        }}
                      >
                        {fb.overall_sentiment != null
                          ? fb.overall_sentiment.toFixed(2)
                          : "—"}
                      </span>
                    </td>
                    <td className="py-2 px-3">
                      <span
                        className={`px-2 py-0.5 rounded text-xs ${
                          fb.processing_stage === "completed"
                            ? "bg-green-100 text-green-800"
                            : fb.processing_stage === "stage1"
                              ? "bg-yellow-100 text-yellow-800"
                              : fb.processing_stage === "stage2"
                                ? "bg-blue-100 text-blue-800"
                                : "bg-gray-100 text-gray-800"
                        }`}
                      >
                        {fb.processing_stage || "—"}
                      </span>
                    </td>
                    <td className="py-2 px-3 font-mono">{fb.chunks_count ?? "—"}</td>
                    <td className="py-2 px-3 font-mono">{fb.chars_count ?? "—"}</td>
                    <td className="py-2 px-3 text-xs">
                      {fb.created_at
                        ? new Date(fb.created_at).toLocaleDateString("ru-RU")
                        : "—"}
                    </td>
                    <td className="py-2 px-3 font-mono text-xs">
                      {fb.batch_id ? (
                        <Link
                          to={`/admin/batches/${fb.batch_id}`}
                          className="text-blue-600 hover:underline"
                        >
                          {fb.batch_id}
                        </Link>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="py-2 px-3">
                      <Link
                        to={`/admin/feedbacks/${fb.id}`}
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

          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-2 mt-4">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page <= 1}
                className="px-3 py-1 border rounded text-sm disabled:opacity-50"
              >
                ← Назад
              </button>
              <span className="text-sm text-gray-600">
                {page} / {totalPages}
              </span>
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page >= totalPages}
                className="px-3 py-1 border rounded text-sm disabled:opacity-50"
              >
                Вперед →
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}

function sentimentColor(val: number | null | undefined): string {
  if (val == null) return "#6b7280";
  const t = Math.max(-1, Math.min(1, val));
  const r = t > 0 ? Math.round(34 + (1 - t) * 221) : 239;
  const g = t > 0 ? Math.round(197 - (1 - t) * 197) : Math.round(68 + (1 + t) * 68);
  const b = t > 0 ? 94 : Math.round(68 + (1 + t) * 68);
  return `rgb(${r}, ${g}, ${b})`;
}
