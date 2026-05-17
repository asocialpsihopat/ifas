import { createContext, useContext, useState, type ReactNode } from 'react';

interface FeedbackCollapseContextValue {
  showMeta: boolean;
  setShowMeta: (v: boolean) => void;
  showRightInfo: boolean;
  setShowRightInfo: (v: boolean) => void;
  collapsedFeedbacks: Set<number>;
  toggleFeedback: (id: number) => void;
}

const FeedbackCollapseContext = createContext<FeedbackCollapseContextValue | null>(null);

export function FeedbackCollapseProvider({ children }: { children: ReactNode }) {
  const [showMeta, setShowMeta] = useState(true);
  const [showRightInfo, setShowRightInfo] = useState(true);
  const [collapsedIds, setCollapsedIds] = useState<Set<number>>(new Set());

  const toggleFeedback = (id: number) => {
    setCollapsedIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  return (
    <FeedbackCollapseContext.Provider value={{
      showMeta,
      setShowMeta,
      showRightInfo,
      setShowRightInfo,
      collapsedFeedbacks: collapsedIds,
      toggleFeedback,
    }}>
      {children}
    </FeedbackCollapseContext.Provider>
  );
}

export function useFeedbackCollapse() {
  const ctx = useContext(FeedbackCollapseContext);
  if (!ctx) throw new Error('useFeedbackCollapse must be used within FeedbackCollapseProvider');
  return ctx;
}
