import { useState, useEffect } from "react";
import { getAdminMetrics } from "../../api/adminClient";

interface Metrics {
  feedbacks_processed: number;
  chunks_created: number;
  topics_total: number;
  avg_chunks_per_feedback: number;
  llm_requests: number;
  llm_cost_total: number;
  llm_tokens_prompt: number;
  llm_tokens_completion: number;
  llm_tokens_reasoning: number;
  errors_total: number;
  database_errors: number;
  celery_queue_length: number;
  batch_buffer_size: number;
}

interface MetricCard {
  key: string;
  label: string;
  prefix?: string;
  decimals?: number;
  color: string;
}

const metricCards: MetricCard[] = [
  {
    key: "feedbacks_processed",
    label: "Обработано отзывов",
    color: "bg-blue-500",
  },
  { key: "chunks_created", label: "Создано чанков", color: "bg-green-500" },
  { key: "topics_total", label: "Уникальных тем", color: "bg-purple-500" },
  {
    key: "avg_chunks_per_feedback",
    label: "Чанков на отзыв",
    color: "bg-indigo-500",
    decimals: 2,
  },
  { key: "llm_requests", label: "LLM запросов", color: "bg-orange-500" },
  {
    key: "llm_cost_total",
    label: "Затраты на LLM",
    color: "bg-rose-500",
    prefix: "$",
    decimals: 4,
  },
  { key: "llm_tokens_prompt", label: "Prompt токенов", color: "bg-cyan-500" },
  {
    key: "llm_tokens_completion",
    label: "Completion токенов",
    color: "bg-teal-500",
  },
  {
    key: "llm_tokens_reasoning",
    label: "Reasoning токенов",
    color: "bg-sky-500",
  },
  { key: "errors_total", label: "Ошибок всего", color: "bg-red-500" },
  {
    key: "celery_queue_length",
    label: "Очередь Celery",
    color: "bg-yellow-500",
  },
  { key: "batch_buffer_size", label: "Буфер батчинга", color: "bg-gray-500" },
];

export default function AdminMetricsPage() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    getAdminMetrics()
      .then(setMetrics)
      .catch(console.error)
      .finally(() => setLoading(false));

    const interval = setInterval(() => {
      getAdminMetrics()
        .then(setMetrics)
        .catch(() => {});
    }, 10000);
    return () => clearInterval(interval);
  }, []);

  if (loading) return <p className="text-gray-500">Загрузка...</p>;

  return (
    <div>
      <h1 className="text-2xl font-bold mb-2">Метрики приложения</h1>
      <p className="text-sm text-gray-500 mb-4">
        Live-метрики (обновляются каждые 10 секунд). Данные из Prometheus.
      </p>
      {metrics && (
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
          {metricCards.map((card) => {
            const val = (metrics as any)[card.key];
            const display =
              val != null
                ? card.decimals != null
                  ? Number(val).toFixed(card.decimals)
                  : Number(val).toLocaleString()
                : "—";
            return (
              <div
                key={card.key}
                className="bg-white rounded-lg border p-4 shadow-sm"
              >
                <div className={`w-3 h-3 rounded-full ${card.color} mb-2`} />
                <div className="text-2xl font-bold text-gray-900">
                  {card.prefix}
                  {display}
                </div>
                <div className="text-xs text-gray-500 mt-1">{card.label}</div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
