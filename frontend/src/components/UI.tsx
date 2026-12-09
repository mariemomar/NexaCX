import { useEffect } from "react";
import { Check, X } from "lucide-react";

export function PageHeader({ eyebrow = "WORKSPACE", title, description, action }: { eyebrow?: string; title: string; description: string; action?: React.ReactNode }) {
  return <div className="page-heading"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>{action && <div className="heading-actions">{action}</div>}</div>;
}

export function Button({ children, variant = "primary", className = "", ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "danger" | "ghost" }) {
  return <button className={`button button-${variant} ${className}`} {...props}>{children}</button>;
}

export function Badge({ children }: { children: React.ReactNode }) {
  const value = String(children ?? "unknown").toLowerCase().replaceAll(" ", "_");
  return <span className={`badge badge-${value}`}>{children}</span>;
}

export function Modal({ title, children, onClose, wide = false }: { title: string; children: React.ReactNode; onClose: () => void; wide?: boolean }) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return <div className="modal-overlay" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><section className={`modal-card ${wide ? "modal-wide" : ""}`}><header className="modal-header"><div><div className="eyebrow">NEXACX WORKSPACE</div><h2>{title}</h2></div><button className="icon-button" aria-label="Close" onClick={onClose}><X size={18} /></button></header>{children}</section></div>;
}

export function Toast({ message, onClose, error = false }: { message: string; onClose: () => void; error?: boolean }) {
  useEffect(() => { const timer = window.setTimeout(onClose, 4500); return () => window.clearTimeout(timer); }, [message, onClose]);
  return <div role="status" className={`toast ${error ? "toast-error" : ""}`}><span className="toast-icon">{error ? <X size={16} /> : <Check size={16} />}</span>{message}<button onClick={onClose} className="toast-close" aria-label="Dismiss"><X size={15} /></button></div>;
}

export function Loading({ label = "Loading workspace" }: { label?: string }) {
  return <div className="loading-state"><span className="spinner" />{label}…</div>;
}

export function EmptyState({ title, detail }: { title: string; detail: string }) {
  return <div className="empty-state"><span className="empty-art">✳</span><strong>{title}</strong><span>{detail}</span></div>;
}

export function formatDate(value?: string | null) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}

export function formatMoney(value?: number | string | null, currency = "USD") {
  return new Intl.NumberFormat(undefined, { style: "currency", currency }).format(Number(value ?? 0));
}
