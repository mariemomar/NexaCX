import { FormEvent, useState } from "react";
import { ArrowRight, ShieldCheck } from "lucide-react";
import { Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../App";

export function AuthPage() {
  const { user, login, signup } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to="/" replace />;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError("");
    const form = new FormData(event.currentTarget);
    try {
      if (mode === "login") {
        await login(String(form.get("email")), String(form.get("password")));
        navigate("/", { replace: true });
      } else {
        await signup({ email: String(form.get("email")), password: String(form.get("password")), tenant_name: String(form.get("tenant_name")) });
        setMode("login");
        setError("Workspace created. Sign in to continue.");
      }
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not sign in."); }
    finally { setBusy(false); }
  }

  return <main className="auth-layout">
    <section className="auth-story"><div className="brand auth-brand"><span className="brand-mark">N</span><span className="brand-copy">NexaCX<small>Customer operations</small></span></div><div className="story-copy"><div className="story-kicker"><span /> CUSTOMER EXPERIENCE, IN SYNC</div><h1>Make every customer moment <em>count.</em></h1><p>A thoughtful workspace for the people who keep customer operations moving.</p><div className="story-points"><span><ShieldCheck size={16} /> Built for secure team workflows</span><span><ArrowRight size={16} /> Billing, support and service in one place</span></div></div><div className="story-foot">© 2026 NexaCX · Customer operations platform</div><div className="story-orb orb-one" /><div className="story-orb orb-two" /></section>
    <section className="auth-panel"><div className="auth-content"><div className="mobile-auth-brand"><span className="brand-mark">N</span><span className="brand-copy">NexaCX</span></div><div className="eyebrow">YOUR WORKSPACE AWAITS</div><h2>{mode === "login" ? "Welcome back" : "Create your workspace"}</h2><p className="auth-subtitle">{mode === "login" ? "Sign in to continue to your operations hub." : "Set up your team’s customer operations hub."}</p><div className="auth-switch"><button className={mode === "login" ? "selected" : ""} onClick={() => { setMode("login"); setError(""); }}>Sign in</button><button className={mode === "register" ? "selected" : ""} onClick={() => { setMode("register"); setError(""); }}>Create account</button></div><form onSubmit={submit} className="auth-form">
      {mode === "register" && <label>Workspace name<input required name="tenant_name" minLength={2} maxLength={100} placeholder="e.g. Acme Support" /></label>}
      <label>Work email<input required name="email" type="email" autoComplete="email" placeholder="you@company.com" /></label>
      <label>Password<input required name="password" type="password" minLength={8} maxLength={128} autoComplete={mode === "login" ? "current-password" : "new-password"} placeholder="At least 8 characters" /></label>
      {error && <div className={error.startsWith("Workspace created") ? "auth-success" : "auth-error"}>{error}</div>}
      <button className="button button-primary auth-submit" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in to workspace" : "Create workspace"}<ArrowRight size={16} /></button>
    </form><p className="auth-privacy">Your account is protected by NexaCX workspace access controls.</p></div></section>
  </main>;
}
