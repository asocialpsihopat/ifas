import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { FeedbackCollapseProvider } from './contexts/FeedbackCollapseContext';
import Layout from './components/Layout';
import FeedbacksPage from './pages/FeedbacksPage';
import SearchPage from './pages/SearchPage';
import TopicsPage from './pages/TopicsPage';
import FeedbackDetailPage from './pages/FeedbackDetailPage';

function App() {
  return (
    <FeedbackCollapseProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<Navigate to="/feedbacks" replace />} />
            <Route path="/feedbacks" element={<FeedbacksPage />} />
            <Route path="/search" element={<SearchPage />} />
            <Route path="/topics" element={<TopicsPage />} />
            <Route path="/feedback/:id" element={<FeedbackDetailPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </FeedbackCollapseProvider>
  );
}

export default App;
