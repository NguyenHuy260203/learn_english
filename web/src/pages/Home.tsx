import { Link, useNavigate } from "react-router-dom";
import { useLogout } from "../api/hooks";
import { Button } from "../components/ui/Button";
import BookCards from "../components/BookCards";
import DueTodayCard from "../components/DueTodayCard";
import GoalCard from "../components/GoalCard";

/** Inline SVG book+sparkles logo mark (no emoji). */
function LogoMark() {
  return (
    <span
      className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary-700 text-white"
      aria-hidden="true"
    >
      <svg
        width="22"
        height="22"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V4H6.5A2.5 2.5 0 0 0 4 6.5v13z" />
        <path d="M4 19.5A2.5 2.5 0 0 0 6.5 22H20v-2.5" />
        <path
          d="M13 8.5l.9 2 2 .9-2 .9-.9 2-.9-2-2-.9 2-.9.9-2z"
          fill="currentColor"
          stroke="none"
        />
      </svg>
    </span>
  );
}

export default function Home() {
  const navigate = useNavigate();
  const logout = useLogout();

  return (
    <div className="mx-auto max-w-3xl p-6">
      <header className="mb-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <div className="flex min-w-0 items-center gap-3">
          <LogoMark />
          <h1 className="min-w-0 text-3xl font-bold tracking-tight text-slate-900">Trang chủ</h1>
        </div>
        <nav className="flex items-center gap-2">
          <Button variant="ghost" size="sm" onClick={() => navigate("/profile")}>
            Hồ sơ
          </Button>
          <Button
            variant="ghost"
            size="sm"
            disabled={logout.isPending}
            onClick={() => logout.mutate(undefined, { onSuccess: () => navigate("/login") })}
          >
            Đăng xuất
          </Button>
        </nav>
      </header>
      <main className="flex animate-fade-up flex-col gap-6">
        <DueTodayCard />
        <GoalCard />
        <BookCards />
        <p>
          <Link
            to="/suspended"
            className="text-sm font-semibold text-primary-700 underline underline-offset-4 hover:text-primary-800"
          >
            Thẻ đã biết
          </Link>
        </p>
      </main>
    </div>
  );
}
