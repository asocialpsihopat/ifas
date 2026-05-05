import FeedbackFilters from '../components/FeedbackFilters';
import FeedbackList from '../components/FeedbackList';

export default function FeedbacksPage() {
  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <h1 className="text-2xl font-bold text-gray-900">Отзывы фестиваля</h1>
      
      <FeedbackFilters />
      
      <FeedbackList />
    </div>
  );
}
