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
                  <th
                    className="text-left py-2 px-3 cursor-pointer select-none"
                    onClick={() => toggleSort("id")}
                  >
                    ID <SortIcon field="id" />
                  </th>
                  <th className="text-left py-2 px-3">Год</th>
                  <th className="text-left py-2 px-3">Сентимент</th>
                  <th className="text-left py-2 px-3">Статус</th>
                  <th className="text-left py-2 px-3">Чанков</th>
                  <th className="text-left py-2 px-3">Батч</th>
                  <th className="text-left py-2 px-3">Действия</th>
                </tr>
              </thead>
              <tbody>
                {feedbacks.map((fb: any) => (
                  <tr key={fb.id} className="border-b hover:bg-gray-50">
                    <td className="py-2 px-3 font-mono">{fb.id}</td>
                    <td className="py-2 px-3">{fb.year}</td>
                    <td className="py-2 px-3">
                      {fb.overall_sentiment != null
                        ? fb.overall_sentiment.toFixed(2)
                        : "—"}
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
                    <td className="py-2 px-3">{fb.chunks_count ?? "—"}</td>
                    <td className="py-2 px-3 font-mono text-xs">
                      {fb.batch_id ?? "—"}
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

          {/* Pagination */}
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
