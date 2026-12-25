import { FormEvent, useEffect, useState } from 'react'
import { t, toUiLang, type UiLang } from './i18n'
import { AdminDashboardPage } from './pages/AdminPages'
import { DoctorPortalPage, WorkerPortalPage } from './pages/DoctorWorkerPages'
import {
  AIAssistantView,
  AppointmentsView,
  EducationView,
  EmergencyView,
  FacilitiesView,
  MedicalRecordsView,
  PatientDashboardView,
  RemindersView,
  SymptomGuideView,
  TranslationView,
  VoiceAssistantView,
} from './pages/PatientPages'
import {
  type AuthUser,
  getHealthStatus,
  getProfile,
  loginAccount,
  logoutAccount,
  registerAccount,
  updateProfile,
} from './services/api'

type Connection = 'checking' | 'connected' | 'offline'

export default function App() {
  const [connection, setConnection] = useState<Connection>('checking')
  const [user, setUser] = useState<AuthUser | null>(null)
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login')
  const [page, setPage] = useState<string>('dashboard')
  const [uiLang, setUiLang] = useState<UiLang>('en')
  const [installPrompt, setInstallPrompt] = useState<any>(null)

  useEffect(() => {
    const onExpired = () => {
      setUser(null)
      setAuthMode('login')
    }
    const onOnline = () => setConnection('connected')
    const onOffline = () => setConnection('offline')
    const onBeforeInstall = (e: Event) => {
      e.preventDefault()
      setInstallPrompt(e)
    }

    window.addEventListener('arogyamitra:session-expired', onExpired)
    window.addEventListener('online', onOnline)
    window.addEventListener('offline', onOffline)
    window.addEventListener('beforeinstallprompt', onBeforeInstall)

    getHealthStatus()
      .then(() => setConnection('connected'))
      .catch(() => setConnection('offline'))

    if (localStorage.getItem('arogyamitra_token')) {
      getProfile()
        .then((u) => {
          setUser(u)
          setUiLang(toUiLang(u.preferred_language.code))
          setPage(u.role === 'admin' ? 'admin_overview' : u.is_doctor ? 'doctor_portal' : u.role === 'healthcare_worker' ? 'worker_portal' : 'dashboard')
        })
        .catch(() => {
          localStorage.removeItem('arogyamitra_token')
        })
    }

    return () => {
      window.removeEventListener('arogyamitra:session-expired', onExpired)
      window.removeEventListener('online', onOnline)
      window.removeEventListener('offline', onOffline)
      window.removeEventListener('beforeinstallprompt', onBeforeInstall)
    }
  }, [])

  const handleAuthSuccess = (nextUser: AuthUser, token: string, refreshToken?: string) => {
    localStorage.setItem('arogyamitra_token', token)
    if (refreshToken) localStorage.setItem('arogyamitra_refresh_token', refreshToken)
    setUser(nextUser)
    setUiLang(toUiLang(nextUser.preferred_language.code))
    setPage(
      nextUser.role === 'admin'
        ? 'admin_overview'
        : nextUser.is_doctor
          ? 'doctor_portal'
          : nextUser.role === 'healthcare_worker'
            ? 'worker_portal'
            : 'dashboard'
    )
  }

  const handleSignOut = async () => {
    await logoutAccount()
    localStorage.removeItem('arogyamitra_token')
    localStorage.removeItem('arogyamitra_refresh_token')
    setUser(null)
    setAuthMode('login')
  }

  if (!user) {
    if (localStorage.getItem('arogyamitra_token')) {
      return <div className="loading-page">Loading ArogyaMitra...</div>
    }
    return (
      <AuthScreen
        mode={authMode}
        onSwitch={() => setAuthMode(authMode === 'login' ? 'register' : 'login')}
        onSuccess={handleAuthSuccess}
      />
    )
  }

  const navItems: Array<[string, string]> =
    user.role === 'admin'
      ? [
          ['admin_overview', 'Admin Dashboard'],
          ['admin_users', 'Users & Approvals'],
          ['admin_content', 'Content & Facilities'],
          ['admin_monitoring', 'System Monitoring'],
          ['education', t(uiLang, 'education')],
          ['profile', t(uiLang, 'profile')],
        ]
      : user.is_doctor
        ? [
            ['doctor_portal', 'Doctor Portal'],
            ['worker_portal', 'Assigned Patients'],
            ['facilities', t(uiLang, 'facilities')],
            ['education', t(uiLang, 'education')],
            ['emergency', t(uiLang, 'emergency')],
            ['profile', t(uiLang, 'profile')],
          ]
        : user.role === 'healthcare_worker'
          ? [
              ['worker_portal', 'Worker Dashboard'],
              ['translate', t(uiLang, 'translate')],
              ['facilities', t(uiLang, 'facilities')],
              ['education', t(uiLang, 'education')],
              ['emergency', t(uiLang, 'emergency')],
              ['profile', t(uiLang, 'profile')],
            ]
          : [
              ['dashboard', t(uiLang, 'dashboard')],
              ['records', t(uiLang, 'records')],
              ['translate', t(uiLang, 'translate')],
              ['assistant', t(uiLang, 'assistant')],
              ['voice', t(uiLang, 'voice')],
              ['symptoms', t(uiLang, 'symptoms')],
              ['reminders', t(uiLang, 'reminders')],
              ['appointments', t(uiLang, 'appointments')],
              ['facilities', t(uiLang, 'facilities')],
              ['education', t(uiLang, 'education')],
              ['emergency', t(uiLang, 'emergency')],
              ['profile', t(uiLang, 'profile')],
            ]

  const renderPage = () => {
    if (page === 'profile') return <ProfileScreen user={user} onUpdated={(u) => { setUser(u); setUiLang(toUiLang(u.preferred_language.code)) }} />
    if (page === 'admin_overview' || page === 'admin_users' || page === 'admin_content' || page === 'admin_monitoring') {
      return user.role === 'admin' ? <AdminDashboardPage section={page} /> : <PatientDashboardView user={user} uiLang={uiLang} onNavigate={setPage} />
    }
    if (page === 'doctor_portal') return <DoctorPortalPage user={user} />
    if (page === 'worker_portal') return <WorkerPortalPage user={user} />
    if (page === 'records') return <MedicalRecordsView user={user} />
    if (page === 'translate') return <TranslationView user={user} />
    if (page === 'assistant') return <AIAssistantView user={user} />
    if (page === 'voice') return <VoiceAssistantView user={user} />
    if (page === 'symptoms') return <SymptomGuideView uiLang={uiLang} />
    if (page === 'reminders') return <RemindersView />
    if (page === 'appointments') return <AppointmentsView />
    if (page === 'facilities') return <FacilitiesView />
    if (page === 'education') return <EducationView uiLang={uiLang} />
    if (page === 'emergency') return <EmergencyView />
    return <PatientDashboardView user={user} uiLang={uiLang} onNavigate={setPage} />
  }

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <button className="brand" onClick={() => setPage(navItems[0][0])}>
          <span className="brand-mark">+</span>
          <span>Arogya<span className="brand-light">Mitra</span><small>Rural Healthcare AI</small></span>
        </button>
        <nav className="sidebar-nav" aria-label="Main navigation">
          {navItems.map(([key, label]) => (
            <button key={key} className={page === key ? 'active' : ''} onClick={() => setPage(key)}>
              {label}
            </button>
          ))}
        </nav>
        <div className="sidebar-divider" />
        <button className="btn btn-outline btn-sm full-width" onClick={handleSignOut}>{t(uiLang, 'logout')}</button>
        <div className="help-card">
          <strong>Emergency Help</strong>
          <span>India National Emergency</span>
          <a href="tel:112">Call 112 Now</a>
        </div>
      </aside>

      <div className="content-shell">
        <header className="topbar">
          <div className="mobile-brand">
            <span className="brand-mark" style={{ width: 28, height: 28, fontSize: 16 }}>+</span>
            <span>Arogya<span className="brand-light">Mitra</span></span>
          </div>
          <div className="top-actions">
            {installPrompt && (
              <button
                className="btn btn-primary btn-sm"
                onClick={() => { installPrompt.prompt(); setInstallPrompt(null) }}
              >
                Install App
              </button>
            )}
            <span className={`status-pill status-${connection}`}>
              <span className="dot" />
              {connection === 'connected' ? t(uiLang, 'online') : connection === 'checking' ? 'Checking...' : t(uiLang, 'offline')}
            </span>
            <select
              className="lang-select"
              aria-label="Interface language"
              value={uiLang}
              onChange={(e) => setUiLang(e.target.value as UiLang)}
            >
              <option value="en">English</option>
              <option value="hi">हिन्दी</option>
              <option value="mr">मराठी</option>
            </select>
            <button className="avatar-btn" onClick={() => setPage('profile')} title={user.full_name}>
              {user.full_name.charAt(0).toUpperCase()}
            </button>
          </div>
        </header>

        {renderPage()}

        <footer className="app-footer">
          <span>ArogyaMitra · Multilingual Healthcare Assistance Platform</span>
          <span>{t(uiLang, 'disclaimer')}</span>
        </footer>
      </div>

      {/* Compact mobile bottom navigation */}
      <nav className="mobile-bottom-nav" aria-label="Mobile navigation">
        {user.role === 'patient' ? (
          <>
            <button className={page === 'dashboard' ? 'active' : ''} onClick={() => setPage('dashboard')}>Home</button>
            <button className={page === 'records' ? 'active' : ''} onClick={() => setPage('records')}>Records</button>
            <button className={page === 'assistant' ? 'active' : ''} onClick={() => setPage('assistant')}>AI</button>
            <button className={page === 'reminders' ? 'active' : ''} onClick={() => setPage('reminders')}>Reminders</button>
            <button className={page === 'profile' ? 'active' : ''} onClick={() => setPage('profile')}>Profile</button>
          </>
        ) : (
          navItems.slice(0, 5).map(([key, label]) => (
            <button key={key} className={page === key ? 'active' : ''} onClick={() => setPage(key)}>
              {label.split(' ')[0]}
            </button>
          ))
        )}
      </nav>
    </main>
  )
}

function AuthScreen({
  mode,
  onSwitch,
  onSuccess,
}: {
  mode: 'login' | 'register'
  onSwitch: () => void
  onSuccess: (user: AuthUser, token: string, refreshToken?: string) => void
}) {
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    phone_number: '',
    preferred_language: 'en',
    role: 'patient' as 'patient' | 'healthcare_worker',
    account_kind: 'patient' as 'patient' | 'doctor' | 'healthcare_worker',
    specialization: '',
    facility_name: '',
    license_number: '',
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const res =
        mode === 'login'
          ? await loginAccount(form.email, form.password)
          : await registerAccount({
              full_name: form.full_name,
              email: form.email,
              password: form.password,
              phone_number: form.phone_number || undefined,
              preferred_language: form.preferred_language,
              role: form.account_kind === 'patient' ? 'patient' : 'healthcare_worker',
              is_doctor: form.account_kind === 'doctor',
              specialization: form.specialization || undefined,
              facility_name: form.facility_name || undefined,
              license_number: form.license_number || undefined,
            })
      onSuccess(res.user, res.access_token, res.refresh_token)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Unable to connect to the server. Please verify the backend is running.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-layout">
      <section className="auth-intro">
        <div className="brand">
          <span className="brand-mark">+</span>
          <span>Arogya<span className="brand-light">Mitra</span></span>
        </div>
        <p className="eyebrow" style={{ marginTop: 18 }}>RURAL MULTILINGUAL HEALTHCARE</p>
        <h1>Healthcare in Your Language, <span>Care for Everyone.</span></h1>
        <p>Understand prescriptions, translate medical reports, track medication reminders, book verified doctors, and access health education in regional Indian languages.</p>
      </section>
      <section className="auth-card">
        <p className="eyebrow">{mode === 'login' ? 'WELCOME BACK' : 'CREATE ACCOUNT'}</p>
        <h2>{mode === 'login' ? 'Sign in to ArogyaMitra' : 'Join ArogyaMitra'}</h2>
        <form className="stack-form" onSubmit={submit}>
          {mode === 'register' && (
            <label>Full Name
              <input required minLength={2} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            </label>
          )}
          <label>Email Address
            <input required type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </label>
          <label>Password
            <input required minLength={8} type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          </label>
          {mode === 'register' && (
            <>
              <div className="form-row">
                <label>Preferred Language
                  <select value={form.preferred_language} onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}>
                    <option value="en">English</option><option value="hi">Hindi</option><option value="mr">Marathi</option><option value="bn">Bengali</option><option value="gu">Gujarati</option><option value="ta">Tamil</option><option value="te">Telugu</option>
                  </select>
                </label>
                <label>Account Type
                  <select value={form.account_kind} onChange={(e) => setForm({ ...form, account_kind: e.target.value as any })}>
                    <option value="patient">Patient</option>
                    <option value="doctor">Doctor (Requires verification)</option>
                    <option value="healthcare_worker">Healthcare Worker (Requires approval)</option>
                  </select>
                </label>
              </div>
              {form.account_kind !== 'patient' && (
                <div className="form-row">
                  <label>Facility Name
                    <input value={form.facility_name} onChange={(e) => setForm({ ...form, facility_name: e.target.value })} />
                  </label>
                  <label>{form.account_kind === 'doctor' ? 'Specialization' : 'Designation'}
                    <input value={form.specialization} onChange={(e) => setForm({ ...form, specialization: e.target.value })} />
                  </label>
                </div>
              )}
              {form.account_kind === 'doctor' && (
                <label>Medical Registration / License Number
                  <input value={form.license_number} onChange={(e) => setForm({ ...form, license_number: e.target.value })} />
                </label>
              )}
            </>
          )}
          {error && <p className="alert alert-error" role="alert">{error}</p>}
          <button className="btn btn-primary full-width" disabled={busy} type="submit">
            {busy ? 'Please wait...' : mode === 'login' ? 'Sign in' : 'Create account'}
          </button>
        </form>
        <p className="switch-text">
          {mode === 'login' ? 'New to ArogyaMitra?' : 'Already have an account?'}{' '}
          <button className="link-btn" onClick={onSwitch}>{mode === 'login' ? 'Create an account' : 'Sign in'}</button>
        </p>
      </section>
    </main>
  )
}

function ProfileScreen({ user, onUpdated }: { user: AuthUser; onUpdated: (u: AuthUser) => void }) {
  const [form, setForm] = useState({
    full_name: user.full_name,
    phone_number: user.phone_number || '',
    preferred_language: user.preferred_language.code,
    address: user.address || '',
    blood_group: user.blood_group || '',
    allergies: user.allergies || '',
    chronic_conditions: user.chronic_conditions || '',
    emergency_contact_name: user.emergency_contact_name || '',
    emergency_contact_phone: user.emergency_contact_phone || '',
    facility_name: user.facility_name || '',
    specialization: user.specialization || '',
    designation: user.designation || '',
  })
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  const save = async (e: FormEvent) => {
    e.preventDefault()
    setMsg(''); setErr('')
    try {
      const updated = await updateProfile(form)
      onUpdated(updated)
      setMsg('Profile updated successfully.')
    } catch (error: any) {
      setErr(error.response?.data?.detail || 'Could not update profile.')
    }
  }

  return (
    <section className="page-container">
      <div className="page-header"><div><p className="eyebrow">ACCOUNT SETTINGS</p><h1>My Profile</h1></div></div>
      <article className="panel" style={{ maxWidth: 680 }}>
        {msg && <p className="alert alert-success">{msg}</p>}
        {err && <p className="alert alert-error">{err}</p>}
        <form className="stack-form" onSubmit={save}>
          <div className="form-row">
            <label>Full Name<input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></label>
            <label>Phone Number<input value={form.phone_number} onChange={(e) => setForm({ ...form, phone_number: e.target.value })} /></label>
          </div>
          <div className="form-row">
            <label>Preferred Language
              <select value={form.preferred_language} onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}>
                <option value="en">English</option><option value="hi">Hindi</option><option value="mr">Marathi</option><option value="bn">Bengali</option><option value="gu">Gujarati</option><option value="ta">Tamil</option><option value="te">Telugu</option><option value="kn">Kannada</option><option value="ml">Malayalam</option><option value="pa">Punjabi</option><option value="ur">Urdu</option><option value="or">Odia</option>
              </select>
            </label>
            <label>Address<input value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} /></label>
          </div>
          {user.role === 'patient' && (
            <>
              <div className="form-row">
                <label>Blood Group<input placeholder="e.g. O+" value={form.blood_group} onChange={(e) => setForm({ ...form, blood_group: e.target.value })} /></label>
                <label>Allergies<input placeholder="e.g. Penicillin" value={form.allergies} onChange={(e) => setForm({ ...form, allergies: e.target.value })} /></label>
              </div>
              <label>Self-Reported Conditions<input placeholder="e.g. Hypertension, Diabetes" value={form.chronic_conditions} onChange={(e) => setForm({ ...form, chronic_conditions: e.target.value })} /></label>
              <div className="form-row">
                <label>Emergency Contact Name<input value={form.emergency_contact_name} onChange={(e) => setForm({ ...form, emergency_contact_name: e.target.value })} /></label>
                <label>Emergency Contact Phone<input value={form.emergency_contact_phone} onChange={(e) => setForm({ ...form, emergency_contact_phone: e.target.value })} /></label>
              </div>
            </>
          )}
          {user.role === 'healthcare_worker' && (
            <div className="form-row">
              <label>Facility Name<input value={form.facility_name} onChange={(e) => setForm({ ...form, facility_name: e.target.value })} /></label>
              <label>Specialization<input value={form.specialization} onChange={(e) => setForm({ ...form, specialization: e.target.value })} /></label>
            </div>
          )}
          <button className="btn btn-primary" type="submit">Save Profile</button>
        </form>
      </article>
    </section>
  )
}
