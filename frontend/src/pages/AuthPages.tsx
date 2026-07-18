import { useState } from "react";
import { Link } from "react-router-dom";
import { HeartPulse, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useAuth } from "@/lib/auth";

export function LoginPage() {
  const { login } = useAuth();
  const [email, setEmail] = useState("demo@example.com");
  const [password, setPassword] = useState("Password123!");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await login(email, password);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[radial-gradient(circle_at_top,_rgba(251,113,133,0.18),_transparent_45%),linear-gradient(135deg,_#fff_0%,_#fdf2f8_100%)] px-4 py-10">
      <Card className="w-full max-w-md border-white/80 bg-white/90 p-8 shadow-glow backdrop-blur-xl">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-primary to-accent text-white">
            <HeartPulse className="h-6 w-6" />
          </div>
          <div>
            <p className="text-lg font-black text-ink">NurtureHer</p>
            <p className="text-sm text-muted">Real-time women’s health access</p>
          </div>
        </div>
        <h1 className="mt-6 text-3xl font-black text-ink">Sign in to continue</h1>
        <p className="mt-2 text-sm leading-6 text-muted">Use your real account credentials to access the dashboard, care insights, and secure health workflows.</p>
        <form className="mt-6 space-y-4" onSubmit={onSubmit}>
          <div>
            <label className="mb-2 block text-sm font-semibold text-ink">Email</label>
            <input className="w-full rounded-2xl border border-pink-200 bg-white px-4 py-3 outline-none ring-0" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div>
            <label className="mb-2 block text-sm font-semibold text-ink">Password</label>
            <input type="password" className="w-full rounded-2xl border border-pink-200 bg-white px-4 py-3 outline-none ring-0" value={password} onChange={(e) => setPassword(e.target.value)} required />
          </div>
          {error ? <p className="rounded-2xl bg-rose-50 px-3 py-2 text-sm text-rose-600">{error}</p> : null}
          <Button className="w-full" disabled={loading}>{loading ? "Signing in..." : "Sign in"}</Button>
        </form>
        <div className="mt-5 rounded-2xl border border-emerald-100 bg-emerald-50 p-3 text-sm text-emerald-700">
          <div className="flex items-center gap-2 font-semibold"><ShieldCheck className="h-4 w-4" /> Secure backend authentication</div>
          <p className="mt-1">Your session is stored locally and used for all protected requests.</p>
        </div>
        <p className="mt-5 text-sm text-muted">
          New here? <Link className="font-semibold text-primary" to="/register">Create an account</Link>
        </p>
      </Card>
    </div>
  );
}

export function RegisterPage() {
  const { register } = useAuth();
  const [form, setForm] = useState({ email: "", name: "", password: "", phone: "" });
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await register({ email: form.email, name: form.name, password: form.password, phone: form.phone || null });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[radial-gradient(circle_at_top,_rgba(251,113,133,0.18),_transparent_45%),linear-gradient(135deg,_#fff_0%,_#fdf2f8_100%)] px-4 py-10">
      <Card className="w-full max-w-md border-white/80 bg-white/90 p-8 shadow-glow backdrop-blur-xl">
        <h1 className="text-3xl font-black text-ink">Create your account</h1>
        <p className="mt-2 text-sm leading-6 text-muted">Register with a real email and password to start using the platform.</p>
        <form className="mt-6 space-y-4" onSubmit={onSubmit}>
          <div>
            <label className="mb-2 block text-sm font-semibold text-ink">Name</label>
            <input className="w-full rounded-2xl border border-pink-200 bg-white px-4 py-3 outline-none ring-0" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
          </div>
          <div>
            <label className="mb-2 block text-sm font-semibold text-ink">Email</label>
            <input type="email" className="w-full rounded-2xl border border-pink-200 bg-white px-4 py-3 outline-none ring-0" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
          </div>
          <div>
            <label className="mb-2 block text-sm font-semibold text-ink">Password</label>
            <input type="password" className="w-full rounded-2xl border border-pink-200 bg-white px-4 py-3 outline-none ring-0" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required />
          </div>
          <div>
            <label className="mb-2 block text-sm font-semibold text-ink">Phone (optional)</label>
            <input className="w-full rounded-2xl border border-pink-200 bg-white px-4 py-3 outline-none ring-0" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          </div>
          {error ? <p className="rounded-2xl bg-rose-50 px-3 py-2 text-sm text-rose-600">{error}</p> : null}
          <Button className="w-full" disabled={loading}>{loading ? "Creating account..." : "Create account"}</Button>
        </form>
        <p className="mt-5 text-sm text-muted">
          Already have an account? <Link className="font-semibold text-primary" to="/login">Sign in</Link>
        </p>
      </Card>
    </div>
  );
}
