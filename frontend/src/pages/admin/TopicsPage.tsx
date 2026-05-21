import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getTopics } from "../../api/adminClient";
import { useAppConfig, useChunkBadgeStyle } from "../../hooks/useAppConfig";
import SortableHeader from "../../components/SortableHeader";
import AdminPagination from "../../components/AdminPagination";

const TYPE_KEYS = ["praise", "problem", "proposal", "solution", "personal"];

export default function AdminTopicsPage() {
  const { config } = useAppConfig();
  const getBadgeStyle = useChunkBadgeStyle();
  const emojis = config?.chunk_type_emojis || {};
  const typeNames = config?.chunk_type_names || {};

  const [type, setType] = useState<string | undefined>();
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState("count");
  const [order, setOrder] = useState("desc");

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-topics', type, page, sort, order],
    queryFn: () => getTopics({ type, page, sort, order }),
    placeholderData: (prev) => prev,
    retry: 1,
  });

  const toggleSort = (field: string) => {
    if (sort === field) {
      setOrder(order === "asc" ? "desc" : "asc");
    } else {
      setSort(field);
      setOrder("desc");
      setPage(1);
    }
  };

  function typeLabel(key: string): string {
    return typeNames[key] || key;
  }

  function typeEmoji(key: string): string {
    return emojis[key] || "";
  }

  if (isLoading) return <p className="text-gray-500">Загрузка...</p>;
  if (isError) return (
    <div className="text-center py-8">
      <p className="text-red-500 mb-4">{error instanceof Error ? error.message : 'Ошибка загрузки'}</p>
      <button onClick={() => refetch()} className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 text-sm">
        Попробовать снова
      </button>
    </div>
  );

  const topics = type ? data?.filtered_topics || [] : data?.topics || [];
  const pagination = type ? data?.filtered_pagination : data?.pagination;
  const totals = data?.totals;

  const visibleTypeKeys = type ? [type] : TYPE_KEYS;

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Темы</h1>

      <div className="flex flex-wrap gap-1 mb-4 border-b">
        {["all", ...TYPE_KEYS].map((t) => (
          <button
            key={t}
            onClick={() => {
              setType(t === "all" ? undefined : t);
              setPage(1);
            }}
            className={`px-3 py-2 text-sm border-b-2 transition-colors ${
              (t === "all" && !type) || type === t
                ? "border-blue-500 text-blue-600"
                : "border-transparent text-gray-500 hover:text-gray-700"
            }`}
          >
            {t === "all" ? "Все" : `${typeEmoji(t)} ${typeLabel(t)}`}
            {totals && t !== "all" && (
              <span className="ml-1 text-xs text-gray-400">
                ({(totals as unknown as Record<string, number>)[t] || 0})
              </span>
            )}
          </button>
        ))}
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-sm border-collapse">
          <thead>
            <tr className="border-b bg-gray-50">
              <SortableHeader field="topic" currentSort={sort} currentOrder={order} onToggle={toggleSort}>Тема</SortableHeader>
              <SortableHeader field="count" currentSort={sort} currentOrder={order} onToggle={toggleSort}>Всего</SortableHeader>
              <SortableHeader field="median_sentiment" currentSort={sort} currentOrder={order} onToggle={toggleSort}>Медиана</SortableHeader>
              {visibleTypeKeys.map((k) => (
                <SortableHeader key={k} field={k} currentSort={sort} currentOrder={order} onToggle={toggleSort}>
                  {typeEmoji(k)} {typeLabel(k)}
                </SortableHeader>
              ))}
            </tr>
          </thead>
          <tbody>
            {topics.map((t: any) => (
                <tr key={t.topic} className="border-b hover:bg-gray-50">
                  <td className="py-2 px-3">
                    <Link
                      to={`/admin/topics/${encodeURIComponent(t.topic)}`}
                      className="text-blue-600 hover:underline"
                    >
                      {t.topic}
                    </Link>
                  </td>
                  <td className="text-right py-2 px-3">
                    <span
                      className="inline-block px-2 py-0.5 rounded text-xs font-medium text-white"
                      style={{ backgroundColor: getBadgeStyle("", t.median_sentiment).backgroundColor }}
                    >
                      {t.count}
                    </span>
                  </td>
                  <td className="text-right py-2 px-3">
                    <span
                      className="inline-block px-2 py-0.5 rounded text-xs font-medium text-white"
                      style={{ backgroundColor: getBadgeStyle("", t.median_sentiment).backgroundColor }}
                    >
                      {t.median_sentiment?.toFixed(3) ?? "—"}
                    </span>
                  </td>
                  {visibleTypeKeys.map((k) => {
                    const count = t[k] ?? 0;
                    const perKey = `${k}_median_sentiment`;
                    const sentiment = t[perKey] ?? null;
                    return (
                      <td key={k} className="text-right py-2 px-3">
                        {count > 0 ? (
                          <Link
                            to={`/admin/topics/${encodeURIComponent(t.topic)}?type=${k}`}
                            className="inline-block px-2 py-0.5 rounded text-xs font-medium text-white hover:opacity-80"
                            style={{ backgroundColor: getBadgeStyle("", sentiment).backgroundColor }}
                          >
                            {count}
                          </Link>
                        ) : (
                          <span
                            className="inline-block px-2 py-0.5 rounded text-xs font-medium text-white"
                            style={{ backgroundColor: "#6b7280" }}
                          >
                            0
                          </span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
        </table>
      </div>

      {pagination && <AdminPagination page={page} totalPages={pagination.total_pages} onPageChange={setPage} />}
    </div>
  );
}
