import { FormEvent, useEffect, useMemo, useState } from "react";
import { Check, Download, FilePlus2, Pencil, Plus, RefreshCw, Search, ShieldCheck, Trash2, X } from "lucide-react";
import { api } from "../api";
import { Badge, Button, EmptyState, formatDate, formatMoney, Loading, Modal, PageHeader, Toast } from "../components/UI";

type Row = Record<string, unknown> & { id?: string };
type Field = { name: string; label: string; type?: string; required?: boolean; options?: [string, string][] };
type Config = { title: string; subtitle: string; path: string; columns: [string, string][]; fields?: Field[]; edit?: "patch" | "invoice"; actions?: boolean; upload?: boolean };

const configs: Record<string, Config> = {
  customers: { title: "Customers", subtitle: "Get to know the people and businesses you serve.", path: "/customers/", columns: [["name", "Customer"], ["email", "Email address"], ["phone", "Phone"], ["company", "Company"], ["created_at", "Added"]], edit: "patch", fields: [{ name: "name", label: "Full name", required: true }, { name: "email", label: "Email address", type: "email", required: true }, { name: "phone", label: "Phone" }, { name: "company", label: "Company" }] },
  orders: { title: "Orders", subtitle: "Follow order status and customer fulfillment in one place.", path: "/orders/", columns: [["id", "Order"], ["customer_id", "Customer ID"], ["status", "Status"], ["total_amount", "Total"], ["created_at", "Created"]], edit: "patch", fields: [{ name: "customer_id", label: "Customer", type: "select:customers", required: true }, { name: "total_amount", label: "Total amount", type: "number", required: true }, { name: "status", label: "Status", type: "select", options: [["pending", "Pending"], ["processing", "Processing"], ["shipped", "Shipped"], ["delivered", "Delivered"], ["cancelled", "Cancelled"]] }, { name: "notes", label: "Notes", type: "textarea" }] },
  invoices: { title: "Invoices", subtitle: "Manage customer billing and payment status.", path: "/invoices/", columns: [["invoice_number", "Invoice"], ["customer_id", "Customer ID"], ["status", "Status"], ["total_amount", "Amount"], ["due_date", "Due date"]], edit: "invoice", fields: [{ name: "customer_id", label: "Customer", type: "select:customers", required: true }, { name: "invoice_number", label: "Invoice number", required: true }, { name: "total_amount", label: "Total amount", type: "number", required: true }, { name: "status", label: "Status", type: "select", options: [["draft", "Draft"], ["issued", "Issued"]] }, { name: "due_date", label: "Due date", type: "datetime-local" }] },
  payments: { title: "Payments", subtitle: "Review transactions recorded in your workspace.", path: "/payments/", columns: [["id", "Transaction"], ["invoice_id", "Invoice ID"], ["status", "Status"], ["amount", "Amount"], ["created_at", "Created"]], fields: [{ name: "invoice_id", label: "Invoice", type: "select:invoices", required: true }, { name: "amount", label: "Amount", type: "number", required: true }, { name: "simulate_outcome", label: "Gateway result", type: "select", options: [["succeeded", "Succeeded"], ["failed", "Failed"]] }] },
  refunds: { title: "Refunds", subtitle: "Issue refunds and review approval requests.", path: "/refund/", columns: [["id", "Request"], ["customer_id", "Customer ID"], ["reason", "Reason"], ["status", "Status"], ["amount", "Amount"]], fields: [{ name: "payment_transaction_id", label: "Payment transaction", type: "select:payments", required: true }, { name: "amount", label: "Refund amount", type: "number", required: true }, { name: "reason", label: "Reason", type: "textarea" }] },
  knowledge: { title: "Knowledge base", subtitle: "Keep the assistant grounded in your support materials.", path: "/knowledge/", columns: [["title", "Document"], ["category", "Category"], ["source_type", "Format"], ["chunk_count", "Chunks"], ["status", "Status"], ["updated_at", "Updated"]], actions: true, upload: true, fields: [{ name: "file", label: "Choose a PDF or DOCX file", type: "file", required: true }, { name: "title", label: "Document title" }, { name: "category", label: "Category" }] },
  audit: { title: "Audit trail", subtitle: "Review sensitive actions recorded for this workspace.", path: "/audit/events?limit=100", columns: [["created_at", "When"], ["action", "Action"], ["resource_type", "Resource"], ["resource_id", "Resource ID"], ["outcome", "Result"], ["ip_address", "IP address"]] },
};

export function ResourcePage({ resource }: { resource: string }) {
  const config = configs[resource];
  const [rows, setRows] = useState<Row[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [modal, setModal] = useState(false);
  const [editing, setEditing] = useState<Row | null>(null);
  const [options, setOptions] = useState<Record<string, [string, string][]>>({});
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState(false);
  const [formError, setFormError] = useState("");

  async function load() {
    setLoading(true);
    try {
      const response = await api.get<{ data?: Row[] } | Row[]>(config.path);
      setRows(Array.isArray(response) ? response : response.data ?? []);
    } catch (reason) { setRows([]); setMessage(reason instanceof Error ? reason.message : "Could not load records."); setError(true); }
    finally { setLoading(false); }
  }
  useEffect(() => { void load(); }, [resource]);

  const filtered = useMemo(() => rows.filter((row) => Object.values(row).some((value) => String(value ?? "").toLowerCase().includes(query.toLowerCase()))), [rows, query]);

  async function openCreate() {
    const dependencies: Record<string, [string, string][]> = {};
    for (const field of config.fields ?? []) {
      if (!field.type?.startsWith("select:")) continue;
      const target = field.type.split(":")[1];
      const list = await api.get<{ data?: Row[] } | Row[]>(configs[target]?.path ?? `/${target}/`);
      const records = Array.isArray(list) ? list : list.data ?? [];
      dependencies[field.name] = records.map((item) => [String(item.id), String(item.name ?? item.invoice_number ?? `${item.status} · ${item.amount ?? item.total_amount ?? ""}`)]);
    }
    setOptions(dependencies); setEditing(null); setFormError(""); setModal(true);
  }
  function openEdit(row: Row) { setEditing(row); setFormError(""); setModal(true); }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setFormError("");
    const form = new FormData(event.currentTarget);
    try {
      if (resource === "knowledge") {
        const body = new FormData(); body.append("file", form.get("file") as Blob);
        if (form.get("title")) body.append("title", String(form.get("title")));
        body.append("category", String(form.get("category") || "general")); body.append("force_reindex", "false");
        await api.upload(config.path + "upload", body);
      } else if (editing) {
        const body = Object.fromEntries([...form.entries()].filter(([, value]) => value !== ""));
        if (resource === "invoices") await api.patch(`/invoices/${editing.id}/status`, { status: body.status });
        else await api.patch(`${config.path.replace(/\/$/, "")}/${editing.id}`, body);
      } else {
        const body: Record<string, unknown> = Object.fromEntries([...form.entries()].filter(([, value]) => value !== ""));
        if (resource === "customers") for (const key of ["phone", "company"]) if (!body[key]) body[key] = null;
        if (resource === "invoices" && body.due_date) body.due_date = new Date(String(body.due_date)).toISOString();
        const headers = resource === "refunds" ? { "Idempotency-Key": crypto.randomUUID() } : undefined;
        const target = resource === "payments" ? "/payments/simulate" : config.path;
        await api.post(target, body, headers);
      }
      setModal(false); setMessage(editing ? "Changes saved." : "Record created."); setError(false); await load();
    } catch (reason) { setFormError(reason instanceof Error ? reason.message : "Could not save changes."); }
    finally { setSaving(false); }
  }

  async function remove(row: Row) {
    if (!window.confirm(`Delete ${String(row.title ?? row.name ?? "this record")}? This action cannot be undone.`)) return;
    try { await api.delete(`${config.path.replace(/\/$/, "")}/${row.id}`); setMessage("Record deleted."); setError(false); await load(); }
    catch (reason) { setMessage(reason instanceof Error ? reason.message : "Could not delete record."); setError(true); }
  }

  async function decide(row: Row, decision: "approve" | "reject") {
    const note = window.prompt(decision === "approve" ? "Add an optional reviewer note" : "Enter a reason for rejecting this refund");
    if (note === null) return;
    try {
      await api.post(`/refund/${decision}`, { refund_request_id: row.id, note }, { "Idempotency-Key": crypto.randomUUID() });
      setMessage(`Refund ${decision === "approve" ? "approved" : "rejected"}.`); setError(false); await load();
    } catch (reason) { setMessage(reason instanceof Error ? reason.message : "Could not update refund."); setError(true); }
  }

  const titleAction = resource === "audit" ? <Button variant="secondary" onClick={() => void load()}><RefreshCw size={15} /> Refresh</Button> : resource === "knowledge" ? <Button onClick={() => void openCreate()}><FilePlus2 size={16} /> Upload document</Button> : <Button onClick={() => void openCreate()}><Plus size={16} /> {resource === "refunds" ? "Issue refund" : resource === "payments" ? "Simulate payment" : `Add ${resource.slice(0, -1)}`}</Button>;

  return <>
    <PageHeader eyebrow={resource === "audit" ? "SECURITY & COMPLIANCE" : "CUSTOMER OPERATIONS"} title={config.title} description={config.subtitle} action={titleAction} />
    <section className="surface-card table-surface"><div className="table-toolbar"><div className="table-search"><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder={`Search ${config.title.toLowerCase()}…`} /></div><div className="table-toolbar-right"><span>{rows.length} {rows.length === 1 ? "record" : "records"}</span><button className="icon-button" title="Refresh" onClick={() => void load()}><RefreshCw size={16} /></button></div></div>
      {loading ? <Loading label={`Loading ${config.title.toLowerCase()}`} /> : filtered.length ? <div className="table-scroll"><table className="data-table"><thead><tr>{config.columns.map(([key, label]) => <th key={key}>{label}</th>)}{(config.edit || config.actions || resource === "refunds") && <th className="actions-heading">Actions</th>}</tr></thead><tbody>{filtered.map((row, index) => <tr key={String(row.id ?? index)}>{config.columns.map(([key]) => <td key={key}>{renderCell(key, row[key], row)}</td>)}{(config.edit || config.actions || resource === "refunds") && <td><div className="row-actions">{resource === "refunds" && row.status === "pending_approval" ? <><Button className="button-compact" onClick={() => void decide(row, "approve")}><Check size={13} /> Approve</Button><Button className="button-compact" variant="danger" onClick={() => void decide(row, "reject")}><X size={13} /> Reject</Button></> : config.edit ? <><button className="row-icon" title="Edit" onClick={() => openEdit(row)}><Pencil size={14} /></button><button className="row-icon row-danger" title="Delete" onClick={() => void remove(row)}><Trash2 size={14} /></button></> : config.actions ? <button className="row-icon row-danger" title="Delete" onClick={() => void remove(row)}><Trash2 size={14} /></button> : resource === "payments" ? <button className="row-icon" title="Copy transaction ID" onClick={() => navigator.clipboard.writeText(String(row.id))}><Download size={14} /></button> : <span className="muted">—</span>}</div></td>}</tr>)}</tbody></table></div> : <EmptyState title={query ? "No matching records" : `No ${config.title.toLowerCase()} yet`} detail={query ? "Try a different search term." : "Your workspace records will appear here."} />}
    </section>
    {modal && <Modal title={`${editing ? "Update" : resource === "knowledge" ? "Upload knowledge document" : "Create"} ${resource === "knowledge" ? "" : config.title.slice(0, -1).toLowerCase()}`} onClose={() => setModal(false)}><form className="form-content" onSubmit={submit}>
      {(editing ? config.fields?.filter((field) => resource === "invoices" ? field.name === "status" : ["name", "email", "phone", "company", "status", "total_amount", "notes"].includes(field.name)) : config.fields)?.map((field) => <FormField key={field.name} field={field} value={editing?.[field.name]} options={options[field.name]} />)}
      {formError && <div className="form-error">{formError}</div>}<div className="modal-footer"><Button variant="secondary" type="button" onClick={() => setModal(false)}>Cancel</Button><Button type="submit" disabled={saving}>{saving ? "Saving…" : editing ? "Save changes" : "Create"}</Button></div>
    </form></Modal>}
    {message && <Toast message={message} error={error} onClose={() => setMessage("")} />}
  </>;
}

function renderCell(key: string, value: unknown, row: Row) {
  if (key.endsWith("_at") || key === "due_date") return <span className="cell-secondary">{formatDate(value ? String(value) : null)}</span>;
  if (key === "amount" || key === "total_amount") return <strong className="amount-cell">{formatMoney(value as number, String(row.currency ?? "USD"))}</strong>;
  if (["status", "outcome"].includes(key)) return <Badge>{String(value ?? "unknown")}</Badge>;
  if (key === "action") return <span className="action-cell"><ShieldCheck size={14} /> {String(value ?? "—")}</span>;
  if (key === "id" || key.endsWith("_id")) return <span className="id-cell" title={String(value ?? "")}>{String(value ?? "—").slice(0, 10)}{String(value ?? "").length > 10 ? "…" : ""}</span>;
  return <span className={key === "name" || key === "title" || key === "invoice_number" ? "cell-primary" : ""}>{String(value ?? "—")}</span>;
}

function FormField({ field, value, options }: { field: Field; value?: unknown; options?: [string, string][] }) {
  const common = { name: field.name, required: field.required, defaultValue: value === undefined ? undefined : String(value) };
  const selectOptions = field.type === "select" ? field.options : options;
  return <label className="form-field"><span>{field.label}{field.required && <i> *</i>}</span>
    {field.type === "textarea" ? <textarea {...common} rows={3} /> : field.type?.startsWith("select") ? <select {...common}><option value="">Select…</option>{selectOptions?.map(([option, label]) => <option key={option} value={option}>{label}</option>)}</select> : <input {...common} type={field.type ?? "text"} step={field.type === "number" ? "0.01" : undefined} accept={field.type === "file" ? ".pdf,.docx" : undefined} />}
  </label>;
}
