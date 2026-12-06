import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";
import { useLogin } from "../api/hooks";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Input } from "../components/ui/Input";

function messageFor(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 401) return "Email hoặc mật khẩu không đúng";
    if (err.status === 429) return "Quá nhiều lần thử, vui lòng đợi một lát";
  }
  return "Đã xảy ra lỗi, vui lòng thử lại";
}

export default function Login() {
  const navigate = useNavigate();
  const login = useLogin();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    login.mutate({ email, password }, { onSuccess: () => navigate("/") });
  };

  return (
    <main className="mx-auto flex min-h-screen max-w-sm flex-col justify-start p-4">
      <Card className="mt-16 p-8">
        <div className="animate-fade-up">
          <h1 className="mb-1 text-3xl font-bold tracking-tight text-slate-900">Đăng nhập</h1>
          <p className="mb-6 text-sm text-slate-600">Chào mừng trở lại, tiếp tục luyện tập nhé.</p>
          <form onSubmit={onSubmit} className="flex flex-col gap-4">
            <label className="flex flex-col gap-1.5 text-sm font-medium text-slate-700">
              Email
              <Input
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </label>
            <label className="flex flex-col gap-1.5 text-sm font-medium text-slate-700">
              Mật khẩu
              <Input
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </label>
            {login.isError && (
              <p role="alert" className="text-sm text-red-600">
                {messageFor(login.error)}
              </p>
            )}
            <Button type="submit" variant="primary" size="lg" className="w-full" disabled={login.isPending}>
              Đăng nhập
            </Button>
          </form>
          <p className="mt-6 text-sm text-slate-600">
            Chưa có tài khoản?{" "}
            <Link
              to="/register"
              className="font-semibold text-primary-700 underline underline-offset-2 transition-colors duration-200 hover:text-primary-800"
            >
              Đăng ký
            </Link>
          </p>
        </div>
      </Card>
    </main>
  );
}
