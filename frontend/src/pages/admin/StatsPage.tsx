import { useQuery } from "@tanstack/react-query";
import { getStats } from "../../api/adminClient";

function renderStatsTable(summary: any, title: string) {
  if (!summary || summary.batches_count === 0) return null;

  const rows = [
    { label: "Батчей", value: summary.batches_count, col: true },
    { label: "Отзывов", value: summary.total_feedbacks, col: true },
    { label: "Чанков", value: summary.total_chunks, col: true },
    { label: "Токенов (всего)", stats: summary.tokens_stats },
    { label: "— prompt", stats: summary.prompt_tokens_stats },
    { label: "— reasoning", stats: summary.reasoning_tokens_stats },
    { label: "— completion", stats: summary.completion_tokens_stats },
    { label: "Время (сек)", stats: summary.duration_stats, div: 1000 },
    { label: "Стоимость ($)", stats: summary.cost_stats, prefix: "$" },
    { label: "Чанков/отзыв", stats: summary.chunks_per_feedback_stats },
    { label: "Чанков/батч", stats: summary.chunks_per_batch_stats },
    { label: "Символов/отзыв", stats: summary.chars_per_feedback_stats },
    { label: "Символов/батч", stats: summary.chars_per_batch_stats },
  ];

  return (
    <div className="mb-6">
      <h3 className="font-semibold mb-1">{title}</h3>
      <p className="text-xs text-gray-500 mb-2">
        {summary.batches_count} батчей • {summary.total_feedbacks} отзывов •{" "}
        {summary.total_chunks} чанков
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-xs border-collapse">
          <thead>
            <tr className="border-b bg-gray-50">
              <th className="text-left py-1.5 px-2">Метрика</th>
              <th className="text-right py-1.5 px-2">Сумма</th>
              <th className="text-right py-1.5 px-2">Мин</th>
              <th className="text-right py-1.5 px-2">Макс</th>
              <th className="text-right py-1.5 px-2">Среднее</th>
              <th className="text-right py-1.5 px-2">Медиана</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.label} className="border-b hover:bg-gray-50">
                <td className="py-1.5 px-2 font-medium">{row.label}</td>
                {row.col ? (
                  <>
                    <td className="text-right py-1.5 px-2 font-mono">
                      {row.value ?? "—"}
                    </td>
                    {[1, 2, 3, 4].map((i) => (
                      <td key={i} className="text-right py-1.5 px-2">
                        —
                      </td>
                    ))}
                  </>
                ) : (
                  <>
                    <td className="text-right py-1.5 px-2 font-mono">
                      {row.stats?.sum != null
                        ? (row.prefix || "") + formatNum(row.stats.sum, row.div)
                        : "—"}
                    </td>
                    <td className="text-right py-1.5 px-2 font-mono">
                      {row.stats?.min != null
                        ? (row.prefix || "") + formatNum(row.stats.min, row.div)
                        : "—"}
                    </td>
                    <td className="text-right py-1.5 px-2 font-mono">
                      {row.stats?.max != null
                        ? (row.prefix || "") + formatNum(row.stats.max, row.div)
                        : "—"}
                    </td>
                    <td className="text-right py-1.5 px-2 font-mono">
                      {row.stats?.avg != null
                        ? (row.prefix || "") + formatNum(row.stats.avg, row.div)
                        : "—"}
                    </td>
                    <td className="text-right py-1.5 px-2 font-mono">
                      {row.stats?.median != null
                        ? (row.prefix || "") + formatNum(row.stats.median, row.div)
                        : "—"}
                    </td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function formatNum(val: number, div?: number): string {
  const v = div ? val / div : val;
  if (Number.isInteger(v)) return v.toLocaleString();
  if (v < 0.01) return v.toFixed(6);
  if (v < 1) return v.toFixed(4);
  return v.toFixed(2);
}

export default function AdminStatsPage() {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['admin-stats'],
    queryFn: () => getStats(),
    retry: 1,
  });

  if (isLoading) return <p className="text-gray-500">Загрузка...</p>;
  if (isError) return (
    <div className="text-center py-8">
      <p className="text-red-500 mb-4">{error instanceof Error ? error.message : 'Ошибка загрузки'}</p>
      <button onClick={() => refetch()} className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 text-sm">
        Попробовать снова
      </button>
    </div>
  );
  if (!data) return <p className="text-red-500">Ошибка загрузки</p>;

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Статистика обработки отзывов</h1>
      {renderStatsTable(data.all, "Сводная статистика (все этапы)")}
      <hr className="my-4" />
      {renderStatsTable(data.stage1, "Статистика этапа 1 (stage1)")}
      {renderStatsTable(data.stage2, "Статистика этапа 2 (stage2)")}
    </div>
  );
}
