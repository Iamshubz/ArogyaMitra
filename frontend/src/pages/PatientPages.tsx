import { FormEvent, useEffect, useState } from 'react'
import { SUPPORTED_LANGUAGES, speechCodeFor, type UiLang } from '../i18n'
import {
  type AdherenceStats,
  type AppointmentItem,
  type AuthUser,
  type ConversationMessage,
  type ConversationSummary,
  type DoctorCard,
  type AvailabilitySlot,
  type FacilityItem,
  type HealthContent,
  type MedicalDocument,
  type MedicalHistoryItem,
  type PersonalEmergencyContact,
  type Reminder,
  type SupportedLanguage,
  type TimelineEvent,
  addBookmark,
  addMedicalHistory,
  addPersonalContact,
  analyzeMedicalImage,
  bookAppointment,
  chatWithPatient,
  createReminder,
  deleteConversation,
  deleteMedicalDocument,
  deleteMedicalHistory,
  deletePersonalContact,
  deleteReminder,
  downloadMedicalDocument,
  extractMedicalEntities,
  getAdherenceStats,
  getConversation,
  getPatientTimeline,
  getSymptomGuidance,
  listAppointments,
  listBookmarks,
  listConversations,
  listDoctorSlots,
  listEmergencyContacts,
  listHealthContent,
  listMedicalDocuments,
  listMedicalHistory,
  listPersonalContacts,
  listReminders,
  listVerifiedDoctors,
  processMedicalDocument,
  removeBookmark,
  reviewMedicalDocument,
  searchFacilities,
  simplifyMedicalText,
  transitionAppointment,
  translateMedicalText,
  updateReminderStatus,
  uploadMedicalDocument,
} from '../services/api'

function speakText(text: string, langCode: string, rate = 1) {
  if (!text.trim() || !window.speechSynthesis) return false
  window.speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(text)
  u.lang = speechCodeFor(langCode)
  u.rate = rate
  window.speechSynthesis.speak(u)
  return true
}

export function PatientDashboardView({
  user,
  uiLang,
  onNavigate,
}: {
  user: AuthUser
  uiLang: UiLang
  onNavigate: (page: string) => void
}) {
  const [reminders, setReminders] = useState<Reminder[]>([])
  const [appointments, setAppointments] = useState<AppointmentItem[]>([])
  const [docs, setDocs] = useState<MedicalDocument[]>([])
  const [articles, setArticles] = useState<HealthContent[]>([])

  useEffect(() => {
    Promise.all([
      listReminders(false).catch(() => []),
      listAppointments().catch(() => []),
      listMedicalDocuments().catch(() => []),
      listHealthContent({ language_code: uiLang, is_symptom_guide: false }).catch(() => []),
    ]).then(([r, a, d, c]) => {
      setReminders(r)
      setAppointments(a)
      setDocs(d)
      setArticles(c)
    })
  }, [uiLang])

  const upcomingAppt = appointments.find((a) => a.status === 'confirmed' || a.status === 'pending')

  return (
    <section className="page-container">
      <div className="hero-banner">
        <div>
          <p className="eyebrow">PATIENT WORKSPACE · {user.preferred_language.name.toUpperCase()}</p>
          <h1>Namaste, {user.full_name.split(' ')[0]}</h1>
          <p className="muted-text">Understand prescriptions, track medicines, book verified doctors, and get clear health information in your language.</p>
          <div className="row-actions" style={{ marginTop: 14 }}>
            <button className="btn btn-primary" onClick={() => onNavigate('records')}>Upload Document</button>
            <button className="btn btn-outline" onClick={() => onNavigate('assistant')}>Ask AI Assistant</button>
            <button className="btn btn-emergency-outline" onClick={() => onNavigate('emergency')}>Emergency 112</button>
          </div>
        </div>
      </div>

      <div className="kpi-grid">
        <article className="kpi-card clickable" onClick={() => onNavigate('reminders')}><span>Today&apos;s Reminders</span><strong>{reminders.length}</strong></article>
        <article className="kpi-card clickable" onClick={() => onNavigate('appointments')}><span>Upcoming Visit</span><strong>{upcomingAppt ? upcomingAppt.appointment_date : 'None'}</strong></article>
        <article className="kpi-card clickable" onClick={() => onNavigate('records')}><span>Medical Records</span><strong>{docs.length}</strong></article>
        <article className="kpi-card clickable" onClick={() => onNavigate('education')}><span>Health Guides</span><strong>{articles.length}</strong></article>
      </div>

      <div className="quick-grid">
        {[
          ['records', 'Upload & Review Record'],
          ['translate', 'Translate & Simplify'],
          ['voice', 'Voice Assistant'],
          ['symptoms', 'Symptom Guide'],
          ['appointments', 'Book Doctor'],
          ['facilities', 'Find Clinics & Labs'],
          ['education', 'Health Education'],
          ['emergency', 'Emergency Contacts'],
        ].map(([key, label]) => (
          <button className="quick-tile" key={key} onClick={() => onNavigate(key)}>
            <span>{label}</span>
          </button>
        ))}
      </div>

      <div className="two-col-grid">
        <article className="panel">
          <div className="panel-head"><h3>Today&apos;s Medicines</h3><button className="link-btn" onClick={() => onNavigate('reminders')}>View all →</button></div>
          <div className="list-stack">
            {reminders.slice(0, 4).map((rem) => (
              <div className="list-row" key={rem.id}>
                <div><strong>{rem.medication_name} · {rem.dosage}</strong><small>{rem.instructions}</small></div>
                <span className="badge badge-ok">{new Date(rem.scheduled_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
              </div>
            ))}
            {reminders.length === 0 && <p className="empty-state">No upcoming reminders scheduled.</p>}
          </div>
        </article>

        <article className="panel">
          <div className="panel-head"><h3>Recent Records</h3><button className="link-btn" onClick={() => onNavigate('records')}>Manage →</button></div>
          <div className="list-stack">
            {docs.slice(0, 4).map((d) => (
              <div className="list-row" key={d.id}>
                <div><strong>{d.title}</strong><small>{d.document_type} · {d.processing_status}</small></div>
                <button className="btn btn-ghost btn-sm" onClick={() => downloadMedicalDocument(d)}>Download</button>
              </div>
            ))}
            {docs.length === 0 && <p className="empty-state">Upload a prescription or lab report to get started.</p>}
          </div>
        </article>
      </div>
    </section>
  )
}

export function MedicalRecordsView({ user }: { user: AuthUser }) {
  const [docs, setDocs] = useState<MedicalDocument[]>([])
  const [history, setHistory] = useState<MedicalHistoryItem[]>([])
  const [timeline, setTimeline] = useState<TimelineEvent[]>([])
  const [selected, setSelected] = useState<MedicalDocument | null>(null)
  const [tab, setTab] = useState<'docs' | 'history' | 'timeline'>('docs')
  const [filterType, setFilterType] = useState('')
  const [search, setSearch] = useState('')
  const [uploadForm, setUploadForm] = useState({ title: '', document_type: 'prescription', target_language: user.preferred_language.code })
  const [file, setFile] = useState<File | null>(null)
  const [histForm, setHistForm] = useState({ category: 'allergy', title: '', details: '', recorded_date: new Date().toISOString().slice(0, 10) })
  const [reviewText, setReviewText] = useState('')
  const [imageAnalysis, setImageAnalysis] = useState('')
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const loadAll = async () => {
    try {
      const [d, h, tl] = await Promise.all([
        listMedicalDocuments({ document_type: filterType || undefined, search: search || undefined }),
        listMedicalHistory(),
        getPatientTimeline(),
      ])
      setDocs(d)
      setHistory(h)
      setTimeline(tl)
    } catch {
      setErr('Unable to load medical records.')
    }
  }

  useEffect(() => { loadAll() }, [filterType])

  const handleUpload = async (e: FormEvent) => {
    e.preventDefault()
    if (!file || !uploadForm.title.trim()) return
    setBusy(true); setMsg(''); setErr('')
    try {
      const created = await uploadMedicalDocument({ ...uploadForm, file })
      setSelected(created)
      setReviewText(created.extracted_text || '')
      setFile(null)
      setUploadForm({ ...uploadForm, title: '' })
      setMsg('Document uploaded and processed. Review extracted details below before saving.')
      await loadAll()
    } catch (error: any) {
      setErr(error.response?.data?.detail || 'Upload failed.')
    } finally { setBusy(false) }
  }

  const handleSaveReview = async (markCompleted: boolean) => {
    if (!selected) return
    try {
      const updated = await reviewMedicalDocument(selected.id, {
        extracted_text: reviewText,
        mark_completed: markCompleted,
      })
      setSelected(updated)
      setMsg(markCompleted ? 'Document verified and marked completed.' : 'Edits saved.')
      await loadAll()
    } catch {
      setErr('Could not save review.')
    }
  }

  const handleCreateReminderFromMed = async (medName: string, dosage: string, instructions: string) => {
    try {
      await createReminder({
        medication_name: medName,
        dosage: dosage || 'Verify dose',
        instructions: instructions || 'Confirmed from uploaded prescription',
        scheduled_at: new Date(Date.now() + 3600000).toISOString(),
      })
      setMsg(`Medication reminder created for ${medName}.`)
    } catch {
      setErr('Could not create reminder.')
    }
  }

  const handleVision = async () => {
    if (!file) return
    setBusy(true); setErr('')
    try {
      const res = await analyzeMedicalImage(file)
      setImageAnalysis(res.answer)
    } catch (error: any) {
      setErr(error.response?.data?.detail || 'Image analysis unavailable (check AI provider configuration).')
    } finally { setBusy(false) }
  }

  return (
    <section className="page-container">
      <div className="page-header">
        <div><p className="eyebrow">PRIVATE RECORDS</p><h1>Medical Records &amp; Document Processing</h1></div>
        <div className="tab-row">
          <button className={`tab-btn ${tab === 'docs' ? 'active' : ''}`} onClick={() => setTab('docs')}>Documents</button>
          <button className={`tab-btn ${tab === 'history' ? 'active' : ''}`} onClick={() => setTab('history')}>History &amp; Allergies</button>
          <button className={`tab-btn ${tab === 'timeline' ? 'active' : ''}`} onClick={() => setTab('timeline')}>Timeline</button>
        </div>
      </div>

      {msg && <p className="alert alert-success">{msg}</p>}
      {err && <p className="alert alert-error">{err}</p>}

      {tab === 'docs' && (
        <>
          <div className="two-col-grid">
            <article className="panel">
              <h3>Upload Prescription / Report</h3>
              <form className="stack-form" onSubmit={handleUpload}>
                <input required placeholder="Document title (e.g. Fever Prescription)" value={uploadForm.title} onChange={(e) => setUploadForm({ ...uploadForm, title: e.target.value })} />
                <div className="form-row">
                  <select value={uploadForm.document_type} onChange={(e) => setUploadForm({ ...uploadForm, document_type: e.target.value })}>
                    <option value="prescription">Prescription</option>
                    <option value="medical_report">Medical Report</option>
                    <option value="lab_report">Laboratory Report</option>
                    <option value="discharge_summary">Discharge Summary</option>
                  </select>
                  <select value={uploadForm.target_language} onChange={(e) => setUploadForm({ ...uploadForm, target_language: e.target.value })}>
                    {SUPPORTED_LANGUAGES.map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}
                  </select>
                </div>
                <input required type="file" accept=".pdf,.jpg,.jpeg,.png" capture="environment" onChange={(e) => setFile(e.target.files?.[0] || null)} />
                <div className="row-actions">
                  <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? 'Processing...' : 'Upload & Process'}</button>
                  {file && file.type.startsWith('image/') && (
                    <button className="btn btn-outline" type="button" onClick={handleVision} disabled={busy}>Explain Image</button>
                  )}
                </div>
                <small className="muted-text">Files are stored privately and never exposed through public URLs. PDF, JPG, PNG up to 10 MB.</small>
              </form>
              {imageAnalysis && <div className="card-item" style={{ marginTop: 12 }}><strong>Image Explanation</strong><p>{imageAnalysis}</p></div>}
            </article>

            <article className="panel">
              <h3>Your Stored Documents ({docs.length})</h3>
              <div className="inline-form">
                <input placeholder="Search title..." value={search} onChange={(e) => setSearch(e.target.value)} />
                <select value={filterType} onChange={(e) => setFilterType(e.target.value)}>
                  <option value="">All types</option>
                  <option value="prescription">Prescriptions</option>
                  <option value="medical_report">Medical Reports</option>
                  <option value="lab_report">Lab Reports</option>
                  <option value="discharge_summary">Discharge Summaries</option>
                </select>
                <button className="btn btn-outline btn-sm" onClick={loadAll}>Go</button>
              </div>
              <div className="list-stack">
                {docs.map((d) => (
                  <div className={`list-row ${selected?.id === d.id ? 'selected-row' : ''}`} key={d.id}>
                    <div>
                      <strong>{d.title}</strong>
                      <small>{d.document_type} · {Math.ceil(d.file_size / 1024)} KB · <span className={`badge badge-${d.processing_status === 'completed' ? 'ok' : d.processing_status === 'failed' ? 'err' : 'warn'}`}>{d.processing_status}</span></small>
                    </div>
                    <div className="row-actions">
                      <button className="btn btn-outline btn-sm" onClick={() => { setSelected(d); setReviewText(d.extracted_text || '') }}>Review</button>
                      <button className="btn btn-ghost btn-sm" onClick={() => downloadMedicalDocument(d)}>Download</button>
                      <button className="btn btn-ghost btn-sm" onClick={async () => { if (!window.confirm('Delete this document?')) return; await deleteMedicalDocument(d.id); if (selected?.id === d.id) setSelected(null); await loadAll() }}>Delete</button>
                    </div>
                  </div>
                ))}
                {docs.length === 0 && <p className="empty-state">No medical documents uploaded yet.</p>}
              </div>
            </article>
          </div>

          {selected && (
            <article className="panel">
              <div className="panel-head">
                <div>
                  <h3>Review Extracted Information — {selected.title}</h3>
                  <small className="muted-text">Always compare extracted text against your original file. Do not assume missing dosages.</small>
                </div>
                <button className="btn btn-outline btn-sm" onClick={async () => { const u = await processMedicalDocument(selected.id, user.preferred_language.code); setSelected(u); setReviewText(u.extracted_text || '') }}>Retry Processing</button>
              </div>
              <div className="two-col-grid">
                <div>
                  <label>Extracted / Verified Text
                    <textarea rows={6} value={reviewText} onChange={(e) => setReviewText(e.target.value)} placeholder="No embedded text detected. Enter details manually from your document." />
                  </label>
                  <div className="row-actions" style={{ marginTop: 8 }}>
                    <button className="btn btn-outline btn-sm" onClick={() => handleSaveReview(false)}>Save Draft</button>
                    <button className="btn btn-primary btn-sm" onClick={() => handleSaveReview(true)}>Verify &amp; Mark Completed</button>
                  </div>
                </div>
                <div>
                  {selected.translated_explanation && (
                    <div className="card-item">
                      <strong>Simplified / Translated Explanation ({selected.target_language || 'en'})</strong>
                      <p>{selected.translated_explanation}</p>
                      <button className="btn btn-ghost btn-sm" onClick={() => speakText(selected.translated_explanation || '', selected.target_language || 'en')}>Listen</button>
                    </div>
                  )}
                  {selected.structured_data && selected.structured_data.medications.length > 0 && (
                    <div className="list-stack" style={{ marginTop: 10 }}>
                      <strong>Detected Medications (Confirm before scheduling)</strong>
                      {selected.structured_data.medications.map((m, idx) => (
                        <div className="list-row" key={idx}>
                          <div>
                            <strong>{m.medicine_name || 'Unknown'} {m.strength || ''}</strong>
                            <small>{m.frequency || 'Frequency unclear'} · {m.timing || 'Timing unclear'}</small>
                          </div>
                          {m.medicine_name && (
                            <button className="btn btn-primary btn-sm" onClick={() => handleCreateReminderFromMed(m.medicine_name!, m.dosage || '', m.instructions || '')}>Add Reminder</button>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </article>
          )}
        </>
      )}

      {tab === 'history' && (
        <div className="two-col-grid">
          <article className="panel">
            <h3>Add Allergy, Condition or Note</h3>
            <form className="stack-form" onSubmit={async (e) => { e.preventDefault(); await addMedicalHistory(histForm); setHistForm({ ...histForm, title: '', details: '' }); await loadAll() }}>
              <select value={histForm.category} onChange={(e) => setHistForm({ ...histForm, category: e.target.value })}>
                <option value="allergy">Allergy</option>
                <option value="condition">Chronic Condition</option>
                <option value="surgery">Surgery / Procedure</option>
                <option value="immunization">Immunization</option>
                <option value="consultation">Consultation Note</option>
              </select>
              <input required placeholder="Title (e.g. Penicillin allergy)" value={histForm.title} onChange={(e) => setHistForm({ ...histForm, title: e.target.value })} />
              <input required type="date" value={histForm.recorded_date} onChange={(e) => setHistForm({ ...histForm, recorded_date: e.target.value })} />
              <textarea placeholder="Additional details" value={histForm.details} onChange={(e) => setHistForm({ ...histForm, details: e.target.value })} />
              <button className="btn btn-primary" type="submit">Save Entry</button>
            </form>
          </article>
          <article className="panel">
            <h3>Medical History ({history.length})</h3>
            <div className="list-stack">
              {history.map((h) => (
                <div className="list-row" key={h.id}>
                  <div><strong>{h.title}</strong><small>{h.category} · {h.recorded_date} {h.details ? `· ${h.details}` : ''}</small></div>
                  <button className="btn btn-ghost btn-sm" onClick={async () => { await deleteMedicalHistory(h.id); await loadAll() }}>Remove</button>
                </div>
              ))}
              {history.length === 0 && <p className="empty-state">No medical history entries recorded yet.</p>}
            </div>
          </article>
        </div>
      )}

      {tab === 'timeline' && (
        <article className="panel">
          <h3>Unified Medical Timeline</h3>
          <div className="list-stack">
            {timeline.map((ev, i) => (
              <div className="list-row" key={`${ev.kind}-${ev.id}-${i}`}>
                <div><strong>{ev.title}</strong><small>{ev.subtitle}</small></div>
                <span className="badge badge-ok">{ev.date}</span>
              </div>
            ))}
            {timeline.length === 0 && <p className="empty-state">Your timeline will populate as you add records, prescriptions, and history.</p>}
          </div>
        </article>
      )}
    </section>
  )
}

export function TranslationView({ user }: { user: AuthUser }) {
  const [text, setText] = useState('')
  const [target, setTarget] = useState<SupportedLanguage>(user.preferred_language.code as SupportedLanguage)
  const [output, setOutput] = useState('')
  const [provider, setProvider] = useState('')
  const [warnings, setWarnings] = useState<string[]>([])
  const [entities, setEntities] = useState<Array<{ entity_type: string; value: string; confidence: string }>>([])
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')

  const run = async (mode: 'translate' | 'simplify' | 'extract') => {
    if (!text.trim()) return
    setBusy(true); setMsg('')
    try {
      if (mode === 'translate') {
        const res = await translateMedicalText(text, target)
        setOutput(res.translated_text || '')
        setProvider(res.provider || '')
        setWarnings(res.verification_warnings || [])
      } else if (mode === 'simplify') {
        const res = await simplifyMedicalText(text, target)
        setOutput(res.simplified_text || '')
        setProvider(res.provider || '')
        setWarnings([])
      } else {
        const res = await extractMedicalEntities(text, target)
        setEntities(res.entities)
      }
    } finally { setBusy(false) }
  }

  return (
    <section className="page-container">
      <div className="page-header"><div><p className="eyebrow">MULTILINGUAL COMMUNICATION</p><h1>Translate &amp; Simplify Medical Text</h1></div></div>
      {msg && <p className="alert alert-success">{msg}</p>}
      <div className="two-col-grid">
        <article className="panel">
          <h3>Original Medical Text</h3>
          <textarea rows={8} value={text} onChange={(e) => setText(e.target.value)} placeholder="e.g. Take Paracetamol 500 mg twice daily after food for 3 days for fever." />
          <div className="form-row" style={{ marginTop: 10 }}>
            <select value={target} onChange={(e) => setTarget(e.target.value as SupportedLanguage)}>
              {SUPPORTED_LANGUAGES.map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}
            </select>
          </div>
          <div className="row-actions" style={{ marginTop: 10 }}>
            <button className="btn btn-primary" disabled={busy || !text.trim()} onClick={() => run('translate')}>Translate</button>
            <button className="btn btn-outline" disabled={busy || !text.trim()} onClick={() => run('simplify')}>Simplify Terms</button>
            <button className="btn btn-ghost" disabled={busy || !text.trim()} onClick={() => run('extract')}>Extract Entities</button>
          </div>
        </article>
        <article className="panel">
          <div className="panel-head">
            <h3>Output {provider && <span className="badge badge-warn">{provider}</span>}</h3>
            {output && (
              <div className="row-actions">
                <button className="btn btn-ghost btn-sm" onClick={() => { navigator.clipboard?.writeText(output); setMsg('Copied to clipboard.') }}>Copy</button>
                <button className="btn btn-outline btn-sm" onClick={() => speakText(output, target)}>Listen</button>
              </div>
            )}
          </div>
          {output ? <div className="result-box">{output}</div> : <p className="empty-state">Translated or simplified text will appear here side by side.</p>}
          {warnings.map((w, i) => <p className="alert alert-warn" key={i} style={{ marginTop: 8 }}>{w}</p>)}
          <small className="muted-text block" style={{ marginTop: 10 }}>Machine-generated output — always verify medicine names, doses, numbers, and warnings against the original prescription.</small>
        </article>
      </div>
      {entities.length > 0 && (
        <article className="panel">
          <h3>Extracted Entities (Review Required)</h3>
          <div className="chip-row">
            {entities.map((e, idx) => <span className="chip" key={idx}><strong>{e.entity_type}:</strong> {e.value} ({e.confidence})</span>)}
          </div>
        </article>
      )}
    </section>
  )
}

export function AIAssistantView({ user }: { user: AuthUser }) {
  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [activeId, setActiveId] = useState<number | undefined>(undefined)
  const [messages, setMessages] = useState<ConversationMessage[]>([])
  const [input, setInput] = useState('')
  const [lang, setLang] = useState<SupportedLanguage>(user.preferred_language.code as SupportedLanguage)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')

  const loadConvs = () => listConversations().then(setConversations).catch(() => undefined)
  useEffect(() => { loadConvs() }, [])

  const openConv = async (id: number) => {
    setActiveId(id)
    const detail = await getConversation(id)
    setMessages(detail.messages)
  }

  const send = async (textToSend?: string) => {
    const q = (textToSend ?? input).trim()
    if (!q) return
    setBusy(true); setErr('')
    try {
      const res = await chatWithPatient(q, lang, activeId)
      const nextId = res.conversation_id || activeId
      setActiveId(nextId)
      setInput('')
      if (nextId) {
        await openConv(nextId)
      } else {
        setMessages((prev) => [
          ...prev,
          { id: Date.now(), role: 'user', content: q, urgent_flag: false, provider: null, sources: [], created_at: new Date().toISOString() },
          { id: Date.now() + 1, role: 'assistant', content: res.answer, urgent_flag: res.urgent_flag, provider: res.provider, sources: res.sources, created_at: new Date().toISOString() },
        ])
      }
      await loadConvs()
    } catch (error: any) {
      setErr(error.response?.data?.detail || 'AI assistant is temporarily unavailable.')
    } finally { setBusy(false) }
  }

  return (
    <section className="page-container">
      <div className="page-header">
        <div><p className="eyebrow">AROGYAMITRA AI ASSISTANT</p><h1>Conversational Healthcare Guidance</h1></div>
        <select value={lang} onChange={(e) => setLang(e.target.value as SupportedLanguage)}>
          {SUPPORTED_LANGUAGES.map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}
        </select>
      </div>
      <p className="alert alert-info">Information support only — ArogyaMitra does not diagnose diseases, prescribe medicines, or replace emergency care (call <strong>112</strong> for urgent symptoms).</p>
      {err && <p className="alert alert-error">{err}</p>}
      <div className="chat-layout">
        <aside className="panel chat-sidebar">
          <button className="btn btn-primary btn-sm full-width" onClick={() => { setActiveId(undefined); setMessages([]) }}>+ New Conversation</button>
          <div className="list-stack" style={{ marginTop: 10 }}>
            {conversations.map((c) => (
              <div className={`list-row ${activeId === c.id ? 'selected-row' : ''}`} key={c.id}>
                <button className="link-btn text-left" onClick={() => openConv(c.id)}>{c.title}</button>
                <button className="btn btn-ghost btn-sm" aria-label="Delete conversation" onClick={async () => { await deleteConversation(c.id); if (activeId === c.id) { setActiveId(undefined); setMessages([]) }; await loadConvs() }}>×</button>
              </div>
            ))}
          </div>
        </aside>
        <div className="panel chat-main">
          <div className="chat-messages">
            {messages.length === 0 && (
              <div className="chat-empty">
                <p><strong>Ask a health question in your language</strong></p>
                <div className="chip-row">
                  {['What should I know about fever care?', 'Explain what high blood pressure means', 'How to use ORS safely for diarrhea?', 'I have severe chest pain'].map((q) => (
                    <button className="chip-btn" key={q} onClick={() => send(q)}>{q}</button>
                  ))}
                </div>
              </div>
            )}
            {messages.map((m) => (
              <div className={`bubble bubble-${m.role} ${m.urgent_flag ? 'bubble-urgent' : ''}`} key={m.id}>
                <p>{m.content}</p>
                {m.role === 'assistant' && (
                  <div className="bubble-meta">
                    {m.provider && <span>{m.provider}</span>}
                    <button className="link-btn" onClick={() => speakText(m.content, lang)}>Listen</button>
                  </div>
                )}
              </div>
            ))}
          </div>
          <form className="inline-form" onSubmit={(e) => { e.preventDefault(); send() }}>
            <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Type your health question..." />
            <button className="btn btn-primary" disabled={busy || !input.trim()}>{busy ? 'Sending...' : 'Send'}</button>
          </form>
        </div>
      </div>
    </section>
  )
}

export function VoiceAssistantView({ user }: { user: AuthUser }) {
  const [lang, setLang] = useState<SupportedLanguage>(user.preferred_language.code as SupportedLanguage)
  const [state, setState] = useState<'ready' | 'listening' | 'processing' | 'speaking' | 'unavailable' | 'unsupported'>('ready')
  const [transcript, setTranscript] = useState('')
  const [reply, setReply] = useState('')
  const [rate, setRate] = useState(1)
  const [note, setNote] = useState('')

  const listen = () => {
    setNote('')
    const win = window as Window & { SpeechRecognition?: any; webkitSpeechRecognition?: any }
    const Rec = win.SpeechRecognition || win.webkitSpeechRecognition
    if (!Rec) {
      setState('unsupported')
      setNote('Speech recognition is not supported in this browser. Type your question below instead.')
      return
    }
    try {
      const rec = new Rec()
      rec.lang = speechCodeFor(lang)
      setState('listening')
      rec.onresult = (event: any) => {
        setTranscript(event.results[0][0].transcript)
        setState('ready')
      }
      rec.onerror = () => {
        setState('unavailable')
        setNote('Microphone access denied or unavailable. Please type your question.')
      }
      rec.onend = () => setState((s) => (s === 'listening' ? 'ready' : s))
      rec.start()
    } catch {
      setState('unavailable')
    }
  }

  const ask = async () => {
    if (!transcript.trim()) return
    setState('processing'); setNote('')
    try {
      const res = await chatWithPatient(transcript, lang)
      setReply(res.answer)
      if (speakText(res.answer, lang, rate)) {
        setState('speaking')
      } else {
        setState('ready')
      }
    } catch (error: any) {
      setNote(error.response?.data?.detail || 'Assistant unavailable.')
      setState('ready')
    }
  }

  return (
    <section className="page-container">
      <div className="page-header"><div><p className="eyebrow">VOICE ASSISTANCE</p><h1>Speak &amp; Listen in Your Language</h1></div></div>
      <article className="panel voice-panel">
        <div className="form-row">
          <label>Language
            <select value={lang} onChange={(e) => setLang(e.target.value as SupportedLanguage)}>
              {SUPPORTED_LANGUAGES.map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}
            </select>
          </label>
          <label>Speech Speed ({rate.toFixed(1)}x)
            <input type="range" min="0.7" max="1.4" step="0.1" value={rate} onChange={(e) => setRate(Number(e.target.value))} />
          </label>
        </div>
        <p className="voice-state">Status: <strong>{state.toUpperCase()}</strong></p>
        <div className="row-actions">
          <button className="btn btn-primary" onClick={listen}>Start Listening</button>
          <button className="btn btn-outline" onClick={() => { window.speechSynthesis?.pause() }}>Pause Audio</button>
          <button className="btn btn-ghost" onClick={() => { window.speechSynthesis?.cancel(); setState('ready') }}>Stop Audio</button>
        </div>
        <label style={{ marginTop: 12 }}>Recognized / Editable Text
          <textarea rows={4} value={transcript} onChange={(e) => setTranscript(e.target.value)} placeholder="Your spoken words appear here, or type directly..." />
        </label>
        <button className="btn btn-primary" disabled={!transcript.trim()} onClick={ask}>Submit to AI Assistant</button>
        {note && <p className="alert alert-warn" style={{ marginTop: 10 }}>{note}</p>}
        {reply && (
          <div className="card-item" style={{ marginTop: 12 }}>
            <strong>Response</strong>
            <p>{reply}</p>
            <button className="btn btn-outline btn-sm" onClick={() => speakText(reply, lang, rate)}>Play Again</button>
          </div>
        )}
        <small className="muted-text block" style={{ marginTop: 10 }}>Note: Web Speech API support varies by browser, device, and regional language pack.</small>
      </article>
    </section>
  )
}

export function RemindersView() {
  const [reminders, setReminders] = useState<Reminder[]>([])
  const [stats, setStats] = useState<AdherenceStats | null>(null)
  const [form, setForm] = useState({
    medication_name: '', dosage: '', instructions: '',
    scheduled_at: new Date(Date.now() + 3600000).toISOString().slice(0, 16),
    repeat_days: 'daily', caregiver_consent: false, caregiver_phone: '',
  })
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  const reload = async () => {
    const [r, s] = await Promise.all([listReminders(true), getAdherenceStats()])
    setReminders(r)
    setStats(s)
  }

  useEffect(() => { reload().catch(() => setErr('Unable to load reminders.')) }, [])

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault()
    setMsg(''); setErr('')
    try {
      await createReminder({ ...form, scheduled_at: new Date(form.scheduled_at).toISOString() })
      setForm({ ...form, medication_name: '', dosage: '', instructions: '', caregiver_phone: '', caregiver_consent: false })
      setMsg('Medication reminder saved.')
      await reload()
    } catch (error: any) {
      setErr(error.response?.data?.detail || 'Could not save reminder.')
    }
  }

  const requestNotifPerm = async () => {
    if (!('Notification' in window)) { setMsg('Browser notifications are not supported on this device.'); return }
    const res = await Notification.requestPermission()
    setMsg(`Browser notification permission: ${res}.`)
  }

  return (
    <section className="page-container">
      <div className="page-header">
        <div><p className="eyebrow">MEDICATION ADHERENCE</p><h1>Medication Reminders &amp; Dose Tracking</h1></div>
        <button className="btn btn-outline btn-sm" onClick={requestNotifPerm}>Enable Browser Alerts</button>
      </div>
      {msg && <p className="alert alert-success">{msg}</p>}
      {err && <p className="alert alert-error">{err}</p>}
      {stats && (
        <div className="kpi-grid">
          <article className="kpi-card"><span>Adherence</span><strong>{stats.adherence_percent}%</strong></article>
          <article className="kpi-card"><span>Taken</span><strong>{stats.taken}</strong></article>
          <article className="kpi-card"><span>Skipped</span><strong>{stats.skipped}</strong></article>
          <article className="kpi-card"><span>Missed</span><strong>{stats.missed}</strong></article>
        </div>
      )}
      <div className="two-col-grid">
        <article className="panel">
          <h3>Create Reminder</h3>
          <form className="stack-form" onSubmit={handleCreate}>
            <input required placeholder="Medicine name" value={form.medication_name} onChange={(e) => setForm({ ...form, medication_name: e.target.value })} />
            <div className="form-row">
              <input required placeholder="Dosage (e.g. 500 mg)" value={form.dosage} onChange={(e) => setForm({ ...form, dosage: e.target.value })} />
              <select value={form.repeat_days} onChange={(e) => setForm({ ...form, repeat_days: e.target.value })}>
                <option value="daily">Every day</option>
                <option value="weekdays">Weekdays</option>
                <option value="once">One time</option>
              </select>
            </div>
            <input required type="datetime-local" value={form.scheduled_at} onChange={(e) => setForm({ ...form, scheduled_at: e.target.value })} />
            <textarea required placeholder="Instructions (e.g. After breakfast with water)" value={form.instructions} onChange={(e) => setForm({ ...form, instructions: e.target.value })} />
            <label className="checkbox-label">
              <input type="checkbox" checked={form.caregiver_consent} onChange={(e) => setForm({ ...form, caregiver_consent: e.target.checked })} />
              I consent to send caregiver SMS reminder if Twilio is configured
            </label>
            {form.caregiver_consent && (
              <input placeholder="Caregiver phone (+91...)" value={form.caregiver_phone} onChange={(e) => setForm({ ...form, caregiver_phone: e.target.value })} />
            )}
            <button className="btn btn-primary" type="submit">Save Reminder</button>
          </form>
          {stats && (
            <small className="muted-text block" style={{ marginTop: 10 }}>
              Web Push: <strong>{stats.notification_services.web_push.status}</strong> · Caregiver SMS: <strong>{stats.notification_services.caregiver_sms.status}</strong>
            </small>
          )}
        </article>
        <article className="panel">
          <h3>Your Schedule ({reminders.length})</h3>
          <div className="list-stack">
            {reminders.map((r) => (
              <div className="card-item" key={r.id}>
                <div className="list-row">
                  <div>
                    <strong>{r.medication_name} · {r.dosage}</strong>
                    <small>{new Date(r.scheduled_at).toLocaleString()} · {r.repeat_days} · Delivery: {r.delivery_status}</small>
                    <small className="block">{r.instructions}</small>
                  </div>
                  <span className={`badge badge-${r.status === 'taken' ? 'ok' : r.status === 'missed' ? 'err' : 'warn'}`}>{r.status}</span>
                </div>
                <div className="row-actions">
                  <button className="btn btn-primary btn-sm" onClick={async () => { await updateReminderStatus(r.id, 'taken'); await reload() }}>Taken</button>
                  <button className="btn btn-outline btn-sm" onClick={async () => { await updateReminderStatus(r.id, 'skipped'); await reload() }}>Skipped</button>
                  <button className="btn btn-ghost btn-sm" onClick={async () => { await updateReminderStatus(r.id, 'missed'); await reload() }}>Missed</button>
                  <button className="btn btn-ghost btn-sm" onClick={async () => { if (!window.confirm('Delete reminder?')) return; await deleteReminder(r.id); await reload() }}>Delete</button>
                </div>
              </div>
            ))}
            {reminders.length === 0 && <p className="empty-state">No reminders yet.</p>}
          </div>
        </article>
      </div>
    </section>
  )
}

export function AppointmentsView() {
  const [doctors, setDoctors] = useState<DoctorCard[]>([])
  const [selectedDoctor, setSelectedDoctor] = useState<DoctorCard | null>(null)
  const [slots, setSlots] = useState<AvailabilitySlot[]>([])
  const [appointments, setAppointments] = useState<AppointmentItem[]>([])
  const [spec, setSpec] = useState('')
  const [reason, setReason] = useState('')
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  const reload = async () => {
    const [d, a] = await Promise.all([listVerifiedDoctors({ specialization: spec || undefined }), listAppointments()])
    setDoctors(d)
    setAppointments(a)
  }

  useEffect(() => { reload().catch(() => setErr('Unable to load doctors.')) }, [])

  const pickDoctor = async (doc: DoctorCard) => {
    setSelectedDoctor(doc)
    setSlots(await listDoctorSlots(doc.id, false))
  }

  const handleBook = async (slotId: number) => {
    setMsg(''); setErr('')
    try {
      await bookAppointment(slotId, reason)
      setReason('')
      setMsg('Appointment request submitted! Awaiting doctor confirmation.')
      if (selectedDoctor) setSlots(await listDoctorSlots(selectedDoctor.id, false))
      await reload()
    } catch (error: any) {
      setErr(error.response?.data?.detail || 'Slot could not be booked.')
    }
  }

  return (
    <section className="page-container">
      <div className="page-header"><div><p className="eyebrow">CONSULTATIONS</p><h1>Book a Verified Doctor</h1></div></div>
      {msg && <p className="alert alert-success">{msg}</p>}
      {err && <p className="alert alert-error">{err}</p>}
      <div className="two-col-grid">
        <article className="panel">
          <h3>Verified Doctors</h3>
          <div className="inline-form">
            <input placeholder="Filter by specialization..." value={spec} onChange={(e) => setSpec(e.target.value)} />
            <button className="btn btn-outline btn-sm" onClick={reload}>Filter</button>
          </div>
          <div className="list-stack">
            {doctors.map((d) => (
              <div className={`list-row ${selectedDoctor?.id === d.id ? 'selected-row' : ''}`} key={d.id}>
                <div>
                  <strong>{d.full_name}</strong>
                  <small>{d.specialization || 'General'} · {d.facility_name || 'Clinic'} · {d.open_slots} open slots</small>
                </div>
                <button className="btn btn-primary btn-sm" onClick={() => pickDoctor(d)}>View Slots</button>
              </div>
            ))}
            {doctors.length === 0 && <p className="empty-state">No verified doctors found.</p>}
          </div>
        </article>
        <article className="panel">
          <h3>{selectedDoctor ? `Slots for ${selectedDoctor.full_name}` : 'Select a doctor to view open times'}</h3>
          {selectedDoctor && (
            <>
              <input placeholder="Reason for visit (optional)" value={reason} onChange={(e) => setReason(e.target.value)} style={{ marginBottom: 10, width: '100%' }} />
              <div className="slot-grid">
                {slots.map((s) => (
                  <button className="slot-btn" key={s.id} onClick={() => handleBook(s.id)}>
                    <strong>{s.slot_date}</strong>
                    <span>{s.start_time}–{s.end_time}</span>
                  </button>
                ))}
              </div>
              {slots.length === 0 && <p className="empty-state">No open slots currently published.</p>}
            </>
          )}
        </article>
      </div>
      <article className="panel">
        <h3>My Appointments ({appointments.length})</h3>
        <div className="list-stack">
          {appointments.map((a) => (
            <div className="list-row" key={a.id}>
              <div>
                <strong>{a.doctor_name}</strong>
                <small>{a.appointment_date} · {a.start_time}–{a.end_time} {a.follow_up_instructions ? `· Follow-up: ${a.follow_up_instructions}` : ''}</small>
              </div>
              <div className="row-actions">
                <span className={`badge badge-${a.status}`}>{a.status}</span>
                {(a.status === 'pending' || a.status === 'confirmed') && (
                  <button className="btn btn-ghost btn-sm" onClick={async () => { await transitionAppointment(a.id, 'cancel'); await reload() }}>Cancel</button>
                )}
              </div>
            </div>
          ))}
          {appointments.length === 0 && <p className="empty-state">You have no appointments yet.</p>}
        </div>
      </article>
    </section>
  )
}

export function SymptomGuideView({ uiLang }: { uiLang: UiLang }) {
  const [guides, setGuides] = useState<HealthContent[]>([])
  const [symptom, setSymptom] = useState('')
  const [severity, setSeverity] = useState<'mild' | 'moderate' | 'severe'>('mild')
  const [result, setResult] = useState<{ overview: string; seek_care: string; warning_signs: string[]; emergency: boolean } | null>(null)

  useEffect(() => {
    listHealthContent({ language_code: uiLang, is_symptom_guide: true }).then(setGuides).catch(() => undefined)
  }, [uiLang])

  const check = async (e: FormEvent) => {
    e.preventDefault()
    if (!symptom.trim()) return
    const res = await getSymptomGuidance(symptom, severity, uiLang)
    setResult(res)
  }

  return (
    <section className="page-container">
      <div className="page-header"><div><p className="eyebrow">SYMPTOM AWARENESS</p><h1>Symptom Guide &amp; Safety Check</h1></div></div>
      <article className="panel">
        <h3>Quick Symptom Safety Check</h3>
        <form className="inline-form" onSubmit={check}>
          <input required placeholder="Describe a symptom (e.g. fever, breathing difficulty)" value={symptom} onChange={(e) => setSymptom(e.target.value)} />
          <select value={severity} onChange={(e) => setSeverity(e.target.value as 'mild' | 'moderate' | 'severe')}>
            <option value="mild">Mild</option><option value="moderate">Moderate</option><option value="severe">Severe</option>
          </select>
          <button className="btn btn-primary" type="submit">Get Guidance</button>
        </form>
        {result && (
          <div className={`alert ${result.emergency ? 'alert-error' : 'alert-info'}`} style={{ marginTop: 10 }}>
            <strong>{result.overview}</strong>
            <p>{result.seek_care}</p>
            <small>Warning signs: {result.warning_signs.join(' ')}</small>
          </div>
        )}
      </article>
      <div className="card-grid">
        {guides.map((g) => (
          <article className="panel" key={g.id}>
            <div className="panel-head"><h3>{g.title}</h3><button className="btn btn-ghost btn-sm" onClick={() => speakText(`${g.title}. ${g.body}`, g.language_code)}>Listen</button></div>
            <p className="muted-text">{g.description}</p>
            <p>{g.body}</p>
            <small className="muted-text">Source: {g.source_name || 'WHO / MoHFW'} · Status: {g.reviewed_by || 'Informational'}</small>
          </article>
        ))}
      </div>
    </section>
  )
}

export function EducationView({ uiLang }: { uiLang: UiLang }) {
  const [articles, setArticles] = useState<HealthContent[]>([])
  const [bookmarks, setBookmarks] = useState<Set<number>>(new Set())
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('')
  const [lang, setLang] = useState<string>(uiLang)

  const load = async () => {
    const [a, b] = await Promise.all([
      listHealthContent({ language_code: lang || undefined, category: category || undefined, search: search || undefined, is_symptom_guide: false }),
      listBookmarks().catch(() => []),
    ])
    setArticles(a)
    setBookmarks(new Set(b.map((item) => item.content_id)))
  }

  useEffect(() => { load() }, [lang, category])

  const toggleBookmark = async (id: number) => {
    if (bookmarks.has(id)) {
      await removeBookmark(id)
    } else {
      await addBookmark(id)
    }
    await load()
  }

  return (
    <section className="page-container">
      <div className="page-header"><div><p className="eyebrow">KNOWLEDGE BASE</p><h1>Multilingual Health Education</h1></div></div>
      <div className="panel inline-form">
        <input placeholder="Search topics..." value={search} onChange={(e) => setSearch(e.target.value)} />
        <select value={lang} onChange={(e) => setLang(e.target.value)}>
          <option value="en">English</option><option value="hi">Hindi</option><option value="mr">Marathi</option><option value="">All Languages</option>
        </select>
        <select value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All Categories</option>
          <option value="Preventive Healthcare">Preventive Healthcare</option>
          <option value="Nutrition">Nutrition</option>
          <option value="Diabetes Awareness">Diabetes Awareness</option>
          <option value="Blood Pressure">Blood Pressure</option>
          <option value="Maternal Healthcare">Maternal Healthcare</option>
          <option value="Child Healthcare">Child Healthcare</option>
          <option value="Elderly Care">Elderly Care</option>
          <option value="Vaccination">Vaccination</option>
          <option value="Mental Well-being">Mental Well-being</option>
          <option value="Medication Safety">Medication Safety</option>
        </select>
        <button className="btn btn-primary btn-sm" onClick={load}>Search</button>
      </div>
      <div className="card-grid">
        {articles.map((a) => (
          <article className="panel" key={a.id}>
            <div className="panel-head">
              <span className="badge badge-ok">{a.category}</span>
              <div className="row-actions">
                <button className="btn btn-ghost btn-sm" onClick={() => speakText(`${a.title}. ${a.body}`, a.language_code)}>Listen</button>
                <button className="btn btn-outline btn-sm" onClick={() => toggleBookmark(a.id)}>{bookmarks.has(a.id) ? 'Saved' : 'Save'}</button>
              </div>
            </div>
            <h3 style={{ marginTop: 8 }}>{a.title}</h3>
            <p>{a.body}</p>
            <small className="muted-text">Source: {a.source_name || 'WHO / MoHFW'} · {a.translation_status === 'machine' ? 'Machine-translated (review pending)' : 'Reviewed text'}</small>
          </article>
        ))}
        {articles.length === 0 && <p className="empty-state">No articles match your filter.</p>}
      </div>
    </section>
  )
}

export function FacilitiesView() {
  const [query, setQuery] = useState('')
  const [type, setType] = useState('all')
  const [useOsm, setUseOsm] = useState(false)
  const [items, setItems] = useState<FacilityItem[]>([])
  const [disclaimer, setDisclaimer] = useState('')
  const [osmStatus, setOsmStatus] = useState('')

  const runSearch = async (coords?: { lat: number; lon: number }) => {
    const res = await searchFacilities({
      query: query || undefined,
      facility_type: type,
      use_osm: useOsm,
      lat: coords?.lat,
      lon: coords?.lon,
    })
    setItems(res.items)
    setDisclaimer(res.disclaimer)
    setOsmStatus(res.osm_status)
  }

  useEffect(() => { runSearch() }, [])

  const useLocation = () => {
    if (!navigator.geolocation) return
    navigator.geolocation.getCurrentPosition((pos) => runSearch({ lat: pos.coords.latitude, lon: pos.coords.longitude }))
  }

  return (
    <section className="page-container">
      <div className="page-header"><div><p className="eyebrow">CARE DIRECTORY</p><h1>Nearby Healthcare Facilities</h1></div></div>
      <div className="panel">
        <div className="inline-form">
          <input placeholder="Search city, village, or facility name..." value={query} onChange={(e) => setQuery(e.target.value)} />
          <select value={type} onChange={(e) => setType(e.target.value)}>
            <option value="all">All types</option><option value="hospital">Hospitals</option><option value="phc">PHC / CHC</option><option value="clinic">Clinics</option><option value="lab">Labs</option><option value="pharmacy">Pharmacies</option>
          </select>
          <button className="btn btn-primary btn-sm" onClick={() => runSearch()}>Search</button>
          <button className="btn btn-outline btn-sm" onClick={useLocation}>Use My Location</button>
        </div>
        <label className="checkbox-label" style={{ marginTop: 8 }}>
          <input type="checkbox" checked={useOsm} onChange={(e) => setUseOsm(e.target.checked)} />
          Also query live OpenStreetMap listings (requires internet)
        </label>
        {osmStatus === 'unavailable_fallback_used' && <p className="alert alert-warn" style={{ marginTop: 8 }}>Live OpenStreetMap lookup unavailable — showing curated verified directory only.</p>}
        {disclaimer && <small className="muted-text block" style={{ marginTop: 6 }}>{disclaimer}</small>}
      </div>
      <div className="card-grid">
        {items.map((f) => (
          <article className="panel" key={f.id}>
            <div className="panel-head">
              <h3>{f.name}</h3>
              <span className={`badge ${f.verified ? 'badge-ok' : 'badge-warn'}`}>{f.source}</span>
            </div>
            <p className="muted-text">{f.facility_type.toUpperCase()} · {f.address}</p>
            {f.services && <p><small>{f.services}</small></p>}
            <div className="row-actions" style={{ marginTop: 8 }}>
              {f.phone_number && <a className="btn btn-outline btn-sm" href={`tel:${f.phone_number}`}>Call {f.phone_number}</a>}
              <a className="btn btn-ghost btn-sm" target="_blank" rel="noreferrer" href={`https://www.openstreetmap.org/search?query=${encodeURIComponent(`${f.name} ${f.address}`)}`}>Directions ↗</a>
              {f.distance_km !== null && <span className="muted-text">{f.distance_km} km</span>}
            </div>
          </article>
        ))}
        {items.length === 0 && <p className="empty-state">No facilities found. Try clearing the search filter.</p>}
      </div>
    </section>
  )
}

export function EmergencyView() {
  const [contacts, setContacts] = useState<Array<{ id: number; name: string; phone_number: string; region?: string }>>([])
  const [personal, setPersonal] = useState<PersonalEmergencyContact[]>([])
  const [form, setForm] = useState({ name: '', relationship: '', phone_number: '', is_primary: false })

  const load = async () => {
    const [c, p] = await Promise.all([listEmergencyContacts().catch(() => []), listPersonalContacts().catch(() => [])])
    setContacts(c)
    setPersonal(p)
  }

  useEffect(() => { load() }, [])

  return (
    <section className="page-container">
      <div className="emergency-hero">
        <div>
          <p className="eyebrow" style={{ color: '#FEE2E2' }}>EMERGENCY ASSISTANCE</p>
          <h1>Call 112 for Immediate Emergency Help</h1>
          <p>For chest pain, severe bleeding, trouble breathing, or unconsciousness, call emergency services immediately. This app does not dispatch ambulances automatically.</p>
        </div>
        <a className="btn btn-emergency-lg" href="tel:112">Call 112 Now</a>
      </div>
      <div className="two-col-grid">
        <article className="panel">
          <h3>Verified National &amp; Ambulance Numbers</h3>
          <div className="list-stack">
            {contacts.map((c) => (
              <div className="list-row" key={c.id}>
                <div><strong>{c.name}</strong><small>{c.region || 'India'}</small></div>
                <a className="btn btn-emergency-outline btn-sm" href={`tel:${c.phone_number}`}>Call {c.phone_number}</a>
              </div>
            ))}
          </div>
        </article>
        <article className="panel">
          <h3>My Saved Emergency Contacts</h3>
          <form className="stack-form" onSubmit={async (e) => { e.preventDefault(); await addPersonalContact(form); setForm({ name: '', relationship: '', phone_number: '', is_primary: false }); await load() }}>
            <input required placeholder="Contact name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            <div className="form-row">
              <input placeholder="Relationship" value={form.relationship} onChange={(e) => setForm({ ...form, relationship: e.target.value })} />
              <input required type="tel" placeholder="Phone number" value={form.phone_number} onChange={(e) => setForm({ ...form, phone_number: e.target.value })} />
            </div>
            <button className="btn btn-primary btn-sm" type="submit">Save Contact</button>
          </form>
          <div className="list-stack" style={{ marginTop: 10 }}>
            {personal.map((p) => (
              <div className="list-row" key={p.id}>
                <div><strong>{p.name}</strong><small>{p.relationship || 'Family'} · {p.phone_number}</small></div>
                <div className="row-actions">
                  <a className="btn btn-outline btn-sm" href={`tel:${p.phone_number}`}>Call</a>
                  <button className="btn btn-ghost btn-sm" onClick={async () => { await deletePersonalContact(p.id); await load() }}>Delete</button>
                </div>
              </div>
            ))}
          </div>
        </article>
      </div>
      <article className="panel">
        <h3>Basic First-Aid Guidance (Source: WHO / Red Cross Principles)</h3>
        <ul className="clean-list">
          <li><strong>Heavy bleeding:</strong> Apply firm, steady pressure with a clean cloth and call 112.</li>
          <li><strong>Unconscious person breathing normally:</strong> Place in the recovery position and stay with them until help arrives.</li>
          <li><strong>Burns:</strong> Cool under clean running water for at least 10 minutes. Do not apply ice, toothpaste, or oil.</li>
          <li><strong>Fainting / Dizziness:</strong> Have the person lie down with legs slightly raised and loosen tight clothing.</li>
        </ul>
      </article>
    </section>
  )
}
