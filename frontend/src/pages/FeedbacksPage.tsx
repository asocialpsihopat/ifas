import FeedbackFilters from '../components/FeedbackFilters';
import FeedbackList from '../components/FeedbackList';

export default function FeedbacksPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Отзывы фестиваля</h1>

      <div className="grid grid-cols-1 lg:grid-cols-[200px_1fr] gap-6">
        <div className="lg:sticky lg:top-4 lg:self-start">
          <FeedbackFilters />
        </div>
        <div>
          <FeedbackList />
        </div>
      </div>
    </div>
  );
}
