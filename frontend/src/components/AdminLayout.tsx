import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { clearToken } from '../api/adminClient';

const navItems = [
  { to: '/admin', label: 'Главная', end: true },
  { to: '/admin/feedbacks', label: 'Отзывы' },
  { to: '/admin/batches', label: 'Батчи' },
  { to: '/admin/stats', label: 'Статистика' },
  { to: '/admin/metrics', label: 'Метрики' },
  { to: '/admin/topics', label: 'Темы' },
  { to: '/admin/questions', label: 'Вопросы' },
  { to: '/admin/upload', label: 'Загрузить CSV' },
];

export default function AdminLayout() {
  const navigate = useNavigate();

  const handleLogout = () => {
    clearToken();
    navigate('/admin/login');
  };

  return (
    <div className="min-h-screen flex bg-gray-50">
      {/* Sidebar */}
      <aside className="w-64 bg-gray-900 text-white flex flex-col shrink-0">
        <div className="p-4 border-b border-gray-700">
          <h1 className="text-lg font-bold">Insomnia Admin</h1>
        </div>
        <nav className="flex-1 p-2 space-y-1">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `block px-3 py-2 rounded text-sm transition-colors ${
                  isActive
                    ? 'bg-blue-600 text-white'
                    : 'text-gray-300 hover:bg-gray-700 hover:text-white'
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
      <main className="flex-1 overflow-auto">
        <div className="max-w-7xl mx-auto px-6 py-6">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
