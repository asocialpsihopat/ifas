import { useNavigate } from "react-router-dom";

const cards = [
  {
    to: "/admin/feedbacks",
    label: "Отзывы",
    desc: "Список и управление отзывами",
    color: "bg-blue-500",
  },
  {
    to: "/admin/batches",
    label: "Батчи",
    desc: "История LLM-обработки",
    color: "bg-green-500",
  },
  {
    to: "/admin/stats",
    label: "Статистика",
    desc: "Агрегированные показатели",
    color: "bg-purple-500",
  },
  {
    to: "/admin/metrics",
    label: "Метрики",
    desc: "Live-метрики приложения",
    color: "bg-indigo-500",
  },
  {
    to: "/admin/topics",
    label: "Темы",
    desc: "Управление темами чанков",
    color: "bg-orange-500",
  },
  {
    to: "/admin/questions",
    label: "Вопросы",
    desc: "База знаний вопросов",
    color: "bg-teal-500",
  },
  {
    to: "/admin/upload",
    label: "Загрузить CSV",
    desc: "Импорт отзывов",
    color: "bg-rose-500",
  },
];

export default function AdminDashboard() {
  const navigate = useNavigate();

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">Панель администратора</h1>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {cards.map((card) => (
          <button
            key={card.to}
            onClick={() => navigate(card.to)}
            className="text-left p-6 rounded-lg shadow-sm hover:shadow-md transition-shadow border border-gray-200 bg-white"
          >
            <div
              className={`w-10 h-10 rounded-lg ${card.color} mb-3 flex items-center justify-center text-white font-bold text-lg`}
            >
              {card.label[0]}
            </div>
            <h3 className="font-semibold text-gray-900">{card.label}</h3>
            <p className="text-sm text-gray-500 mt-1">{card.desc}</p>
          </button>
        ))}
      </div>
    </div>
  );
}
