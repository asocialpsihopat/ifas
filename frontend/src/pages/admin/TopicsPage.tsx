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
    if (sort === field) setOrder(order === "asc" ? "desc" : "asc");
    else {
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

  if (loading) return <p className="text-gray-500">Загрузка...</p>;

  const topics = type ? data?.filtered_topics || [] : data?.topics || [];
  const pagination = type ? data?.filtered_pagination : data?.pagination;
  const totals = data?.totals;

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Темы</h1>

      {/* Tabs */}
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
              <th
                className="text-left py-2 px-3 cursor-pointer select-none"
                onClick={() => toggleSort("topic")}
              >
                Тема <SortIcon field="topic" />
              </th>
              <th
                className="text-right py-2 px-3 cursor-pointer select-none"
                onClick={() => toggleSort("count")}
              >
                Всего <SortIcon field="count" />
              </th>
              <th
                className="text-right py-2 px-3 cursor-pointer select-none"
                onClick={() => toggleSort("median_sentiment")}
              >
                Сентимент <SortIcon field="median_sentiment" />
              </th>
              <th className="text-right py-2 px-3">Похвала</th>
              <th className="text-right py-2 px-3">Проблема</th>
              <th className="text-right py-2 px-3">Предложение</th>
              <th className="text-right py-2 px-3">Решение</th>
              <th className="text-right py-2 px-3">Личное</th>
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
                <td className="text-right py-2 px-3 font-mono">{t.count}</td>
                <td className="text-right py-2 px-3 font-mono">
                  {t.median_sentiment?.toFixed(3) ?? "—"}
                </td>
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
