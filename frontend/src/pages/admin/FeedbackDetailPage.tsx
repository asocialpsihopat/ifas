import { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import {
  getFeedback,
  deleteFeedback,
  rechunkFeedback,
  retryStage2,
  regenerateChunkEmbedding,
} from "../../api/adminClient";

export default function AdminFeedbackDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState<string | null>(null);

  const load = () => {
    if (!id) return;
    setLoading(true);
    getFeedback(Number(id))
      .then(setData)
      .catch(console.error)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [id]);

  const handleAction = async (action: string, fn: () => Promise<any>) => {
    if (!confirm(`Выполнить действие: ${action}?`)) return;
    try {
      const result = await fn();
      setMessage(result.message || "Готово");
      load();
    } catch (e: any) {
      setMessage(`Ошибка: ${e.message}`);
    }
  };

  if (loading) return <p className="text-gray-500">Загрузка...</p>;
  if (!data) return <p className="text-red-500">Отзыв не найден</p>;

  const fb = data.feedback;
  const answers = data.answers || [];
  const chunks = data.chunks || [];
  const questionsMap = data.questions_map || {};
  const emojis = data.emojis || {};

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-2xl font-bold">Отзыв #{fb.id}</h1>
        <Link
          to="/admin/feedbacks"
          className="text-sm text-blue-600 hover:underline"
        >
          ← К списку
        </Link>
      </div>

      {message && (
        <div className="mb-4 p-3 bg-blue-50 border border-blue-200 rounded text-sm text-blue-800">
          {message}
        </div>
      )}

      {/* Info Card */}
      <div className="bg-white rounded-lg border p-4 mb-4 grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
        <div>
          <span className="text-gray-500">Год:</span> {fb.year ?? "—"}
        </div>
        <div>
          <span className="text-gray-500">Возраст:</span> {fb.age ?? "—"}
        </div>
        <div>
          <span className="text-gray-500">Деятельность:</span>{" "}
          {fb.occupation ?? "—"}
        </div>
        <div>
          <span className="text-gray-500">Должность:</span> {fb.position ?? "—"}
        </div>
        <div>
          <span className="text-gray-500">Впервые:</span>{" "}
          {fb.first_time ? "Да" : "Нет"}
        </div>
        <div>
          <span className="text-gray-500">Сентимент:</span>{" "}
          {fb.overall_sentiment?.toFixed(3) ?? "—"}
        </div>
        <div>
          <span className="text-gray-500">Статус:</span>{" "}
          {fb.processing_stage ?? "—"}
        </div>
        <div>
          <span className="text-gray-500">Чанков:</span>{" "}
          {fb.chunks_count ?? "—"}
        </div>
      </div>

      {/* Actions */}
      <div className="flex flex-wrap gap-2 mb-4">
        <button
          onClick={() =>
            handleAction("переразбиение", () => rechunkFeedback(fb.id))
          }
          className="px-3 py-1.5 bg-yellow-100 text-yellow-800 rounded text-sm hover:bg-yellow-200"
        >
          Переразбить
        </button>
        <button
          onClick={() =>
            handleAction("повтор Stage 2", () => retryStage2(fb.id))
          }
          className="px-3 py-1.5 bg-blue-100 text-blue-800 rounded text-sm hover:bg-blue-200"
        >
          Повторить Stage 2
        </button>
        <button
          onClick={() => handleAction("удаление", () => deleteFeedback(fb.id))}
          className="px-3 py-1.5 bg-red-100 text-red-800 rounded text-sm hover:bg-red-200"
        >
          Удалить
        </button>
      </div>

      {/* Answers */}
      <h2 className="text-lg font-semibold mb-2">Ответы</h2>
      {answers.length === 0 ? (
        <p className="text-gray-400 text-sm mb-4">Нет ответов</p>
      ) : (
        <div className="space-y-3 mb-4">
          {answers.map((a: any) => (
            <div key={a.id} className="bg-white rounded-lg border p-3">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-lg">
                  {emojis[a.question_type] || "📝"}
                </span>
                <span className="font-medium text-sm">
                  {questionsMap[a.question_type] || a.question_type}
                </span>
                {a.sentiment != null && (
                  <span className="text-xs text-gray-500">
                    sentiment: {a.sentiment.toFixed(3)}
                  </span>
                )}
              </div>
              <p className="text-sm text-gray-700 whitespace-pre-wrap">
                {a.answer_text || "—"}
              </p>
            </div>
          ))}
        </div>
      )}

      {/* Chunks */}
      <h2 className="text-lg font-semibold mb-2">Чанки ({chunks.length})</h2>
      {chunks.length === 0 ? (
        <p className="text-gray-400 text-sm">Нет чанков</p>
      ) : (
        <div className="space-y-2">
          {chunks.map((c: any) => (
            <div key={c.id} className="bg-white rounded-lg border p-3">
              <div className="flex items-center justify-between mb-1">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-mono text-gray-400">
                    #{c.id}
                  </span>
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
                    <span className="text-xs text-gray-500">
                      {c.sentiment.toFixed(3)}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs">{c.embedding_status || "—"}</span>
                  <button
                    onClick={() =>
                      handleAction(`регенерация эмбеддинга чанка ${c.id}`, () =>
                        regenerateChunkEmbedding(c.id),
                      )
                    }
                    className="text-xs text-blue-600 hover:underline"
                  >
                    Регенерировать
                  </button>
                </div>
              </div>
              <p className="text-sm text-gray-700 whitespace-pre-wrap line-clamp-3">
                {c.chunk_text || "—"}
              </p>
              {c.topics && c.topics.length > 0 && (
                <div className="flex flex-wrap gap-1 mt-1">
                  {c.topics.map((t: string) => (
                    <Link
                      key={t}
                      to={`/admin/topics/${encodeURIComponent(t)}`}
                      className="text-xs bg-gray-100 px-2 py-0.5 rounded hover:bg-gray-200 text-gray-700"
                    >
                      {t}
                    </Link>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
