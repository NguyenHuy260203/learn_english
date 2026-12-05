import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";
import { useRegister } from "../api/hooks";

const MIN_PASSWORD = 8;

function messageFor(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 409) return "Email đã được đăng ký";
    if (err.status === 429) return "Quá nhiều lần thử, vui lòng đợi một lát";
  }
  return "Đã xảy ra lỗi, vui lòng thử lại";
}

export default function Register() {
  const navigate = useNavigate();
  const register = useRegister();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [validation, setValidation] = useState<string | null>(null);

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (password.length < MIN_PASSWORD) {
      setValidation(`Mật khẩu phải có ít nhất ${MIN_PASSWORD} ký tự`);
      return;
    }
    setValidation(null);
    register.mutate({ email, password }, { onSuccess: () => navigate("/") });
  };

  return (
    <main className="mx-auto max-w-sm p-6">
      <h1 className="mb-4 text-2xl font-bold">Đăng ký</h1>
      <form onSubmit={onSubmit} className="flex flex-col gap-3">
        <label className="flex flex-col gap-1">
          Email
          <input
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="rounded border px-3 py-2"
          />
        </label>
        <label className="flex flex-col gap-1">
          Mật khẩu
          <input
            type="password"
            autoComplete="new-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="rounded border px-3 py-2"
          />
        </label>
        {(validation || register.isError) && (
          <p role="alert" className="text-red-600">
            {validation ?? messageFor(register.error)}
          </p>
        )}
        <button
          type="submit"
          disabled={register.isPending}
          className="rounded bg-blue-600 px-3 py-2 text-white disabled:opacity-50"
        >
          Đăng ký
        </button>
      </form>
      <p className="mt-4 text-sm">
        Đã có tài khoản?{" "}
        <Link to="/login" className="text-blue-600 underline">
          Đăng nhập
        </Link>
      </p>
    </main>
  );
}
