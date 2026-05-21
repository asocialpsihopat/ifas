import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { getTopics } from "../../api/adminClient";
import { useAppConfig, useChunkBadgeStyle } from "../../hooks/useAppConfig";

const TYPE_KEYS = ["praise", "problem", "proposal", "solution", "personal"];

export default function AdminTopicsPage() {
  const { config } = useAppConfig();
  const getBadgeStyle = useChunkBadgeStyle();
  const emojis = config?.chunk_type_emojis || {};
  const typeNames = config?.chunk_type_names || {};

  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [type, setType] = useState<string | undefined>();
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState("count");
  const [order, setOrder] = useState("desc");

  useEffect(() => {
    setLoading(true);
    getTopics({ type, page, sort, order })
      .then(setData)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [type, page, sort, order]);

  const toggleSort = (field: string) => {
    if (sort === field) {
      setOrder(order === "asc" ? "desc" : "asc");
    } else {
      setSort(field);
      setOrder("desc");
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
      className="text-right py-2 px-3 cursor-pointer select-none whitespace-nowrap"
      onClick={() => toggleSort(field)}
    >
      {children} <SortIcon field={field} />
    </th>
  );

  function typeLabel(key: string): string {
    return typeNames[key] || key;
  }

  function typeEmoji(key: string): string {
    return emojis[key] || "";
  }

  if (loading) return <p className="text-gray-500">Загрузка...</p>;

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
                ({totals[t] || 0})
              </span>
            )}
          </button>
        ))}
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-sm border-collapse">
          <thead>
            <tr className="border-b bg-gray-50">
              <SortableHeader field="topic">Тема</SortableHeader>
              <SortableHeader field="count">Всего</SortableHeader>
              <SortableHeader field="median_sentiment">Медиана</SortableHeader>
              {visibleTypeKeys.map((k) => (
                <SortableHeader key={k} field={k}>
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

      {pagination && pagination.total_pages > 1 && (
        <div className="flex items-center justify-center gap-2 mt-4">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page <= 1}
            className="px-3 py-1 border rounded text-sm disabled:opacity-50"
          >
            ← Назад
          </button>
          <span className="text-sm text-gray-600">
            {page} / {pagination.total_pages}
          </span>
          <button
            onClick={() =>
              setPage((p) => Math.min(pagination.total_pages, p + 1))
            }
            disabled={page >= pagination.total_pages}
            className="px-3 py-1 border rounded text-sm disabled:opacity-50"
          >
            Вперед →
          </button>
        </div>
      )}
    </div>
  );
}
