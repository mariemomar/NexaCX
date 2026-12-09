import { createContext, useContext, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { api, clearSession, register, signIn, type UserProfile } from "./api";
import { AppLayout } from "./components/AppLayout";
import { AuthPage } from "./pages/AuthPage";
import { Dashboard } from "./pages/Dashboard";
import { ResourcePage } from "./pages/ResourcePage";
import { TeamPage } from "./pages/TeamPage";
import { ChatPage } from "./pages/ChatPage";

type AuthContextValue = {
  user: UserProfile | null;
  ready: boolean;
  login: typeof signIn;
  signup: typeof register;
  logout: () => void;
  reloadProfile: () => Promise<void>;
};
const AuthContext = createContext<AuthContextValue | null>(null);
export const useAuth = () => {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
};

function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [ready, setReady] = useState(false);
  const reloadProfile = async () => setUser(await api.get<UserProfile>("/auth/me"));
  useEffect(() => {
    const expire = () => setUser(null);
    window.addEventListener("nexacx:session-expired", expire);
    if (sessionStorage.getItem("nexacx_access_token")) {
      reloadProfile().catch(() => clearSession()).finally(() => setReady(true));
    } else setReady(true);
    return () => window.removeEventListener("nexacx:session-expired", expire);
  }, []);

  const login = async (email: string, password: string) => {
    await signIn(email, password);
    await reloadProfile();
  };
  const signup = async (payload: { email: string; password: string; tenant_name: string }) => register(payload);
  const logout = () => {
    clearSession();
    setUser(null);
  };
  return <AuthContext.Provider value={{ user, ready, login, signup, logout, reloadProfile }}>{children}</AuthContext.Provider>;
}

function Protected({ children }: { children: React.ReactNode }) {
  const { user, ready } = useAuth();
  if (!ready) return <div className="boot-screen"><div className="brand-mark">N</div><span>Opening your workspace…</span></div>;
  return user ? <>{children}</> : <Navigate to="/login" replace />;
}

function ResourceRoute({ resource }: { resource: string }) {
  return <Protected><AppLayout><ResourcePage resource={resource} /></AppLayout></Protected>;
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<AuthPage />} />
          <Route path="/" element={<Protected><AppLayout><Dashboard /></AppLayout></Protected>} />
          <Route path="/customers" element={<ResourceRoute resource="customers" />} />
          <Route path="/orders" element={<ResourceRoute resource="orders" />} />
          <Route path="/invoices" element={<ResourceRoute resource="invoices" />} />
          <Route path="/payments" element={<ResourceRoute resource="payments" />} />
          <Route path="/refunds" element={<ResourceRoute resource="refunds" />} />
          <Route path="/knowledge" element={<ResourceRoute resource="knowledge" />} />
          <Route path="/audit" element={<ResourceRoute resource="audit" />} />
          <Route path="/admin/audit" element={<Navigate to="/audit" replace />} />
          <Route path="/team" element={<Protected><AppLayout><TeamPage /></AppLayout></Protected>} />
          <Route path="/assistant" element={<Protected><AppLayout><ChatPage /></AppLayout></Protected>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
