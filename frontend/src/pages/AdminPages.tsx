import { FormEvent, useEffect, useState } from 'react'
import { BarChart, DonutChart } from '../components/Charts'
import {
  type AdminAnalytics,
  type AdminUser,
  type HealthContent,
  type SystemMonitoring,
  approveWorker,
  assignPatientToWorker,
  createAdminFacility,
  createHealthContent,
  deleteAdminFacility,
  deleteHealthContent,
  getSystemMonitoring,
  listAdminAnalytics,
  listAdminContent,
  listAdminFacilities,
  listAdminUsers,
  listAssignments,
  listAuditLogs,
  rejectWorker,
  updateUserStatus,
} from '../services/api'

export function AdminDashboardPage({ section }: { section: string }) {
  const [analytics, setAnalytics] = useState<AdminAnalytics | null>(null)
  const [system, setSystem] = useState<SystemMonitoring | null>(null)
  const [users, setUsers] = useState<AdminUser[]>([])
  const [assignments, setAssignments] = useState<Array<{ id: number; patient_name: string; worker_name: string }>>([])
  const [content, setContent] = useState<HealthContent[]>([])
  const [facilities, setFacilities] = useState<Array<{ id: number; name: string; facility_type: string; region: string | null; address: string; phone_number: string | null }>>([])
  const [auditLogs, setAuditLogs] = useState<Array<{ id: number; actor_id: number | null; action: string; entity_type: string; entity_id: number | null; details: string | null; created_at: string }>>([])
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('')
  const [assignPatientId, setAssignPatientId] = useState('')
  const [assignWorkerId, setAssignWorkerId] = useState('')
  const [contentForm, setContentForm] = useState({
    title: '', description: '', category: 'Preventive Healthcare', language_code: 'en',
    body: '', publication_date: new Date().toISOString().slice(0, 10), status: 'published', source_name: 'WHO',
  })
  const [facForm, setFacForm] = useState({ name: '', facility_type: 'phc', address: '', region: '', phone_number: '', emergency_available: false })
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  const loadAll = async () => {
    try {
      const [a, s, u, asgn, c, f, logs] = await Promise.all([
        listAdminAnalytics(),
        getSystemMonitoring(),
        listAdminUsers(),
        listAssignments(),
        listAdminContent(),
        listAdminFacilities(),
        listAuditLogs(),
      ])
      setAnalytics(a)
      setSystem(s)
      setUsers(u)
      setAssignments(asgn)
      setContent(c)
      setFacilities(f)
      setAuditLogs(logs)
      setErr('')
    } catch {
      setErr('Administrator access is required to load platform metrics.')
    }
  }

  useEffect(() => {
    loadAll()
  }, [])

  const handleSearchUsers = async (e: FormEvent) => {
    e.preventDefault()
    setUsers(await listAdminUsers(search, roleFilter))
  }

  const handleApprove = async (id: number) => {
    await approveWorker(id)
    setMsg('Staff account approved.')
    await loadAll()
  }

  const handleReject = async (id: number) => {
    await rejectWorker(id, 'Verification details incomplete')
    setMsg('Staff account marked as rejected.')
    await loadAll()
  }

  const handleToggleUser = async (u: AdminUser) => {
    try {
      await updateUserStatus(u.id, !u.is_active)
      setMsg(`User ${u.full_name} ${!u.is_active ? 'activated' : 'deactivated'}.`)
      await loadAll()
    } catch (error: any) {
      setErr(error.response?.data?.detail || 'Could not update user status.')
    }
  }

  const handleAssign = async (e: FormEvent) => {
    e.preventDefault()
    if (!assignPatientId || !assignWorkerId) return
    try {
      await assignPatientToWorker(Number(assignPatientId), Number(assignWorkerId))
      setMsg('Patient assigned to healthcare worker.')
      setAssignPatientId('')
      setAssignWorkerId('')
      await loadAll()
    } catch (error: any) {
      setErr(error.response?.data?.detail || 'Assignment failed.')
    }
  }

  const handlePublish = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await createHealthContent(contentForm)
      setMsg('Health education article saved.')
      setContentForm({ ...contentForm, title: '', description: '', body: '' })
      await loadAll()
    } catch {
      setErr('Unable to save article.')
    }
  }

  const handleAddFacility = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await createAdminFacility(facForm)
      setMsg('Facility added to verified directory.')
      setFacForm({ name: '', facility_type: 'phc', address: '', region: '', phone_number: '', emergency_available: false })
      await loadAll()
    } catch {
      setErr('Unable to add facility.')
    }
  }

  const patientsList = users.filter((u) => u.role === 'patient')
  const workersList = users.filter((u) => u.role === 'healthcare_worker')

  if (section === 'admin_users') {
    return (
      <section className="page-container">
        <div className="page-header"><div><p className="eyebrow">ADMINISTRATION</p><h1>Users, Staff Approvals &amp; Assignments</h1></div></div>
        {msg && <p className="alert alert-success">{msg}</p>}
        {err && <p className="alert alert-error">{err}</p>}
        <article className="panel">
          <h3>Assign Patient to Healthcare Worker</h3>
          <form className="inline-form" onSubmit={handleAssign}>
            <select required value={assignPatientId} onChange={(e) => setAssignPatientId(e.target.value)}>
              <option value="">Select patient</option>
              {patientsList.map((p) => <option key={p.id} value={p.id}>{p.full_name} ({p.email})</option>)}
            </select>
            <select required value={assignWorkerId} onChange={(e) => setAssignWorkerId(e.target.value)}>
              <option value="">Select worker / doctor</option>
              {workersList.map((w) => <option key={w.id} value={w.id}>{w.full_name} {w.is_doctor ? '(Doctor)' : '(Worker)'}</option>)}
            </select>
            <button className="btn btn-primary btn-sm" type="submit">Assign</button>
          </form>
          {assignments.length > 0 && (
            <div className="chip-row">
              {assignments.map((a) => <span className="chip" key={a.id}>{a.patient_name} → {a.worker_name}</span>)}
            </div>
          )}
        </article>
        <article className="panel">
          <h3>All Accounts ({users.length})</h3>
          <form className="inline-form" onSubmit={handleSearchUsers}>
            <input placeholder="Search name or email" value={search} onChange={(e) => setSearch(e.target.value)} />
            <select value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)}>
              <option value="">All roles</option>
              <option value="patient">Patients</option>
              <option value="healthcare_worker">Doctors &amp; Workers</option>
              <option value="admin">Administrators</option>
            </select>
            <button className="btn btn-outline btn-sm" type="submit">Filter</button>
          </form>
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td><strong>{u.full_name}</strong>{u.specialization && <small className="block">{u.specialization}</small>}</td>
                    <td>{u.email}</td>
                    <td>{u.is_doctor ? 'Doctor' : u.role.replace('_', ' ')}</td>
                    <td>
                      <span className={`badge ${u.is_active ? 'badge-ok' : 'badge-err'}`}>{u.is_active ? 'Active' : 'Inactive'}</span>
                      {u.role === 'healthcare_worker' && (
                        <span className={`badge ${u.worker_approved ? 'badge-ok' : 'badge-warn'}`}>
                          {u.approval_status || (u.worker_approved ? 'approved' : 'pending')}
                        </span>
                      )}
                    </td>
                    <td className="row-actions">
                      {u.role === 'healthcare_worker' && !u.worker_approved && (
                        <>
                          <button className="btn btn-primary btn-sm" onClick={() => handleApprove(u.id)}>Approve</button>
                          <button className="btn btn-outline btn-sm" onClick={() => handleReject(u.id)}>Reject</button>
                        </>
                      )}
                      <button className="btn btn-ghost btn-sm" onClick={() => handleToggleUser(u)}>
                        {u.is_active ? 'Deactivate' : 'Activate'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </article>
      </section>
    )
  }

  if (section === 'admin_content') {
    return (
      <section className="page-container">
        <div className="page-header"><div><p className="eyebrow">ADMINISTRATION</p><h1>Health Content &amp; Facility Directory</h1></div></div>
        {msg && <p className="alert alert-success">{msg}</p>}
        {err && <p className="alert alert-error">{err}</p>}
        <div className="two-col-grid">
          <article className="panel">
            <h3>Publish Health Education Guide</h3>
            <form className="stack-form" onSubmit={handlePublish}>
              <input required placeholder="Title" value={contentForm.title} onChange={(e) => setContentForm({ ...contentForm, title: e.target.value })} />
              <div className="form-row">
                <input required placeholder="Category" value={contentForm.category} onChange={(e) => setContentForm({ ...contentForm, category: e.target.value })} />
                <select value={contentForm.language_code} onChange={(e) => setContentForm({ ...contentForm, language_code: e.target.value })}>
                  <option value="en">English</option><option value="hi">Hindi</option><option value="mr">Marathi</option><option value="bn">Bengali</option>
                </select>
              </div>
              <div className="form-row">
                <input placeholder="Source (e.g. WHO / MoHFW)" value={contentForm.source_name} onChange={(e) => setContentForm({ ...contentForm, source_name: e.target.value })} />
                <select value={contentForm.status} onChange={(e) => setContentForm({ ...contentForm, status: e.target.value })}>
                  <option value="published">Published</option><option value="draft">Draft</option>
                </select>
              </div>
              <textarea required placeholder="Short summary" value={contentForm.description} onChange={(e) => setContentForm({ ...contentForm, description: e.target.value })} />
              <textarea required placeholder="Full guide text" value={contentForm.body} onChange={(e) => setContentForm({ ...contentForm, body: e.target.value })} />
              <button className="btn btn-primary" type="submit">Save article</button>
            </form>
          </article>
          <article className="panel">
            <h3>Add Healthcare Facility</h3>
            <form className="stack-form" onSubmit={handleAddFacility}>
              <input required placeholder="Facility name" value={facForm.name} onChange={(e) => setFacForm({ ...facForm, name: e.target.value })} />
              <div className="form-row">
                <select value={facForm.facility_type} onChange={(e) => setFacForm({ ...facForm, facility_type: e.target.value })}>
                  <option value="hospital">Hospital</option><option value="phc">Primary Health Centre</option><option value="clinic">Clinic</option><option value="lab">Diagnostic Lab</option><option value="pharmacy">Pharmacy</option>
                </select>
                <input placeholder="Region / City" value={facForm.region} onChange={(e) => setFacForm({ ...facForm, region: e.target.value })} />
              </div>
              <input required placeholder="Address" value={facForm.address} onChange={(e) => setFacForm({ ...facForm, address: e.target.value })} />
              <input placeholder="Phone number" value={facForm.phone_number} onChange={(e) => setFacForm({ ...facForm, phone_number: e.target.value })} />
              <label className="checkbox-label"><input type="checkbox" checked={facForm.emergency_available} onChange={(e) => setFacForm({ ...facForm, emergency_available: e.target.checked })} /> 24/7 Emergency services confirmed</label>
              <button className="btn btn-primary" type="submit">Add facility</button>
            </form>
          </article>
        </div>
        <div className="two-col-grid">
          <article className="panel">
            <h3>Articles ({content.length})</h3>
            <div className="list-stack">
              {content.map((item) => (
                <div className="list-row" key={item.id}>
                  <div><strong>{item.title}</strong><small>{item.category} · {item.language_code} · {item.status || 'published'}</small></div>
                  <button className="btn btn-ghost btn-sm" onClick={async () => { if (!window.confirm('Delete this article?')) return; await deleteHealthContent(item.id); await loadAll() }}>Delete</button>
                </div>
              ))}
            </div>
          </article>
          <article className="panel">
            <h3>Directory Facilities ({facilities.length})</h3>
            <div className="list-stack">
              {facilities.map((f) => (
                <div className="list-row" key={f.id}>
                  <div><strong>{f.name}</strong><small>{f.facility_type} · {f.region || f.address}</small></div>
                  <button className="btn btn-ghost btn-sm" onClick={async () => { if (!window.confirm('Delete this facility?')) return; await deleteAdminFacility(f.id); await loadAll() }}>Delete</button>
                </div>
              ))}
            </div>
          </article>
        </div>
      </section>
    )
  }

  if (section === 'admin_monitoring') {
    return (
      <section className="page-container">
        <div className="page-header">
          <div><p className="eyebrow">SYSTEM HEALTH</p><h1>Live Monitoring &amp; Audit Logs</h1></div>
          <button className="btn btn-outline btn-sm" onClick={loadAll}>Refresh</button>
        </div>
        {system && (
          <>
            <div className="kpi-grid">
              <article className="kpi-card"><span>API Requests</span><strong>{system.metrics.total_requests}</strong></article>
              <article className="kpi-card"><span>Avg Latency</span><strong>{system.metrics.average_response_ms} ms</strong></article>
              <article className="kpi-card"><span>Server Error Rate</span><strong>{system.metrics.error_rate_percent}%</strong></article>
              <article className="kpi-card"><span>Uptime</span><strong>{Math.floor(system.metrics.uptime_seconds / 60)}m {system.metrics.uptime_seconds % 60}s</strong></article>
            </div>
            <div className="two-col-grid">
              <article className="panel">
                <h3>API Traffic (Last 24h)</h3>
                <BarChart data={system.metrics.traffic_buckets.map((b) => ({ label: b.label, value: b.requests }))} />
              </article>
              <article className="panel">
                <h3>Service Health</h3>
                <div className="list-stack">
                  <div className="list-row"><strong>Database</strong><span className={`badge ${system.database_status === 'connected' ? 'badge-ok' : 'badge-err'}`}>{system.database_status}</span></div>
                  <div className="list-row"><strong>AI Provider</strong><span className={`badge ${system.ai_configured ? 'badge-ok' : 'badge-warn'}`}>{system.ai_provider}</span></div>
                  <div className="list-row"><strong>Storage Adapter</strong><span className="badge badge-ok">{system.storage_provider}</span></div>
                  <div className="list-row"><strong>Reminder Scheduler</strong><span className={`badge ${system.scheduler_status.running ? 'badge-ok' : 'badge-warn'}`}>{system.scheduler_status.running ? `running (${system.scheduler_status.backend})` : 'stopped'}</span></div>
                  <div className="list-row"><strong>Web Push (VAPID)</strong><span className={`badge ${system.notifications.web_push.configured ? 'badge-ok' : 'badge-warn'}`}>{system.notifications.web_push.status}</span></div>
                  <div className="list-row"><strong>Caregiver SMS (Twilio)</strong><span className={`badge ${system.notifications.caregiver_sms.configured ? 'badge-ok' : 'badge-warn'}`}>{system.notifications.caregiver_sms.status}</span></div>
                </div>
              </article>
            </div>
          </>
        )}
        <article className="panel">
          <h3>Recent Audit Logs</h3>
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Time</th><th>Action</th><th>Entity</th><th>Actor</th><th>Details</th></tr></thead>
              <tbody>
                {auditLogs.map((log) => (
                  <tr key={log.id}>
                    <td>{new Date(log.created_at).toLocaleString()}</td>
                    <td><strong>{log.action}</strong></td>
                    <td>{log.entity_type} {log.entity_id ? `#${log.entity_id}` : ''}</td>
                    <td>{log.actor_id ? `User #${log.actor_id}` : 'System'}</td>
                    <td>{log.details || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </article>
      </section>
    )
  }

  return (
    <section className="page-container">
      <div className="page-header">
        <div>
          <p className="eyebrow">ADMINISTRATION · LIVE DATABASE METRICS</p>
          <h1>Platform Overview</h1>
          <p className="muted-text">Aggregated operational analytics only — no patient medical text is exposed here.</p>
        </div>
        <button className="btn btn-outline btn-sm" onClick={loadAll}>Refresh metrics</button>
      </div>
      {err && <p className="alert alert-error">{err}</p>}
      {analytics && (
        <>
          <div className="kpi-grid">
            <article className="kpi-card"><span>Total Patients</span><strong>{analytics.patients}</strong></article>
            <article className="kpi-card"><span>Verified Doctors</span><strong>{analytics.doctors}</strong></article>
            <article className="kpi-card"><span>Pending Approvals</span><strong>{analytics.pending_approvals}</strong></article>
            <article className="kpi-card"><span>Medical Records</span><strong>{analytics.documents}</strong></article>
            <article className="kpi-card"><span>Documents Processed</span><strong>{analytics.documents_processed}</strong></article>
            <article className="kpi-card"><span>Translations</span><strong>{analytics.translations}</strong></article>
            <article className="kpi-card"><span>Appointments</span><strong>{analytics.appointments_total}</strong></article>
            <article className="kpi-card"><span>AI Requests</span><strong>{analytics.ai_requests_total}</strong></article>
          </div>
          <div className="two-col-grid">
            <article className="panel">
              <h3>Registrations Over Time</h3>
              <BarChart data={analytics.registrations_by_date.map((r) => ({ label: r.date.slice(5), value: r.count }))} />
            </article>
            <article className="panel">
              <h3>Language Distribution</h3>
              <DonutChart
                centerLabel="users"
                data={Object.entries(analytics.language_distribution).map(([label, value]) => ({ label, value }))}
              />
            </article>
            <article className="panel">
              <h3>Appointments by Status</h3>
              <BarChart data={Object.entries(analytics.appointments_by_status).map(([label, value]) => ({ label, value }))} />
            </article>
            <article className="panel">
              <h3>Medication Adherence Logs</h3>
              <DonutChart
                centerLabel="doses"
                data={Object.entries(analytics.adherence_summary).map(([label, value]) => ({
                  label,
                  value,
                  color: label === 'taken' ? '#0F766E' : label === 'skipped' ? '#D97706' : '#DC2626',
                }))}
              />
            </article>
          </div>
        </>
      )}
    </section>
  )
}
