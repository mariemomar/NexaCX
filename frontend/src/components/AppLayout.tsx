import { NavLink, useLocation } from "react-router-dom";
import { Activity, Bot, ChevronDown, CircleHelp, CreditCard, FileText, LayoutDashboard, LogOut, Menu, ReceiptText, Settings2, ShieldCheck, Users, WalletCards, X } from "lucide-react";
import { useState } from "react";
import { useAuth } from "../App";

const links = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/customers", label: "Customers", icon: Users },
  { to: "/orders", label: "Orders", icon: ReceiptText },
  { to: "/invoices", label: "Invoices", icon: FileText },
  { to: "/payments", label: "Payments", icon: WalletCards },
  { to: "/refunds", label: "Refunds", icon: CreditCard },
  { to: "/knowledge", label: "Knowledge base", icon: Settings2 },
];
const manage = [
  { to: "/team", label: "Team", icon: Users },
  { to: "/audit", label: "Audit trail", icon: ShieldCheck },
  { to: "/assistant", label: "Assistant preview", icon: Bot },
];

export function AppLayout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const page = [...links, ...manage].find((item) => item.to === location.pathname)?.label ?? "Workspace";
  return (
    <div className="app-shell">
      {open && <button aria-label="Close navigation" className="mobile-scrim" onClick={() => setOpen(false)} />}
      <aside className={`sidebar ${open ? "sidebar-open" : ""}`}>
        <div className="brand"><span className="brand-mark">N</span><span className="brand-copy">NexaCX<small>Customer operations</small></span><button className="icon-button nav-close" onClick={() => setOpen(false)}><X size={18} /></button></div>
        <div className="workspace-switch"><span className="workspace-icon">{(user?.tenant_name ?? "N").slice(0, 1).toUpperCase()}</span><span className="workspace-name">{user?.tenant_name ?? "Workspace"}<small>Business workspace</small></span><ChevronDown size={15} /></div>
        <nav className="side-nav"><p className="nav-caption">Workspace</p>{links.map(({ to, label, icon: Icon, end }) => <NavLink key={to} to={to} end={end} onClick={() => setOpen(false)} className={({ isActive }) => `nav-item ${isActive ? "nav-active" : ""}`}><Icon size={17} strokeWidth={1.8} /><span>{label}</span></NavLink>)}<p className="nav-caption nav-caption-lower">Manage</p>{manage.map(({ to, label, icon: Icon }) => <NavLink key={to} to={to} onClick={() => setOpen(false)} className={({ isActive }) => `nav-item ${isActive ? "nav-active" : ""}`}><Icon size={17} strokeWidth={1.8} /><span>{label}</span></NavLink>)}</nav>
        <div className="sidebar-bottom"><button className="help-link"><CircleHelp size={17} /> Help center <span className="help-dot">↗</span></button><div className="user-card"><div className="user-avatar">{user?.email.slice(0, 1).toUpperCase()}</div><div className="user-copy"><strong>{user?.email}</strong><span>Workspace admin</span></div><button className="icon-button logout" title="Sign out" onClick={logout}><LogOut size={16} /></button></div></div>
      </aside>
      <main className="main-area"><header className="topbar"><div className="topbar-left"><button className="icon-button menu-open" onClick={() => setOpen(true)}><Menu size={19} /></button><div className="breadcrumbs"><span>Workspace</span><span className="crumb-slash">/</span><strong>{page}</strong></div></div><div className="topbar-right"><div className="secure-status"><Activity size={14} /> All systems operational</div><button className="top-avatar" title={user?.email}>{user?.email.slice(0, 1).toUpperCase()}</button></div></header><div className="page-container">{children}</div></main>
    </div>
  );
}
