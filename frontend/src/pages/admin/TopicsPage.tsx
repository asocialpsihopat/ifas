import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { getTopics } from "../../api/adminClient";

const TABS = ["all", "praise", "problem", "proposal", "solution", "personal"];
const TAB_LABELS: Record<string, string> = {
  all: "Все",
  praise: "Похвала",
  problem: "Проблема",
  proposal: "Предложение",
  solution: "Решение",
  personal: "Личное",
};

function sentimentBg(val: number | null | undefined): string {
  if (val == null) return "#6b7280";
  const t = Math.max(-1, Math.min(1, val));
  const r = t > 0 ? Math.round(34 + (1 - t) * 221) : 239;
  const g = t > 0 ? Math.round(197 - (1 - t) * 197) : Math.round(68 + (1 + t) * 68);
  const b = t > 0 ? 94 : Math.round(68 + (1 + t) * 68);
  return `rgb(${r}, ${g}, ${b})`;
}

function countBadge(count: number, sentiment: number | null | undefined) {
  return (
    <span
      className="inline-block px-2 py-0.5 rounded text-xs font-medium text-white"
      style={{ backgroundColor: sentimentBg(sentiment) }}
    >
      {count}
    </span>
  );
}

export default function AdminTopicsPage() {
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

  if (loading) return <p className="text-gray-500">Загрузка...</p>;

  const topics = type ? data?.filtered_topics || [] : data?.topics || [];
  const pagination = type ? data?.filtered_pagination : data?.pagination;
  const totals = data?.totals;

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Темы</h1>

      <div className="flex flex-wrap gap-1 mb-4 border-b">
        {TABS.map((t) => (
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
            {TAB_LABELS[t]}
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
              <SortableHeader field="praise">👍 Похвала</SortableHeader>
              <SortableHeader field="problem">⚠️ Проблема</SortableHeader>
              <SortableHeader field="proposal">💭 Предложение</SortableHeader>
              <SortableHeader field="solution">💡 Решение</SortableHeader>
              <SortableHeader field="personal">👤 Личное</SortableHeader>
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
                <td className="text-right py-2 px-3">{countBadge(t.count, t.median_sentiment)}</td>
                <td className="text-right py-2 px-3">{countBadge(t.median_sentiment ?? 0, t.median_sentiment)}</td>
                <td className="text-right py-2 px-3">{t.praise || "—"}</td>
                <td className="text-right py-2 px-3">{t.problem || "—"}</td>
                <td className="text-right py-2 px-3">{t.proposal || "—"}</td>
                <td className="text-right py-2 px-3">{t.solution || "—"}</td>
                <td className="text-right py-2 px-3">{t.personal || "—"}</td>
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
