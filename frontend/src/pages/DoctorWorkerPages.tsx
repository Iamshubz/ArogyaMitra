import { FormEvent, useEffect, useState } from 'react'
import {
  type AppointmentItem,
  type AvailabilitySlot,
  type AuthUser,
  type FollowUp,
  type PatientSummary,
  type Prescription,
  type MedicalDocument,
  completeFollowUp,
  createFollowUp,
  createPrescription,
  getPatientAdherenceForWorker,
  listAppointments,
  listAssignedPatients,
  listDoctorSlots,
  listMedicalDocuments,
  listPatientPrescriptions,
  listTranslationHistory,
  listWorkerFollowUps,
  publishDoctorSlots,
  removeDoctorSlot,
  transitionAppointment,
  uploadMedicalDocument,
} from '../services/api'

export function DoctorPortalPage({ user }: { user: AuthUser }) {
  const [slots, setSlots] = useState<AvailabilitySlot[]>([])
  const [appointments, setAppointments] = useState<AppointmentItem[]>([])
  const [slotForm, setSlotForm] = useState({
    slot_date: new Date(Date.now() + 86400000).toISOString().slice(0, 10),
    start_time: '09:00',
    end_time: '11:00',
    duration_minutes: 30,
  })
  const [notesDraft, setNotesDraft] = useState<Record<number, { doctor_notes: string; follow_up_date: string; follow_up_instructions: string }>>({})
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  const reload = async () => {
    try {
      const [s, a] = await Promise.all([listDoctorSlots(user.id, true), listAppointments()])
      setSlots(s)
      setAppointments(a)
      setErr('')
    } catch {
      setErr('Unable to load doctor schedule. Ensure your doctor account is approved.')
    }
  }

  useEffect(() => {
    reload()
  }, [user.id])

  if (!user.worker_approved) {
    return (
      <section className="page-container">
        <div className="panel notice-banner">
          <h2>Account Awaiting Administrator Verification</h2>
          <p>
            Your doctor registration ({user.specialization || 'General'}) is currently{' '}
            <strong>{user.approval_status || 'pending'}</strong>. Once an administrator approves your
            profile, you can publish consultation slots and manage patient appointments.
          </p>
        </div>
      </section>
    )
  }

  const handlePublish = async (e: FormEvent) => {
    e.preventDefault()
    setMsg('')
    setErr('')
    try {
      const created = await publishDoctorSlots(slotForm)
      setMsg(`Published ${created.length} consultation slot(s).`)
      await reload()
    } catch (error: any) {
      setErr(error.response?.data?.detail || 'Could not publish consultation slots.')
    }
  }

  const handleRemoveSlot = async (id: number) => {
    try {
      await removeDoctorSlot(id)
      setSlots(slots.filter((s) => s.id !== id))
      setMsg('Consultation slot removed.')
    } catch (error: any) {
      setErr(error.response?.data?.detail || 'Could not remove booked slot.')
    }
  }

  const handleAction = async (id: number, action: 'confirm' | 'decline' | 'cancel' | 'complete') => {
    try {
      const draft = notesDraft[id]
      await transitionAppointment(
        id,
        action,
        action === 'complete'
          ? {
              doctor_notes: draft?.doctor_notes || undefined,
              follow_up_date: draft?.follow_up_date || undefined,
              follow_up_instructions: draft?.follow_up_instructions || undefined,
            }
          : undefined
      )
      setMsg(`Appointment ${action}ed.`)
      await reload()
    } catch (error: any) {
      setErr(error.response?.data?.detail || 'Unable to update appointment.')
    }
  }

  return (
    <section className="page-container">
      <div className="page-header">
        <div>
          <p className="eyebrow">DOCTOR PORTAL</p>
          <h1>Consultation Schedule &amp; Appointments</h1>
          <p className="muted-text">
            {user.full_name} · {user.specialization || 'General Medicine'} · {user.facility_name || 'ArogyaMitra Clinic'}
          </p>
        </div>
      </div>

      {msg && <p className="alert alert-success">{msg}</p>}
      {err && <p className="alert alert-error">{err}</p>}

      <div className="kpi-grid">
        <article className="kpi-card"><span>Open Slots</span><strong>{slots.filter((s) => !s.is_booked).length}</strong></article>
        <article className="kpi-card"><span>Booked Slots</span><strong>{slots.filter((s) => s.is_booked).length}</strong></article>
        <article className="kpi-card"><span>Pending Requests</span><strong>{appointments.filter((a) => a.status === 'pending').length}</strong></article>
        <article className="kpi-card"><span>Confirmed Visits</span><strong>{appointments.filter((a) => a.status === 'confirmed').length}</strong></article>
      </div>

      <div className="two-col-grid">
        <article className="panel">
          <h3>Publish Consultation Slots</h3>
          <form className="stack-form" onSubmit={handlePublish}>
            <label>Date
              <input type="date" required value={slotForm.slot_date} onChange={(e) => setSlotForm({ ...slotForm, slot_date: e.target.value })} />
            </label>
            <div className="form-row">
              <label>Start time
                <input type="time" required value={slotForm.start_time} onChange={(e) => setSlotForm({ ...slotForm, start_time: e.target.value })} />
              </label>
              <label>End time
                <input type="time" required value={slotForm.end_time} onChange={(e) => setSlotForm({ ...slotForm, end_time: e.target.value })} />
              </label>
            </div>
            <label>Slot duration (minutes)
              <select value={slotForm.duration_minutes} onChange={(e) => setSlotForm({ ...slotForm, duration_minutes: Number(e.target.value) })}>
                <option value={15}>15 minutes</option>
                <option value={20}>20 minutes</option>
                <option value={30}>30 minutes</option>
                <option value={45}>45 minutes</option>
              </select>
            </label>
            <button className="btn btn-primary" type="submit">Publish slots</button>
          </form>
        </article>

        <article className="panel">
          <h3>Your Published Slots ({slots.length})</h3>
          <div className="list-stack">
            {slots.slice(0, 14).map((slot) => (
              <div className="list-row" key={slot.id}>
                <div>
                  <strong>{slot.slot_date} · {slot.start_time}–{slot.end_time}</strong>
                  <small>{slot.duration_minutes} min</small>
                </div>
                <div className="row-actions">
                  <span className={`badge ${slot.is_booked ? 'badge-warn' : 'badge-ok'}`}>
                    {slot.is_booked ? 'Booked' : 'Open'}
                  </span>
                  {!slot.is_booked && (
                    <button className="btn btn-ghost btn-sm" onClick={() => handleRemoveSlot(slot.id)}>Remove</button>
                  )}
                </div>
              </div>
            ))}
            {slots.length === 0 && <p className="empty-state">No slots published yet.</p>}
          </div>
        </article>
      </div>

      <article className="panel">
        <h3>Appointment Requests &amp; Consultations</h3>
        <div className="list-stack">
          {appointments.map((appt) => {
            const draft = notesDraft[appt.id] || { doctor_notes: appt.doctor_notes || '', follow_up_date: appt.follow_up_date || '', follow_up_instructions: appt.follow_up_instructions || '' }
            return (
              <div className="card-item" key={appt.id}>
                <div className="list-row">
                  <div>
                    <strong>{appt.patient_name}</strong>
                    <small>{appt.appointment_date} · {appt.start_time}–{appt.end_time} {appt.reason ? `· ${appt.reason}` : ''}</small>
                  </div>
                  <span className={`badge badge-${appt.status}`}>{appt.status}</span>
                </div>
                {appt.status === 'pending' && (
                  <div className="row-actions">
                    <button className="btn btn-primary btn-sm" onClick={() => handleAction(appt.id, 'confirm')}>Confirm</button>
                    <button className="btn btn-outline btn-sm" onClick={() => handleAction(appt.id, 'decline')}>Decline</button>
                  </div>
                )}
                {appt.status === 'confirmed' && (
                  <div className="stack-form compact">
                    <textarea
                      placeholder="Consultation notes"
                      value={draft.doctor_notes}
                      onChange={(e) => setNotesDraft({ ...notesDraft, [appt.id]: { ...draft, doctor_notes: e.target.value } })}
                    />
                    <div className="form-row">
                      <label>Follow-up date
                        <input type="date" value={draft.follow_up_date} onChange={(e) => setNotesDraft({ ...notesDraft, [appt.id]: { ...draft, follow_up_date: e.target.value } })} />
                      </label>
                      <label>Follow-up instructions
                        <input placeholder="e.g. Review blood pressure report" value={draft.follow_up_instructions} onChange={(e) => setNotesDraft({ ...notesDraft, [appt.id]: { ...draft, follow_up_instructions: e.target.value } })} />
                      </label>
                    </div>
                    <div className="row-actions">
                      <button className="btn btn-primary btn-sm" onClick={() => handleAction(appt.id, 'complete')}>Mark completed</button>
                      <button className="btn btn-ghost btn-sm" onClick={() => handleAction(appt.id, 'cancel')}>Cancel</button>
                    </div>
                  </div>
                )}
                {appt.doctor_notes && appt.status === 'completed' && (
                  <p className="muted-text"><strong>Notes:</strong> {appt.doctor_notes}</p>
                )}
              </div>
            )
          })}
          {appointments.length === 0 && <p className="empty-state">No appointments yet.</p>}
        </div>
      </article>
    </section>
  )
}

export function WorkerPortalPage({ user }: { user: AuthUser }) {
  const [patients, setPatients] = useState<PatientSummary[]>([])
  const [followUps, setFollowUps] = useState<FollowUp[]>([])
  const [selected, setSelected] = useState<PatientSummary | null>(null)
  const [prescriptions, setPrescriptions] = useState<Prescription[]>([])
  const [documents, setDocuments] = useState<MedicalDocument[]>([])
  const [translations, setTranslations] = useState<Array<{ id: number; original_text: string; translated_text: string; review_required: boolean }>>([])
  const [adherence, setAdherence] = useState<{ total_logged: number; taken: number; skipped: number; missed: number; adherence_percent: number } | null>(null)
  const [search, setSearch] = useState('')
  const [fuForm, setFuForm] = useState({ patient_id: '', due_at: '', notes: '' })
  const [rxForm, setRxForm] = useState({ medication_name: '', dosage: '', instructions: '', prescription_date: new Date().toISOString().slice(0, 10) })
  const [docTitle, setDocTitle] = useState('')
  const [docFile, setDocFile] = useState<File | null>(null)
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  useEffect(() => {
    if (!user.worker_approved) return
    Promise.all([listAssignedPatients(), listWorkerFollowUps()])
      .then(([p, f]) => { setPatients(p); setFollowUps(f) })
      .catch(() => setErr('Unable to load assigned patients.'))
  }, [user.worker_approved])

  if (!user.worker_approved) {
    return (
      <section className="page-container">
        <div className="panel notice-banner">
          <h2>Account Awaiting Administrator Approval</h2>
          <p>
            Your healthcare worker profile ({user.designation || 'Staff'}) is currently{' '}
            <strong>{user.approval_status || 'pending'}</strong>. An administrator must approve your
            account and assign patients before you can access patient records.
          </p>
        </div>
      </section>
    )
  }

  const openPatient = async (patient: PatientSummary) => {
    setSelected(patient)
    setFuForm((f) => ({ ...f, patient_id: String(patient.id) }))
    try {
      const [rx, docs, tr, adh] = await Promise.all([
        listPatientPrescriptions(patient.id),
        listMedicalDocuments({ patient_id: patient.id }),
        listTranslationHistory(patient.id),
        getPatientAdherenceForWorker(patient.id),
      ])
      setPrescriptions(rx)
      setDocuments(docs)
      setTranslations(tr)
      setAdherence(adh)
      setErr('')
    } catch {
      setErr('Unable to load authorized records for this patient.')
    }
  }

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault()
    setPatients(await listAssignedPatients(search))
  }

  const handleAddFu = async (e: FormEvent) => {
    e.preventDefault()
    try {
      const created = await createFollowUp({ patient_id: Number(fuForm.patient_id), due_at: fuForm.due_at, notes: fuForm.notes })
      setFollowUps([created, ...followUps])
      setFuForm({ ...fuForm, due_at: '', notes: '' })
      setMsg('Follow-up scheduled.')
    } catch {
      setErr('Unable to schedule follow-up.')
    }
  }

  const handleCompleteFu = async (id: number) => {
    const updated = await completeFollowUp(id)
    setFollowUps(followUps.map((f) => (f.id === id ? updated : f)))
  }

  const handleAddRx = async (e: FormEvent) => {
    e.preventDefault()
    if (!selected) return
    try {
      const created = await createPrescription({ ...rxForm, patient_id: selected.id })
      setPrescriptions([created, ...prescriptions])
      setRxForm({ ...rxForm, medication_name: '', dosage: '', instructions: '' })
      setMsg('Prescription saved.')
    } catch {
      setErr('Unable to save prescription.')
    }
  }

  const handleUploadDoc = async (e: FormEvent) => {
    e.preventDefault()
    if (!selected || !docFile) return
    try {
      await uploadMedicalDocument({ patient_id: selected.id, document_type: 'medical_guidance', title: docTitle, file: docFile })
      setDocuments(await listMedicalDocuments({ patient_id: selected.id }))
      setDocTitle('')
      setDocFile(null)
      setMsg('Document uploaded securely.')
    } catch {
      setErr('Unable to upload document.')
    }
  }

  return (
    <section className="page-container">
      <div className="page-header">
        <div>
          <p className="eyebrow">HEALTHCARE WORKER PORTAL</p>
          <h1>Assigned Patients &amp; Follow-up Care</h1>
          <p className="muted-text">Only patients assigned by an administrator are accessible.</p>
        </div>
      </div>

      {msg && <p className="alert alert-success">{msg}</p>}
      {err && <p className="alert alert-error">{err}</p>}

      <div className="kpi-grid">
        <article className="kpi-card"><span>Assigned Patients</span><strong>{patients.length}</strong></article>
        <article className="kpi-card"><span>Scheduled Follow-ups</span><strong>{followUps.filter((f) => f.status === 'scheduled').length}</strong></article>
        <article className="kpi-card"><span>Completed Follow-ups</span><strong>{followUps.filter((f) => f.status === 'completed').length}</strong></article>
        <article className="kpi-card"><span>Verification</span><strong>Approved</strong></article>
      </div>

      <div className="two-col-grid">
        <article className="panel">
          <h3>Assigned Patients</h3>
          <form className="inline-form" onSubmit={handleSearch}>
            <input placeholder="Search name or email" value={search} onChange={(e) => setSearch(e.target.value)} />
            <button className="btn btn-outline btn-sm" type="submit">Search</button>
          </form>
          <div className="list-stack">
            {patients.map((p) => (
              <div className={`list-row ${selected?.id === p.id ? 'selected-row' : ''}`} key={p.id}>
                <div>
                  <strong>{p.full_name}</strong>
                  <small>{p.email} · Lang: {p.preferred_language}</small>
                </div>
                <button className="btn btn-primary btn-sm" onClick={() => openPatient(p)}>Open</button>
              </div>
            ))}
            {patients.length === 0 && <p className="empty-state">No patients assigned yet. Contact your administrator.</p>}
          </div>
        </article>

        <article className="panel">
          <h3>Follow-up Tasks</h3>
          <form className="stack-form" onSubmit={handleAddFu}>
            <select required value={fuForm.patient_id} onChange={(e) => setFuForm({ ...fuForm, patient_id: e.target.value })}>
              <option value="">Select patient</option>
              {patients.map((p) => <option key={p.id} value={p.id}>{p.full_name}</option>)}
            </select>
            <input required type="datetime-local" value={fuForm.due_at} onChange={(e) => setFuForm({ ...fuForm, due_at: e.target.value })} />
            <input required placeholder="Follow-up notes" value={fuForm.notes} onChange={(e) => setFuForm({ ...fuForm, notes: e.target.value })} />
            <button className="btn btn-primary" type="submit">Schedule follow-up</button>
          </form>
          <div className="list-stack">
            {followUps.map((f) => (
              <div className="list-row" key={f.id}>
                <div>
                  <strong>Patient #{f.patient_id} · {f.notes}</strong>
                  <small>{new Date(f.due_at).toLocaleString()} · {f.status}</small>
                </div>
                {f.status === 'scheduled' && <button className="btn btn-outline btn-sm" onClick={() => handleCompleteFu(f.id)}>Complete</button>}
              </div>
            ))}
          </div>
        </article>
      </div>

      {selected && (
        <div className="two-col-grid">
          <article className="panel">
            <h3>{selected.full_name} — Records &amp; Adherence</h3>
            {adherence && (
              <div className="mini-stats">
                <span>Adherence: <strong>{adherence.adherence_percent}%</strong></span>
                <span>Taken: <strong>{adherence.taken}</strong></span>
                <span>Skipped: <strong>{adherence.skipped}</strong></span>
                <span>Missed: <strong>{adherence.missed}</strong></span>
              </div>
            )}
            <form className="stack-form" onSubmit={handleAddRx}>
              <h4>Add Prescription</h4>
              <input required placeholder="Medicine name" value={rxForm.medication_name} onChange={(e) => setRxForm({ ...rxForm, medication_name: e.target.value })} />
              <div className="form-row">
                <input required placeholder="Dosage (e.g. 500 mg)" value={rxForm.dosage} onChange={(e) => setRxForm({ ...rxForm, dosage: e.target.value })} />
                <input required type="date" value={rxForm.prescription_date} onChange={(e) => setRxForm({ ...rxForm, prescription_date: e.target.value })} />
              </div>
              <textarea required placeholder="Instructions" value={rxForm.instructions} onChange={(e) => setRxForm({ ...rxForm, instructions: e.target.value })} />
              <button className="btn btn-primary btn-sm" type="submit">Save prescription</button>
            </form>
            <div className="list-stack">
              {prescriptions.map((rx) => (
                <div className="list-row" key={rx.id}>
                  <div><strong>{rx.medication_name} · {rx.dosage}</strong><small>{rx.instructions}</small></div>
                  <small>{rx.prescription_date}</small>
                </div>
              ))}
            </div>
          </article>

          <article className="panel">
            <h3>Upload Guidance &amp; Translation History</h3>
            <form className="stack-form" onSubmit={handleUploadDoc}>
              <input required placeholder="Document title" value={docTitle} onChange={(e) => setDocTitle(e.target.value)} />
              <input required type="file" accept=".pdf,.jpg,.jpeg,.png" onChange={(e) => setDocFile(e.target.files?.[0] || null)} />
              <button className="btn btn-outline btn-sm" type="submit">Upload for patient</button>
            </form>
            <div className="list-stack">
              {documents.map((d) => (
                <div className="list-row" key={d.id}>
                  <div><strong>{d.title}</strong><small>{d.document_type} · {d.processing_status}</small></div>
                </div>
              ))}
              {translations.map((tr) => (
                <div className="card-item" key={tr.id}>
                  <strong>{tr.translated_text}</strong>
                  <small>{tr.original_text} · {tr.review_required ? 'Review required' : 'Reviewed'}</small>
                </div>
              ))}
            </div>
          </article>
        </div>
      )}
    </section>
  )
}
