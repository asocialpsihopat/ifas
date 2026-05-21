interface SortableHeaderProps {
  field: string;
  currentSort: string;
  currentOrder: string;
  onToggle: (field: string) => void;
  children: React.ReactNode;
}

function SortIcon({ field, currentSort, currentOrder }: { field: string; currentSort: string; currentOrder: string }) {
  if (currentSort !== field) return <span className="text-gray-300 ml-1">↕</span>;
  return (
    <span className="text-blue-600 ml-1">{currentOrder === "asc" ? "↑" : "↓"}</span>
  );
}

export default function SortableHeader({ field, currentSort, currentOrder, onToggle, children }: SortableHeaderProps) {
  return (
    <th
      className="text-left py-2 px-3 cursor-pointer select-none whitespace-nowrap"
      onClick={() => onToggle(field)}
    >
      {children} <SortIcon field={field} currentSort={currentSort} currentOrder={currentOrder} />
    </th>
  );
}
