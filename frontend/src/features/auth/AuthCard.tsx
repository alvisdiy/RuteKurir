import { useState, type FormEvent } from "react";
import { apiRequest, setAuthToken, type AuthResponse, type User } from "../../lib/api";

interface AuthCardProps {
  onAuthenticated: (user: User) => void;
}

export function AuthCard({ onAuthenticated }: AuthCardProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const endpoint =
        mode === "login" ? "/auth/login" : "/auth/register";
      const data = await apiRequest<AuthResponse>(endpoint, {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setAuthToken(data.access_token);
      onAuthenticated(data.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-bold text-slate-900">
          {mode === "login" ? "Masuk Kurir" : "Daftar Akun"}
        </h2>
        <button
          type="button"
          onClick={() => {
            setMode(mode === "login" ? "register" : "login");
            setError(null);
          }}
          className="text-xs font-semibold text-emerald-700"
        >
          {mode === "login" ? "Belum punya akun?" : "Sudah punya akun?"}
        </button>
      </div>

      <form onSubmit={handleSubmit} className="mt-4 flex flex-col gap-3">
        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium text-slate-700">Email</span>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="kurir@contoh.id"
            className="rounded-xl border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-emerald-600"
          />
        </label>

        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium text-slate-700">Password</span>
          <input
            type="password"
            required
            minLength={mode === "register" ? 8 : 1}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder={mode === "register" ? "Minimal 8 karakter" : "Password"}
            className="rounded-xl border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-emerald-600"
          />
        </label>

        {error && (
          <p className="rounded-xl bg-rose-50 px-3 py-2 text-xs text-rose-700 ring-1 ring-rose-200">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={loading}
          className="mt-1 rounded-xl bg-emerald-700 px-4 py-3 text-sm font-semibold text-white active:bg-emerald-800 disabled:opacity-60"
        >
          {loading
            ? "Memproses..."
            : mode === "login"
              ? "Masuk"
              : "Buat Akun"}
        </button>
      </form>
    </section>
  );
}
