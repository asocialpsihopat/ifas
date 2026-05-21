import { NavLink, Outlet } from 'react-router-dom';

export default function Layout() {
  return (
    <div className="min-h-screen flex flex-col bg-gray-50">
      {/* Navbar */}
      <nav className="bg-white shadow-sm">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
          <NavLink to="/feedbacks" className="text-xl font-bold text-gray-900">
            Бессонница
          </NavLink>
          <div className="flex gap-4">
            <NavLink 
              to="/feedbacks" 
              className={({ isActive }) => 
                `text-gray-600 hover:text-gray-900 ${isActive ? 'text-blue-600 font-semibold' : ''}`
              }
            >
              Отзывы
            </NavLink>
            <NavLink 
              to="/search" 
              className={({ isActive }) => 
                `text-gray-600 hover:text-gray-900 ${isActive ? 'text-blue-600 font-semibold' : ''}`
              }
            >
              Поиск
            </NavLink>
            <NavLink 
              to="/topics" 
              className={({ isActive }) => 
                `text-gray-600 hover:text-gray-900 ${isActive ? 'text-blue-600 font-semibold' : ''}`
              }
            >
              Темы
            </NavLink>
            <NavLink 
              to="/admin" 
              className={({ isActive }) => 
                `text-gray-600 hover:text-gray-900 ${isActive ? 'text-blue-600 font-semibold' : ''}`
              }
            >
              Админка
            </NavLink>
          </div>
        </div>
      </nav>

      {/* Main Container */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 py-6">
        <Outlet />
      </main>

      {/* Footer */}
      <footer className="bg-white border-t">
        <div className="max-w-7xl mx-auto px-4 py-3 text-center text-gray-500 text-sm">
          © 2025 Фестиваль «Бессонница». Все права защищены.
        </div>
      </footer>
    </div>
  );
}
