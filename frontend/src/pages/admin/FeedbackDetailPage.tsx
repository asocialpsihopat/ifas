import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  getFeedback,
  deleteFeedback,
  rechunkFeedback,
  retryStage2,
  regenerateChunkEmbedding,
} from "../../api/adminClient";
import { useChunkBadgeStyle } from "../../hooks/useAppConfig";

export default function AdminFeedbackDetailPage() {
  const getBadgeStyle = useChunkBadgeStyle();
  const { id } = useParams<{ id: string }>();
  const [message, setMessage] = useState<string | null>(null);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-feedback-detail', id],
    queryFn: () => getFeedback(Number(id)),
    enabled: !!id,
    retry: 1,
  });

  const handleAction = async (action: string, fn: () => Promise<any>) => {
    if (!confirm(`Выполнить действие: ${action}?`)) return;
    try {
      const result = await fn();
      setMessage(result.message || "Готово");
      refetch();
    } catch (e: any) {
      setMessage(`Ошибка: ${e.message}`);
    }
  };

  if (isLoading) return <p className="text-gray-500">Загрузка...</p>;
  if (isError) return (
    <div className="text-center py-8">
      <p className="text-red-500 mb-4">{error instanceof Error ? error.message : 'Ошибка загрузки'}</p>
      <button onClick={() => refetch()} className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 text-sm">
        Попробовать снова
      </button>
    </div>
  );
  if (!data) return <p className="text-red-500">Отзыв не найден</p>;

  const fb = data.feedback;
  const answers = data.answers || [];
  const chunks = data.chunks || [];
  const questionsMap = data.questions_map || {};
  const chunkTypeNames = data.chunk_type_names || {};
  const emojis = data.emojis || {};
  const topics = fb.topics
    ? fb.topics.split(", ").filter(Boolean)
    : [];

  function chunkTypeLabel(type: string): string {
    return chunkTypeNames[type] || type;
  }

  function chunkTypeEmoji(type: string): string {
    return emojis[type] || "📝";
  }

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

      {/* Headline */}
      {fb.headlines && (
        <div className="mb-4">
          <div className="text-xs text-gray-400 mb-1">Заголовок</div>
          <div className="text-lg font-medium text-gray-900">
            {fb.headlines}
          </div>
        </div>
      )}

      {/* Main topics */}
      {topics.length > 0 && (
        <div className="mb-4">
          <div className="text-xs text-gray-400 mb-1">Темы</div>
          <div className="flex flex-wrap gap-1">
            {topics.map((t: string) => (
              <span
                key={t}
                className="px-2 py-0.5 rounded text-xs bg-blue-100 text-blue-800"
              >
                {t}
              </span>
            ))}
          </div>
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
          <span className="text-gray-500">Дата ответа:</span>{" "}
          {fb.answered_at
            ? new Date(fb.answered_at).toLocaleDateString("ru-RU")
            : "—"}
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
          {answers.map((a: any) => {
            const showAi = a.headline || (a.detailed_topics && a.detailed_topics.length > 0);
            const aiBlock = showAi ? (
              <div className="space-y-1">
                {a.headline && (
                  <div className="text-sm font-medium text-gray-700 flex items-center gap-1">
                    <span>{a.headline}</span>
                    <span className="text-[10px] text-gray-400 italic">AI</span>
                  </div>
                )}
                {a.detailed_topics && a.detailed_topics.length > 0 && (
                  <div className="flex flex-wrap gap-1 items-center">
                    {a.detailed_topics.map((t: string) => (
                      <span
                        key={t}
                        className="px-1.5 py-0.5 rounded text-xs bg-gray-100 text-gray-700"
                      >
                        {t}
                      </span>
                    ))}
                    <span className="text-[10px] text-gray-400 italic">AI</span>
                  </div>
                )}
              </div>
            ) : null;

            return (
              <div key={a.id} className="bg-white rounded-lg border p-3">
                <div className="flex items-center gap-2 mb-1">
                  {a.sentiment != null && (
                    <span
                      className="px-1.5 py-0.5 rounded text-xs font-medium text-white"
                      style={{ backgroundColor: getBadgeStyle("", a.sentiment).backgroundColor }}
                    >
                      {a.sentiment >= 0 ? "+" : ""}{a.sentiment.toFixed(2)}
                    </span>
                  )}
                  <span className="text-lg">{emojis[a.question_type] || "📝"}</span>
                  <span className="font-medium text-sm">
                    {questionsMap[a.question_type] || a.question_type}
                  </span>
                </div>
                <div className="flex flex-col md:flex-row">
                  <p className="text-sm text-gray-700 whitespace-pre-wrap flex-1 md:pr-3">
                    {a.answer_text || "—"}
                  </p>
                  {aiBlock && (
                    <>
                      <div className="hidden md:block md:w-2/5 md:pl-3 md:border-l md:border-gray-200">
                        {aiBlock}
                      </div>
                      <div className="block md:hidden mt-2 pt-2 border-t border-gray-200">
                        {aiBlock}
                      </div>
                    </>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Chunks */}
      <h2 className="text-lg font-semibold mb-2">Чанки ({chunks.length})</h2>
      {chunks.length === 0 ? (
        <p className="text-gray-400 text-sm">Нет чанков</p>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
          {chunks.map((c: any) => (
            <div key={c.id} className="bg-white rounded-lg border p-3">
              <div className="flex items-center justify-between mb-1">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-mono text-gray-400">
                    #{c.id}
                  </span>
                  <span className="text-xs">{chunkTypeEmoji(c.chunk_type)}</span>
                  <span className="px-2 py-0.5 rounded text-xs font-medium"
                        style={{ backgroundColor: getBadgeStyle(c.chunk_type, c.sentiment).backgroundColor }}>
                    {chunkTypeLabel(c.chunk_type)}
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


