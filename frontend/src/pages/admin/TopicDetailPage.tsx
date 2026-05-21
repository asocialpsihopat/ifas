import { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import { getTopic } from "../../api/adminClient";

const TABS = ["all", "praise", "problem", "proposal", "solution", "personal"];
const TAB_LABELS: Record<string, string> = {
  all: "Все",
  praise: "Похвала",
  problem: "Проблема",
  proposal: "Предложение",
  solution: "Решение",
  personal: "Личное",
};
const CHUNK_EMOJIS: Record<string, string> = {
  praise: "👍",
  problem: "⚠️",
  proposal: "💭",
  solution: "💡",
  personal: "👤",
};

function sentimentBg(val: number | null | undefined): string {
  if (val == null) return "#6b7280";
  const t = Math.max(-1, Math.min(1, val));
  const r = t > 0 ? Math.round(34 + (1 - t) * 221) : 239;
  const g = t > 0 ? Math.round(197 - (1 - t) * 197) : Math.round(68 + (1 + t) * 68);
  const b = t > 0 ? 94 : Math.round(68 + (1 + t) * 68);
  return `rgb(${r}, ${g}, ${b})`;
}

export default function AdminTopicDetailPage() {
  const { name } = useParams<{ name: string }>();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [typeFilter, setTypeFilter] = useState<string | undefined>();
  const [page, setPage] = useState(1);

  useEffect(() => {
    if (!name) return;
    setLoading(true);
    getTopic(decodeURIComponent(name), { type: typeFilter, page })
      .then(setData)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [name, typeFilter, page]);

  if (loading) return <p className="text-gray-500">Загрузка...</p>;
  if (!data) return <p className="text-red-500">Тема не найдена</p>;

  const decodedName = decodeURIComponent(name || "");
  const counts = data.counts_by_type || {};
  const chunks = data.chunks || [];

  const statCard = (label: string, value: any, sentiment?: number | null) => (
    <div className="bg-white rounded-lg border p-3 text-center">
      <div className="text-xs text-gray-500">{label}</div>
      <div
        className="text-lg font-bold mt-1"
        style={sentiment != null ? { color: sentimentBg(sentiment) } : undefined}
      >
        {sentiment != null ? value?.toFixed(3) : value ?? "—"}
      </div>
    </div>
  );

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-2xl font-bold">{decodedName}</h1>
        <Link to="/admin/topics" className="text-sm text-blue-600 hover:underline">
          ← К темам
        </Link>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-4">
        {statCard("Всего чанков", data.total)}
        {statCard("Уникальных отзывов", data.unique_feedbacks)}
        {statCard("Средний сентимент", data.avg_sentiment, data.avg_sentiment)}
        {statCard("Мин. сентимент", data.min_sentiment, data.min_sentiment)}
        {statCard("Макс. сентимент", data.max_sentiment, data.max_sentiment)}
      </div>

      <div className="flex flex-wrap gap-1 mb-4 border-b">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => {
              setTypeFilter(t === "all" ? undefined : t);
              setPage(1);
            }}
            className={`px-3 py-2 text-sm border-b-2 transition-colors ${
              (t === "all" && !typeFilter) || typeFilter === t
                ? "border-blue-500 text-blue-600"
                : "border-transparent text-gray-500 hover:text-gray-700"
            }`}
          >
            {TAB_LABELS[t]}
            {t !== "all" && (
              <span className="ml-1 text-xs text-gray-400">
                ({counts[t] || 0})
              </span>
            )}
          </button>
        ))}
      </div>

      <h2 className="text-lg font-semibold mb-2">Чанки ({chunks.length})</h2>
      {chunks.length === 0 ? (
        <p className="text-gray-400 text-sm">Нет чанков</p>
      ) : (
        <div className="space-y-2">
          {chunks.map((c: any) => (
            <div key={c.id} className="bg-white rounded-lg border p-3">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-lg">{CHUNK_EMOJIS[c.chunk_type] || "📝"}</span>
                <span className="text-xs font-mono text-gray-400">#{c.id}</span>
                <Link
                  to={`/admin/feedbacks/${c.feedback_id}`}
                  className="text-xs text-blue-600 hover:underline"
                >
                  Отзыв #{c.feedback_id}
                </Link>
                <span
                  className={`px-2 py-0.5 rounded text-xs font-medium ${
                    c.chunk_type === "praise"
                      ? "bg-green-100 text-green-800"
                      : c.chunk_type === "problem"
                        ? "bg-red-100 text-red-800"
                        : c.chunk_type === "proposal"
                          ? "bg-blue-100 text-blue-800"
                          : c.chunk_type === "solution"
                            ? "bg-purple-100 text-purple-800"
                            : c.chunk_type === "personal"
                              ? "bg-orange-100 text-orange-800"
                              : "bg-gray-100"
                  }`}
                >
                  {c.chunk_type || "—"}
                </span>
                {c.sentiment != null && (
                  <span
                    className="text-xs font-mono text-white px-1.5 py-0.5 rounded"
                    style={{ backgroundColor: sentimentBg(c.sentiment) }}
                  >
                    {c.sentiment.toFixed(3)}
                  </span>
                )}
              </div>
              <p className="text-sm text-gray-700 whitespace-pre-wrap line-clamp-3">
                {c.chunk_text || "—"}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
