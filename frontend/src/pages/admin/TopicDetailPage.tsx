import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getTopic } from "../../api/adminClient";
import { useAppConfig, useChunkBadgeStyle } from "../../hooks/useAppConfig";

const TABS = ["all", "praise", "problem", "proposal", "solution", "personal"];

export default function AdminTopicDetailPage() {
  const { config } = useAppConfig();
  const getBadgeStyle = useChunkBadgeStyle();
  const emojis = config?.chunk_type_emojis || {};
  const typeNames = config?.chunk_type_names || {};

  const { name } = useParams<{ name: string }>();
  const [typeFilter, setTypeFilter] = useState<string | undefined>();
  const [page, setPage] = useState(1);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-topic-detail', name, typeFilter, page],
    queryFn: () => getTopic(decodeURIComponent(name || ''), { type: typeFilter, page }),
    enabled: !!name,
    retry: 1,
  });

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
  if (!data) return <p className="text-red-500">Тема не найдена</p>;

  const decodedName = decodeURIComponent(name || "");
  const counts = data.counts_by_type || {};
  const chunks = data.chunks || [];

  const statCard = (label: string, value: any, sentiment?: number | null) => (
    <div className="bg-white rounded-lg border p-3 text-center">
      <div className="text-xs text-gray-500">{label}</div>
      <div
        className="text-lg font-bold mt-1"
        style={sentiment != null ? { color: getBadgeStyle("", sentiment).backgroundColor } : undefined}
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
            {t === "all" ? "Все" : `${typeEmoji(t)} ${typeLabel(t)}`}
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
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
          {chunks.map((c: any) => (
            <div key={c.id} className="bg-white rounded-lg border p-3">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-lg">{typeEmoji(c.chunk_type)}</span>
                <span className="text-xs font-mono text-gray-400">#{c.id}</span>
                <Link
                  to={`/admin/feedbacks/${c.feedback_id}`}
                  className="text-xs text-blue-600 hover:underline"
                >
                  Отзыв #{c.feedback_id}
                </Link>
                <span
                  className="px-2 py-0.5 rounded text-xs font-medium text-white"
                  style={{ backgroundColor: getBadgeStyle(c.chunk_type, c.sentiment).backgroundColor }}
                >
                  {typeLabel(c.chunk_type)}
                </span>
                {c.sentiment != null && (
                  <span
                    className="text-xs font-mono text-white px-1.5 py-0.5 rounded"
                    style={{ backgroundColor: getBadgeStyle("", c.sentiment).backgroundColor }}
                  >
                    {c.sentiment.toFixed(3)}
                  </span>
                )}
              </div>
              <p className="text-sm text-gray-700 whitespace-pre-wrap">
                {c.chunk_text || "—"}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}


