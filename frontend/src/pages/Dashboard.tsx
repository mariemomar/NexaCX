import { useEffect, useState } from "react";
import { ArrowRight, ArrowUpRight, ExternalLink, BadgeDollarSign, CircleDollarSign, FileText, Plus, ShieldCheck, Users, WalletCards } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { Badge, EmptyState, formatDate, Loading, PageHeader } from "../components/UI";

type Collection = { total?: number; data?: Record<string, unknown>[] } | Record<string, unknown>[];
type Summary = { customers: number; invoices: number; orders: number; payments: number; refunds: number; events: Record<string, unknown>[] };
const fetchCount = async (path: string) => {
  const result = await api.get<Collection>(path);
  return Array.isArray(result) ? result.length : (result.total ?? result.data?.length ?? 0);
};

export function Dashboard() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    Promise.allSettled([
      fetchCount("/customers/"), fetchCount("/invoices/"), fetchCount("/orders/"),
      fetchCount("/payments/"), fetchCount("/refund/"), api.get<Record<string, unknown>[]>("/audit/events?limit=5"),
    ]).then((results) => {
      setSummary({ customers: val(results[0]), invoices: val(results[1]), orders: val(results[2]), payments: val(results[3]), refunds: val(results[4]), events: results[5].status === "fulfilled" ? results[5].value : [] });
      if (results.slice(0, 5).every((item) => item.status === "rejected")) setError("We could not load workspace metrics. Check your connection and refresh.");
    });
  }, []);
  if (!summary) return <Loading label="Preparing your overview" />;
  const metrics = [
    { label: "Customers", value: summary.customers, note: "In your workspace", icon: Users, tint: "mint", trend: "Manage relationships", to: "/customers" },
    { label: "Orders", value: summary.orders, note: "Across your customers", icon: FileText, tint: "lavender", trend: "Track fulfillment", to: "/orders" },
    { label: "Invoices", value: summary.invoices, note: "Billing documents", icon: CircleDollarSign, tint: "amber", trend: "Review billing", to: "/invoices" },
    { label: "Refund requests", value: summary.refunds, note: "Awaiting review", icon: WalletCards, tint: "rose", trend: "Open refund queue", to: "/refunds" },
  ];
  return <>
    <PageHeader eyebrow={`${new Intl.DateTimeFormat(undefined, { weekday: "long" }).format(new Date()).toUpperCase()} · YOUR WORKSPACE`} title="Good morning" description="Here’s the latest across your customer operations." action={<Link className="button button-primary" to="/customers"><Plus size={16} /> Add customer</Link>} />
    {error && <div className="inline-alert">{error}</div>}
    <section className="metrics-grid">{metrics.map(({ label, value, note, icon: Icon, tint, trend, to }, index) => <Link to={to} className="metric-card" key={label}><div className="metric-top"><span className={`metric-icon ${tint}`}><Icon size={18} /></span><span className="metric-index">0{index + 1}</span></div><div className="metric-value">{value.toLocaleString()}</div><div className="metric-label">{label}</div><div className="metric-bottom"><span>{note}</span><span className="metric-trend">{trend} <ArrowUpRight size={13} /></span></div></Link>)}</section>
    <section className="dashboard-grid"><div className="surface-card activity-card"><div className="surface-heading"><div><div className="eyebrow">AUDIT LOG</div><h2>Recent activity</h2></div><Link className="text-link" to="/audit">Full history <ArrowRight size={14} /></Link></div>{summary.events.length ? <div className="activity-list">{summary.events.map((event, i) => <div className="activity-row" key={String(event.id ?? i)}><div className="activity-icon"><ShieldCheck size={15} /></div><div className="activity-main"><strong>{String(event.action ?? "Workspace activity").replaceAll("_", " ")}</strong><span>{String(event.resource_type ?? "Activity")} · {formatDate(String(event.created_at ?? ""))}</span></div><Badge>{String(event.outcome ?? "success")}</Badge></div>)}</div> : <EmptyState title="Nothing to review yet" detail="Workspace activity will appear here as your team works." />}</div>
      <div className="surface-card quick-card"><div className="surface-heading"><div><div className="eyebrow">GET STARTED</div><h2>Quick actions</h2></div><span className="soft-label">Your workspace</span></div><div className="quick-links"><Quick to="/invoices" icon={<BadgeDollarSign size={17} />} title="Create an invoice" desc="Bill a customer" /><Quick to="/payments" icon={<CircleDollarSign size={17} />} title="Record a payment" desc="Simulate payment activity" /><Quick to="/refunds" icon={<WalletCards size={17} />} title="Review refunds" desc="Handle approval requests" /><Quick to="/knowledge" icon={<FileText size={17} />} title="Add to knowledge" desc="Upload support content" /></div></div></section>
    <div className="overview-footer"><div><span className="live-dot" /> Workspace data is up to date</div><Link to="/assistant">Try the customer assistant <ExternalLink size={13} /></Link></div>
  </>;
}

function val(result: PromiseSettledResult<number>) { return result.status === "fulfilled" ? result.value : 0; }
function Quick({ to, icon, title, desc }: { to: string; icon: React.ReactNode; title: string; desc: string }) { return <Link to={to} className="quick-action"><span>{icon}</span><div><strong>{title}</strong><small>{desc}</small></div><ArrowRight size={15} /></Link>; }
