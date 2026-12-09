import { FormEvent, useState } from "react";
import { Bot, CheckCircle2, KeyRound, Send, ShieldCheck, Sparkles } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../App";
import { Button, PageHeader } from "../components/UI";

type Message = { role: "assistant" | "user"; text: string };
export function ChatPage() {
  const { user } = useAuth();
  const [widgetKey, setWidgetKey] = useState(user?.widget_key ?? "");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [chatToken, setChatToken] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [messages, setMessages] = useState<Message[]>([{ role: "assistant", text: "Hi there! I can help with order tracking, payments, invoices, and refunds. Verify a customer email to access account-specific support." }]);
  const [input, setInput] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  async function requestCode() {
    setBusy(true); setNotice("");
    try { const result = await api.post<{ message: string }>("/public/chat/request-otp", { widget_key: widgetKey, email }); setNotice(result.message); }
    catch (reason) { setNotice(reason instanceof Error ? reason.message : "Could not request a verification code."); }
    finally { setBusy(false); }
  }
  async function verify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setNotice("");
    try { const result = await api.post<{ chat_session_token: string }>("/public/chat/verify-otp", { widget_key: widgetKey, email, code }); setChatToken(result.chat_session_token); setNotice("Identity verified. Account-aware chat is enabled."); }
    catch (reason) { setNotice(reason instanceof Error ? reason.message : "Verification failed."); }
    finally { setBusy(false); }
  }
  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); const text = input.trim(); if (!text) return;
    setInput(""); setMessages((current) => [...current, { role: "user", text }]); setBusy(true);
    try {
      const response = await fetch("/api/v1/public/chat/", { method: "POST", headers: { "Content-Type": "application/json", ...(chatToken ? { Authorization: `Bearer ${chatToken}` } : {}) }, body: JSON.stringify({ message: text, widget_key: widgetKey, session_id: sessionId || null }) });
      const result = await response.json(); if (!response.ok) throw new Error(result.detail ?? "Assistant request failed.");
      setSessionId(result.session_id); setMessages((current) => [...current, { role: "assistant", text: result.reply || "I couldn’t find a response for that question." }]);
    } catch (reason) { setMessages((current) => [...current, { role: "assistant", text: reason instanceof Error ? reason.message : "Could not reach the assistant." }]); }
    finally { setBusy(false); }
  }
  return <>
    <PageHeader eyebrow="CUSTOMER EXPERIENCE" title="Assistant preview" description="Try the customer-facing assistant with your workspace configuration." />
    <div className="chat-layout"><section className="surface-card assistant-preview"><div className="assistant-banner"><span className="assistant-avatar"><Sparkles size={18} /></span><div><strong>NexaCX Assistant</strong><span><i className="live-dot" /> Online · Your support assistant</span></div><span className="preview-tag">PREVIEW</span></div><div className="chat-transcript" aria-live="polite">{messages.map((message, index) => <div className={`chat-line ${message.role}`} key={`${index}-${message.role}`}><span className="chat-line-avatar">{message.role === "assistant" ? <Bot size={15} /> : "Y"}</span><div><small>{message.role === "assistant" ? "NexaCX assistant" : "You"}</small><p>{message.text}</p></div></div>)}{busy && <div className="typing-indicator"><span /><span /><span /></div>}</div><form className="chat-composer" onSubmit={send}><input value={input} onChange={(event) => setInput(event.target.value)} disabled={!widgetKey} placeholder={widgetKey ? "Ask about an order, invoice, or refund…" : "Add your widget key to begin"} /><button className="send-button" aria-label="Send message" disabled={busy || !input.trim()}><Send size={16} /></button></form></section>
      <aside className="chat-side"><section className="surface-card config-card"><div className="side-card-heading"><span className="setup-icon"><KeyRound size={16} /></span><div><strong>Connect workspace</strong><small>Widget configuration</small></div></div><label className="form-field"><span>Widget key</span><input value={widgetKey} onChange={(event) => setWidgetKey(event.target.value)} placeholder="Paste your workspace widget key" /></label><div className="config-hint"><ShieldCheck size={14} /> Requests are scoped to this tenant’s assistant.</div></section>
      <section className="surface-card config-card"><div className="side-card-heading"><span className="setup-icon"><CheckCircle2 size={16} /></span><div><strong>Customer verification</strong><small>Optional account access</small></div></div><form onSubmit={verify}><label className="form-field"><span>Customer email</span><input value={email} onChange={(event) => setEmail(event.target.value)} type="email" required placeholder="customer@example.com" /></label><Button type="button" variant="secondary" className="full-button" disabled={busy || !email || !widgetKey} onClick={() => void requestCode()}>{busy ? "Please wait…" : "Request verification code"}</Button><label className="form-field field-gap"><span>Verification code</span><input value={code} onChange={(event) => setCode(event.target.value)} inputMode="numeric" placeholder="6-digit code" /></label><Button type="submit" className="full-button" disabled={busy || !code}>Verify customer</Button>{notice && <p className={`notice-text ${chatToken ? "notice-success" : ""}`}>{notice}</p>}</form></section><div className="chat-side-note"><ShieldCheck size={15} /><span>Verification uses your existing public chat OTP flow. The assistant does not receive staff access tokens.</span></div></aside></div>
  </>;
}
