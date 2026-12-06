import { Link, useNavigate } from "react-router-dom";
import { useLogout } from "../api/hooks";
import BrowseTree from "../components/BrowseTree";
import DueTodayCard from "../components/DueTodayCard";
import GoalCard from "../components/GoalCard";

export default function Home() {
  const navigate = useNavigate();
  const logout = useLogout();

  return (
    <div className="mx-auto max-w-3xl p-6">
      <header className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-bold">Trang chủ</h1>
        <nav className="flex items-center gap-3">
          <Link
            to="/profile"
            className="rounded border px-3 py-1 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-600"
          >
            Hồ sơ
          </Link>
          <button
            type="button"
            disabled={logout.isPending}
            onClick={() => logout.mutate(undefined, { onSuccess: () => navigate("/login") })}
            className="rounded border px-3 py-1 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 disabled:opacity-50"
          >
            Đăng xuất
          </button>
        </nav>
      </header>
      <main className="flex flex-col gap-6">
        <DueTodayCard />
        <GoalCard />
        <BrowseTree />
      </main>
    </div>
  );
}
