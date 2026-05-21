import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { clearToken } from "../api/adminClient";

const navItems = [
  { to: "/admin", label: "Главная", end: true },
  { to: "/admin/feedbacks", label: "Отзывы" },
  { to: "/admin/batches", label: "Батчи" },
  { to: "/admin/stats", label: "Статистика" },
  { to: "/admin/metrics", label: "Метрики" },
  { to: "/admin/topics", label: "Темы" },
  { to: "/admin/questions", label: "Вопросы" },
  { to: "/admin/upload", label: "Загрузить CSV" },
];

export default function AdminLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const navigate = useNavigate();

  const closeSidebar = () => setSidebarOpen(false);

  const handleLogout = () => {
    clearToken();
    navigate("/admin/login");
  };

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col md:flex-row">
      {/* Mobile top bar */}
      <div className="md:hidden flex items-center justify-between px-4 py-3 bg-gray-900 text-white">
        <button onClick={() => setSidebarOpen(true)} className="text-xl p-1" aria-label="Открыть меню">☰</button>
        <h1 className="text-lg font-bold">Insomnia Admin</h1>
        <div className="w-8" />
      </div>

      {/* Backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-20 md:hidden"
          onClick={closeSidebar}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`
          w-64 bg-gray-900 text-white flex flex-col shrink-0
          fixed md:relative z-30 inset-y-0 left-0
          transition-transform duration-200 ease-in-out
          ${sidebarOpen ? "translate-x-0" : "-translate-x-full"}
          md:translate-x-0 md:min-h-screen
        `}
      >
        <div className="hidden md:block p-4 border-b border-gray-700">
          <h1 className="text-lg font-bold">Insomnia Admin</h1>
        </div>
        <div className="md:hidden flex items-center justify-between p-4 border-b border-gray-700">
          <h1 className="text-lg font-bold">Insomnia Admin</h1>
          <button onClick={closeSidebar} className="text-xl text-gray-300 hover:text-white" aria-label="Закрыть меню">✕</button>
        </div>
        <nav className="flex-1 p-2 space-y-1">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={closeSidebar}
              className={({ isActive }) =>
                `block px-3 py-2 rounded text-sm transition-colors ${
                  isActive
                    ? "bg-blue-600 text-white"
                    : "text-gray-300 hover:bg-gray-700 hover:text-white"
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="p-4 border-t border-gray-700">
          <button
            onClick={handleLogout}
            className="w-full px-3 py-2 text-sm text-gray-300 hover:text-white hover:bg-gray-700 rounded transition-colors"
          >
            Выйти
          </button>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 min-w-0 overflow-auto p-4 md:p-6">
        <Outlet />
      </main>
    </div>
  );
}
