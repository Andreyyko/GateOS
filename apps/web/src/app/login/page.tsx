"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { ApiError } from "@/lib/api";

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("owner@gateos.example");
  const [password, setPassword] = useState("GateOS-Dev-Owner-1");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await login(email, password);
      router.replace("/overview");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6 py-16">
      <p className="font-mono text-xs uppercase tracking-[0.25em] text-gateos-accent">
        GateOS
      </p>
      <h1 className="mt-3 text-4xl font-semibold text-white">Sign in</h1>
      <p className="mt-2 text-sm text-gateos-muted">
        Backend-authenticated access. Device state is never invented in the browser.
      </p>

      <form onSubmit={onSubmit} className="mt-8 space-y-4">
        <label className="block space-y-1.5">
          <span className="text-xs text-gateos-muted">Email</span>
          <input
            className="w-full rounded-xl border border-gateos-border bg-gateos-panel px-3 py-2.5 text-sm text-white outline-none focus:border-gateos-accent"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            type="email"
            required
          />
        </label>
        <label className="block space-y-1.5">
          <span className="text-xs text-gateos-muted">Password</span>
          <input
            className="w-full rounded-xl border border-gateos-border bg-gateos-panel px-3 py-2.5 text-sm text-white outline-none focus:border-gateos-accent"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            type="password"
            required
          />
        </label>
        {error && (
          <p className="rounded-lg border border-rose-800 bg-rose-950/40 px-3 py-2 text-sm text-rose-200">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-xl bg-gateos-accent px-4 py-2.5 text-sm font-medium text-[#041018] disabled:opacity-60"
        >
          {loading ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </main>
  );
}
