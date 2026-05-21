import { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import { getQuestion } from "../../api/adminClient";
import { useAppConfig, useChunkBadgeStyle } from "../../hooks/useAppConfig";

export default function AdminQuestionDetailPage() {
  const { config } = useAppConfig();
  const getBadgeStyle = useChunkBadgeStyle();
  const typeNames = config?.chunk_type_names || {};
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [typeFilter, setTypeFilter] = useState<string | undefined>();

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    getQuestion(Number(id), { type: typeFilter })
      .then(setData)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [id, typeFilter]);

  if (loading) return <p className="text-gray-500">Загрузка...</p>;
  if (!data) return <p className="text-red-500">Вопрос не найден</p>;

  const { question, chunks, chunk_counts, has_embedding } = data;

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-2xl font-bold">Вопрос #{question.id}</h1>
        <Link
          to="/admin/questions"
          className="text-sm text-blue-600 hover:underline"
        >
          ← К вопросам
        </Link>
      </div>

      <div className="bg-white rounded-lg border p-4 mb-4">
        <p className="text-gray-700 mb-2">{question.text}</p>
        <div className="text-xs text-gray-500 flex gap-4">
          <span>Cache hits: {question.cache_hits}</span>
          <span>Эмбеддинг: {has_embedding ? "✅" : "❌"}</span>
        </div>
      </div>

      {/* Filter tabs */}
      {chunk_counts && (
        <div className="flex flex-wrap gap-1 mb-4">
          {Object.entries(chunk_counts).map(([key, count]) => (
            <button
              key={key}
              onClick={() => setTypeFilter(key === "total" ? undefined : key)}
              className={`px-3 py-1 text-xs rounded border ${
                (key === "total" && !typeFilter) || typeFilter === key
                  ? "bg-blue-100 border-blue-300 text-blue-800"
                  : "bg-white border-gray-200 text-gray-600 hover:bg-gray-50"
              }`}
            >
              {typeNames[key] || key}: {count as number}
            </button>
          ))}
        </div>
      )}

      <h2 className="text-lg font-semibold mb-2">
        Похожие чанки ({chunks?.length || 0})
      </h2>
      {!chunks || chunks.length === 0 ? (
        <p className="text-gray-400 text-sm">Нет похожих чанков</p>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
          {chunks.map((item: any) => {
            const c = item.chunk;
            return (
              <div key={c.id} className="bg-white rounded-lg border p-3">
                <div className="flex items-center gap-2 mb-1">
                  <span className="text-xs font-mono text-gray-400">
                    #{c.id}
                  </span>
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
                    {typeNames[c.chunk_type] || c.chunk_type || "—"}
                  </span>
                  {c.sentiment != null && (
                    <span className="text-xs text-gray-500">
                      {c.sentiment.toFixed(3)}
                    </span>
                  )}
                  {item.similarity != null && (
                    <span className="text-xs text-purple-600 font-mono">
                      sim: {item.similarity}
                    </span>
                  )}
                </div>
                <p className="text-sm text-gray-700 whitespace-pre-wrap line-clamp-2">
                  {c.chunk_text || "—"}
                </p>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
