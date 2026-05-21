import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getQuestions, createQuestion } from "../../api/adminClient";

export default function AdminQuestionsPage() {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-questions'],
    queryFn: () => getQuestions(),
    retry: 1,
  });
  const [text, setText] = useState("");
  const [creating, setCreating] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const questions = data?.questions || [];

  const handleCreate = async () => {
    if (!text.trim()) return;
    setCreating(true);
    setMessage(null);
    try {
      const result = await createQuestion(text.trim());
      setMessage(result.duplicate ? "Вопрос уже существует" : "Вопрос создан");
      setText("");
      if (!result.duplicate) refetch();
    } catch (e: any) {
      setMessage(`Ошибка: ${e.message}`);
    } finally {
      setCreating(false);
    }
  };

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Вопросы</h1>

      {/* Create form */}
      <div className="bg-white rounded-lg border p-4 mb-4">
        <h3 className="font-semibold mb-2">Новый вопрос</h3>
        <div className="flex gap-2">
          <input
            type="text"
            value={text}
            onChange={(e) => setText(e.target.value)}
            className="flex-1 px-3 py-2 border rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            placeholder="Текст вопроса..."
            onKeyDown={(e) => e.key === "Enter" && handleCreate()}
          />
          <button
            onClick={handleCreate}
            disabled={creating || !text.trim()}
            className="px-4 py-2 bg-blue-600 text-white rounded-md text-sm hover:bg-blue-700 disabled:opacity-50"
          >
            {creating ? "Создание..." : "Создать"}
          </button>
        </div>
        {message && <p className="text-sm text-blue-600 mt-2">{message}</p>}
      </div>

      {isLoading ? (
        <p className="text-gray-500">Загрузка...</p>
      ) : isError ? (
        <div className="text-center py-8">
          <p className="text-red-500 mb-4">{error instanceof Error ? error.message : 'Ошибка загрузки'}</p>
          <button onClick={() => refetch()} className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 text-sm">
            Попробовать снова
          </button>
        </div>
      ) : questions.length === 0 ? (
        <p className="text-gray-400">Нет вопросов</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm border-collapse">
            <thead>
              <tr className="border-b bg-gray-50">
                <th className="text-left py-2 px-3">ID</th>
                <th className="text-left py-2 px-3">Текст</th>
                <th className="text-right py-2 px-3">Cache hits</th>
                <th className="text-left py-2 px-3">Создан</th>
                <th className="text-left py-2 px-3">Действия</th>
              </tr>
            </thead>
            <tbody>
              {questions.map((q: any) => (
                <tr key={q.id} className="border-b hover:bg-gray-50">
                  <td className="py-2 px-3 font-mono">{q.id}</td>
                  <td className="py-2 px-3 max-w-md truncate">{q.text}</td>
                  <td className="text-right py-2 px-3 font-mono">
                    {q.cache_hits}
                  </td>
                  <td className="py-2 px-3 text-xs">
                    {q.created_at
                      ? new Date(q.created_at).toLocaleString()
                      : "—"}
                  </td>
                  <td className="py-2 px-3">
                    <Link
                      to={`/admin/questions/${q.id}`}
                      className="text-blue-600 hover:underline text-xs"
                    >
                      Подробнее
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
