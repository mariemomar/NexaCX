import { FormEvent, useEffect, useState } from "react";
import { MailPlus, RefreshCw, Shield, UserRound, UserRoundX, Users } from "lucide-react";
import { api } from "../api";
import { Button, EmptyState, Loading, Modal, PageHeader, Toast } from "../components/UI";

type Member = { id: string; email: string; roles: string[] };
export function TeamPage() {
  const [members, setMembers] = useState<Member[]>([]);
  const [loading, setLoading] = useState(true);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState(false);
  const [saving, setSaving] = useState(false);

  async function load() {
    setLoading(true);
    try { const result = await api.get<{ data: Member[] }>("/team/"); setMembers(result.data); }
    catch (reason) { setMessage(reason instanceof Error ? reason.message : "Could not load members."); setError(true); }
    finally { setLoading(false); }
  }
  useEffect(() => { void load(); }, []);

  async function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true);
    const values = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const result = await api.post<{ invite_token: string; message: string }>("/team/invite", values);
      setInviteOpen(false); setMessage(`Invitation created. Share this invite token securely: ${result.invite_token}`); setError(false);
    } catch (reason) { setMessage(reason instanceof Error ? reason.message : "Could not create invitation."); setError(true); }
    finally { setSaving(false); }
  }
  async function remove(member: Member) {
    if (!window.confirm(`Remove ${member.email} from this workspace?`)) return;
    try { await api.delete("/team/delete", { email: member.email }); setMessage("Workspace member removed."); setError(false); await load(); }
    catch (reason) { setMessage(reason instanceof Error ? reason.message : "Could not remove member."); setError(true); }
  }

  return <>
    <PageHeader eyebrow="WORKSPACE SETTINGS" title="Team" description="Invite trusted teammates and manage workspace access." action={<><Button variant="secondary" onClick={() => void load()}><RefreshCw size={15} /> Refresh</Button><Button onClick={() => setInviteOpen(true)}><MailPlus size={16} /> Invite teammate</Button></>} />
    <div className="team-summary"><div className="team-summary-icon"><Users size={19} /></div><div><strong>{members.length} workspace {members.length === 1 ? "member" : "members"}</strong><span>Members share access according to their assigned role.</span></div><div className="role-legend"><span><Shield size={14} /> Manager</span><span><UserRound size={14} /> Agent</span></div></div>
    <section className="surface-card table-surface"><div className="table-section-heading"><div><h2>Workspace members</h2><p>People who can access this NexaCX workspace.</p></div><span className="count-pill">{members.length} total</span></div>
      {loading ? <Loading label="Loading workspace members" /> : members.length ? <div className="table-scroll"><table className="data-table"><thead><tr><th>Member</th><th>Role</th><th>Member ID</th><th /></tr></thead><tbody>{members.map((member) => <tr key={member.id}><td><div className="member-cell"><span className="member-avatar">{member.email.slice(0, 1).toUpperCase()}</span><span><strong>{member.email}</strong><small>Workspace account</small></span></div></td><td><span className="role-pill">{member.roles.join(", ") || "No role"}</span></td><td><code className="id-cell">{member.id}</code></td><td className="align-right"><button className="row-icon row-danger" title="Remove teammate" onClick={() => void remove(member)}><UserRoundX size={16} /></button></td></tr>)}</tbody></table></div> : <EmptyState title="Your team starts here" detail="Invite a colleague to share customer operations work." />}
    </section>
    <div className="team-note"><Shield size={16} /><span><strong>Role-based access</strong> · Managers can review audit events and manage members. Agents can work with customer operations.</span></div>
    {inviteOpen && <Modal title="Invite a teammate" onClose={() => setInviteOpen(false)}><form className="form-content" onSubmit={invite}><p className="form-intro">Create an invitation for someone in your workspace. Invite tokens are shown once after creation.</p><label className="form-field"><span>Work email <i>*</i></span><input type="email" name="email" autoComplete="email" required placeholder="teammate@company.com" /></label><label className="form-field"><span>Workspace role <i>*</i></span><select name="role_name" required defaultValue="Agent"><option value="Agent">Agent</option><option value="Manager">Manager</option></select></label><div className="modal-footer"><Button type="button" variant="secondary" onClick={() => setInviteOpen(false)}>Cancel</Button><Button type="submit" disabled={saving}>{saving ? "Creating invite…" : "Create invitation"}</Button></div></form></Modal>}
    {message && <Toast message={message} error={error} onClose={() => setMessage("")} />}
  </>;
}
