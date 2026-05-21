import { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import { getTopic } from "../../api/adminClient";

export default function AdminTopicDetailPage() {
  const { name } = useParams<{ name: string }>();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!name) return;
    setLoading(true);
    getTopic(decodeURIComponent(name))
      .then(setData)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [name]);

  if (loading) return <p className="text-gray-500">Загрузка...</p>;
  if (!data) return <p className="text-red-500">Тема не найдена</p>;

  const decodedName = decodeURIComponent(name || "");

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-2xl font-bold">Тема: {decodedName}</h1>
        <Link
          to="/admin/topics"
          className="text-sm text-blue-600 hover:underline"
        >
          ← К темам
        </Link>
      </div>

      <p className="text-sm text-gray-500 mb-4">Всего чанков: {data.total}</p>

      <div className="space-y-2">
        {data.chunks?.map((c: any) => (
          <div key={c.id} className="bg-white rounded-lg border p-3">
            <div className="flex items-center gap-2 mb-1">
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
            <p className="text-sm text-gray-700 whitespace-pre-wrap line-clamp-3">
              {c.chunk_text || "—"}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
