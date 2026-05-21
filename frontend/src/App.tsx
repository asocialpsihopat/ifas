import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { FeedbackCollapseProvider } from './contexts/FeedbackCollapseContext';
import Layout from './components/Layout';
import AdminLayout from './components/AdminLayout';
import AdminAuthGuard from './components/AdminAuthGuard';
import FeedbacksPage from './pages/FeedbacksPage';
import SearchPage from './pages/SearchPage';
import TopicsPage from './pages/TopicsPage';
import FeedbackDetailPage from './pages/FeedbackDetailPage';

// Admin pages
import AdminLoginPage from './pages/admin/LoginPage';
import AdminDashboard from './pages/admin/DashboardPage';
import AdminFeedbacksPage from './pages/admin/FeedbacksPage';
import AdminFeedbackDetailPage from './pages/admin/FeedbackDetailPage';
import AdminBatchesPage from './pages/admin/BatchesPage';
import AdminBatchDetailPage from './pages/admin/BatchDetailPage';
import AdminStatsPage from './pages/admin/StatsPage';
import AdminMetricsPage from './pages/admin/MetricsPage';
import AdminTopicsPage from './pages/admin/TopicsPage';
import AdminTopicDetailPage from './pages/admin/TopicDetailPage';
import AdminQuestionsPage from './pages/admin/QuestionsPage';
import AdminQuestionDetailPage from './pages/admin/QuestionDetailPage';
import AdminUploadPage from './pages/admin/UploadPage';

function App() {
  return (
    <FeedbackCollapseProvider>
      <BrowserRouter>
        <Routes>
          {/* Public routes */}
          <Route element={<Layout />}>
            <Route path="/" element={<Navigate to="/feedbacks" replace />} />
            <Route path="/feedbacks" element={<FeedbacksPage />} />
            <Route path="/search" element={<SearchPage />} />
            <Route path="/topics" element={<TopicsPage />} />
            <Route path="/feedback/:id" element={<FeedbackDetailPage />} />
          </Route>

          {/* Admin routes */}
          <Route path="/admin/login" element={<AdminLoginPage />} />
          <Route element={<AdminAuthGuard><AdminLayout /></AdminAuthGuard>}>
            <Route path="/admin" element={<AdminDashboard />} />
            <Route path="/admin/feedbacks" element={<AdminFeedbacksPage />} />
            <Route path="/admin/feedbacks/:id" element={<AdminFeedbackDetailPage />} />
            <Route path="/admin/batches" element={<AdminBatchesPage />} />
            <Route path="/admin/batches/:id" element={<AdminBatchDetailPage />} />
            <Route path="/admin/stats" element={<AdminStatsPage />} />
            <Route path="/admin/metrics" element={<AdminMetricsPage />} />
            <Route path="/admin/topics" element={<AdminTopicsPage />} />
            <Route path="/admin/topics/:name" element={<AdminTopicDetailPage />} />
            <Route path="/admin/questions" element={<AdminQuestionsPage />} />
            <Route path="/admin/questions/:id" element={<AdminQuestionDetailPage />} />
            <Route path="/admin/upload" element={<AdminUploadPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </FeedbackCollapseProvider>
  );
}

export default App;
