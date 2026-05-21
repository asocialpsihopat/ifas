import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getFeedbacks } from "../../api/adminClient";
import { useChunkBadgeStyle } from "../../hooks/useAppConfig";
import { STAGE_EMOJIS } from "../../config/statusColors";
import SortableHeader from "../../components/SortableHeader";
import AdminPagination from "../../components/AdminPagination";

export default function AdminFeedbacksPage() {
  const getBadgeStyle = useChunkBadgeStyle();
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState("id");
  const [order, setOrder] = useState("asc");

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-feedbacks', page, sort, order],
    queryFn: () => getFeedbacks({ page, sort, order }),
    placeholderData: (prev) => prev,
    retry: 1,
  });

  const feedbacks = data?.items || [];
  const total = data?.pagination?.total || 0;
  const totalPages = data?.pagination?.total_pages || 1;

  const toggleSort = (field: string) => {
    if (sort === field) {
      setOrder(order === "asc" ? "desc" : "asc");
    } else {
      setSort(field);
      setOrder("asc");
      setPage(1);
    }
  };

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Отзывы</h1>
      <p className="text-sm text-gray-500 mb-4">Всего: {total}</p>

      {isLoading ? (
        <p className="text-gray-500">Загрузка...</p>
      ) : isError ? (
        <div className="text-center py-8">
          <p className="text-red-500 mb-4">{error instanceof Error ? error.message : 'Ошибка загрузки'}</p>
          <button onClick={() => refetch()} className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 text-sm">
            Попробовать снова
          </button>
        </div>
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="border-b bg-gray-50">
                  <th className="text-left py-2 px-3">✅</th>
                  <SortableHeader field="id" currentSort={sort} currentOrder={order} onToggle={toggleSort}>ID</SortableHeader>
                  <th className="text-left py-2 px-3">📊</th>
                  <th className="text-left py-2 px-3">📝</th>
                  <th className="text-left py-2 px-3">Статус</th>
                  <SortableHeader field="chunks_count" currentSort={sort} currentOrder={order} onToggle={toggleSort}>Чанков</SortableHeader>
                  <SortableHeader field="response_length" currentSort={sort} currentOrder={order} onToggle={toggleSort}>Символов</SortableHeader>
                  <SortableHeader field="answered_at" currentSort={sort} currentOrder={order} onToggle={toggleSort}>Дата ответа</SortableHeader>
                  <th className="text-left py-2 px-3">Батч</th>
                  <th className="text-left py-2 px-3 whitespace-nowrap">Заголовок</th>
                  <th className="text-left py-2 px-3">Темы</th>
                </tr>
              </thead>
              <tbody>
                {feedbacks.map((fb: any) => {
                  const topics = fb.topics
                    ? fb.topics.split(", ").filter(Boolean)
                    : [];
                  return (
                    <tr key={fb.id} className="border-b hover:bg-gray-50">
                      <td className="py-2 px-3 text-center">
                        {fb.is_processed ? (
                          <span title="Обработан">✅</span>
                        ) : (
                          <span title="В обработке">⏳</span>
                        )}
                      </td>
                      <td className="py-2 px-3 font-mono">
                        <Link
                          to={`/admin/feedbacks/${fb.id}`}
                          className="text-gray-900 hover:text-gray-600 no-underline"
                        >
                          {fb.id}
                        </Link>
                      </td>
                      <td className="py-2 px-3">
                        <span
                          className="px-2 py-0.5 rounded text-xs font-mono text-white"
                          style={{
                            backgroundColor: getBadgeStyle(
                              "",
                              fb.overall_sentiment
                            ).backgroundColor,
                          }}
                        >
                          {fb.overall_sentiment != null
                            ? fb.overall_sentiment.toFixed(2)
                            : "—"}
                        </span>
                      </td>
                      <td className="py-2 px-3">
                        {fb.is_detailed != null ? (
                          <span
                            title={fb.is_detailed ? "Развёрнуто" : "Кратко"}
                          >
                            {fb.is_detailed ? "✅" : "❌"}
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="py-2 px-3 text-center">
                        <span title={fb.processing_stage || "—"}>
                          {STAGE_EMOJIS[fb.processing_stage] || "❓"}
                        </span>
                      </td>
                      <td className="py-2 px-3 font-mono">
                        {fb.chunks_count ?? "—"}
                      </td>
                      <td className="py-2 px-3 font-mono">
                        {fb.chars_count ?? "—"}
                      </td>
                      <td className="py-2 px-3 text-xs">
                        {fb.answered_at
                          ? new Date(fb.answered_at).toLocaleDateString("ru-RU")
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
                      <td className="py-2 px-3 max-w-md">
                        {fb.headlines ? (
                          <Link
                            to={`/admin/feedbacks/${fb.id}`}
                            className="text-gray-900 hover:text-gray-600 no-underline"
                          >
                            {fb.headlines}
                          </Link>
                        ) : (
                          <Link
                            to={`/admin/feedbacks/${fb.id}`}
                            className="text-gray-400 hover:text-gray-600 no-underline"
                          >
                            —
                          </Link>
                        )}
                      </td>
                      <td className="py-2 px-3">
                        <div className="space-y-0.5">
                          {topics.length > 0 ? (
                            topics.map((t: string) => (
                              <div
                                key={t}
                                className="text-xs bg-blue-100 text-blue-800 px-1.5 py-0.5 rounded truncate max-w-[200px]"
                              >
                                {t}
                              </div>
                            ))
                          ) : (
                            <span className="text-gray-400">—</span>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <AdminPagination page={page} totalPages={totalPages} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}


