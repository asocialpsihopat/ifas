import { Navigate } from "react-router-dom";
import { isAuthenticated } from "../api/adminClient";

export default function AdminAuthGuard({
  children,
}: {
  children: React.ReactNode;
}) {
  if (!isAuthenticated()) {
    return <Navigate to="/admin/login" replace />;
  }

  return <>{children}</>;
}
