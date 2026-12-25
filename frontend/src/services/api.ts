import axios from 'axios'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '',
  timeout: 15000,
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('arogyamitra_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(undefined, (error) => {
  if (error.response?.status === 401) {
    localStorage.removeItem('arogyamitra_token')
    localStorage.removeItem('arogyamitra_refresh_token')
    window.dispatchEvent(new Event('arogyamitra:session-expired'))
  }
  return Promise.reject(error)
})

export type SupportedLanguage =
  | 'en' | 'hi' | 'mr' | 'bn' | 'gu' | 'ta' | 'te' | 'kn' | 'ml' | 'pa' | 'ur' | 'or'

export type HealthStatus = {
  status: string
  database: string
  ai_provider?: string
  storage_provider?: string
}

export type AuthUser = {
  id: number
  full_name: string
  email: string
  phone_number: string | null
  role: 'patient' | 'healthcare_worker' | 'admin'
  is_active: boolean
  preferred_language: { code: string; name: string }
  age: number | null
  facility_name: string | null
  specialization: string | null
  date_of_birth: string | null
  gender: string | null
  address: string | null
  designation: string | null
  worker_approved: boolean | null
  is_doctor: boolean | null
  approval_status: string | null
  license_number: string | null
  experience_years: number | null
  bio: string | null
  blood_group: string | null
  allergies: string | null
  chronic_conditions: string | null
  emergency_contact_name: string | null
  emergency_contact_phone: string | null
}

type AuthResponse = {
  access_token: string
  refresh_token?: string
  token_type: string
  user: AuthUser
}

export async function getHealthStatus(): Promise<HealthStatus> {
  const response = await api.get<HealthStatus>('/api/v1/health')
  return response.data
}

export async function registerAccount(payload: {
  full_name: string
  email: string
  password: string
  phone_number?: string
  age?: number
  date_of_birth?: string
  gender?: string
  address?: string
  preferred_language: string
  role: 'patient' | 'healthcare_worker'
  designation?: string
  facility_name?: string
  specialization?: string
  is_doctor?: boolean
  license_number?: string
}): Promise<AuthResponse> {
  const response = await api.post<AuthResponse>('/api/v1/auth/register', payload)
  return response.data
}

export async function loginAccount(email: string, password: string): Promise<AuthResponse> {
  const response = await api.post<AuthResponse>('/api/v1/auth/login', { email, password })
  return response.data
}

export async function logoutAccount(): Promise<void> {
  try {
    await api.post('/api/v1/auth/logout')
  } catch {
    // Ignore errors on logout
  }
}

export async function getProfile(): Promise<AuthUser> {
  const response = await api.get<AuthUser>('/api/v1/auth/me')
  return response.data
}

export async function updateProfile(payload: Record<string, unknown>): Promise<AuthUser> {
  const response = await api.put<AuthUser>('/api/v1/users/profile', payload)
  return response.data
}

// ── Medical Documents & History ──────────────────────────────────────────────
export type StructuredMedication = {
  medicine_name: string | null
  strength: string | null
  dosage: string | null
  frequency: string | null
  duration: string | null
  timing: string | null
  instructions: string | null
  review_required: boolean
}

export type StructuredDocData = {
  document_type: string
  clinician_name: string | null
  prescription_date: string | null
  follow_up_date: string | null
  conditions: string[]
  warnings: string[]
  medications: StructuredMedication[]
  raw_text_available: boolean
  extraction_method: string
  ocr_available: boolean
  review_required: boolean
  notes: string[]
}

export type MedicalDocument = {
  id: number
  patient_id: number
  document_type: string
  title: string
  description: string | null
  original_filename: string
  content_type: string
  file_size: number
  document_date: string | null
  processing_status: 'uploaded' | 'processing' | 'review_required' | 'completed' | 'failed'
  extracted_text: string | null
  structured_data: StructuredDocData | null
  simplified_explanation: string | null
  translated_explanation: string | null
  target_language: string | null
  processing_error: string | null
  reviewed_at: string | null
  created_at: string
}

export async function listMedicalDocuments(params?: {
  patient_id?: number
  document_type?: string
  search?: string
}): Promise<MedicalDocument[]> {
  const response = await api.get<{ items: MedicalDocument[] }>('/api/v1/records/documents', { params })
  return response.data.items
}

export async function uploadMedicalDocument(payload: {
  patient_id?: number
  document_type: string
  title: string
  description?: string
  document_date?: string
  target_language?: string
  file: File
}): Promise<MedicalDocument> {
  const formData = new FormData()
  if (payload.patient_id) formData.append('patient_id', String(payload.patient_id))
  formData.append('document_type', payload.document_type)
  formData.append('title', payload.title)
  if (payload.description) formData.append('description', payload.description)
  if (payload.document_date) formData.append('document_date', payload.document_date)
  if (payload.target_language) formData.append('target_language', payload.target_language)
  formData.append('auto_process', 'true')
  formData.append('file', payload.file)
  const response = await api.post<MedicalDocument>('/api/v1/records/documents', formData)
  return response.data
}

export async function processMedicalDocument(id: number, targetLanguage: string): Promise<MedicalDocument> {
  const response = await api.post<MedicalDocument>(`/api/v1/records/documents/${id}/process`, {
    target_language: targetLanguage,
  })
  return response.data
}

export async function reviewMedicalDocument(
  id: number,
  body: Record<string, unknown>
): Promise<MedicalDocument> {
  const response = await api.patch<MedicalDocument>(`/api/v1/records/documents/${id}/review`, body)
  return response.data
}

export async function deleteMedicalDocument(id: number): Promise<void> {
  await api.delete(`/api/v1/records/documents/${id}`)
}

export async function downloadMedicalDocument(doc: MedicalDocument): Promise<void> {
  const response = await api.get(`/api/v1/records/documents/${doc.id}/download`, { responseType: 'blob' })
  const url = URL.createObjectURL(response.data)
  const link = window.document.createElement('a')
  link.href = url
  link.download = doc.original_filename
  link.click()
  URL.revokeObjectURL(url)
}

export type Prescription = {
  id: number
  patient_id: number
  healthcare_worker_id: number
  medication_name: string
  dosage: string
  instructions: string
  prescription_date: string
  document_id: number | null
  frequency?: string | null
  duration?: string | null
  timing?: string | null
  clinician_name?: string | null
  follow_up_date?: string | null
  warnings?: string | null
}

export async function listPatientPrescriptions(patientId?: number): Promise<Prescription[]> {
  const response = await api.get<Prescription[]>('/api/v1/records/prescriptions', {
    params: patientId ? { patient_id: patientId } : undefined,
  })
  return response.data
}

export async function createPrescription(payload: {
  patient_id: number
  medication_name: string
  dosage: string
  instructions: string
  prescription_date: string
  frequency?: string
  duration?: string
  timing?: string
  clinician_name?: string
  warnings?: string
  verified_by_user?: boolean
}): Promise<Prescription> {
  const response = await api.post<Prescription>('/api/v1/records/prescriptions', payload)
  return response.data
}

export type MedicalHistoryItem = {
  id: number
  patient_id: number
  category: string
  title: string
  details: string | null
  recorded_date: string
}

export async function listMedicalHistory(patientId?: number): Promise<MedicalHistoryItem[]> {
  const response = await api.get<MedicalHistoryItem[]>('/api/v1/records/history', {
    params: patientId ? { patient_id: patientId } : undefined,
  })
  return response.data
}

export async function addMedicalHistory(payload: {
  category: string
  title: string
  details?: string
  recorded_date: string
}): Promise<MedicalHistoryItem> {
  const response = await api.post<MedicalHistoryItem>('/api/v1/records/history', payload)
  return response.data
}

export async function deleteMedicalHistory(id: number): Promise<void> {
  await api.delete(`/api/v1/records/history/${id}`)
}

export type TimelineEvent = { kind: string; id: number; date: string; title: string; subtitle: string }
export async function getPatientTimeline(patientId?: number): Promise<TimelineEvent[]> {
  const response = await api.get<TimelineEvent[]>('/api/v1/records/timeline', {
    params: patientId ? { patient_id: patientId } : undefined,
  })
  return response.data
}

// ── Reminders & Adherence ────────────────────────────────────────────────────
export type Reminder = {
  id: number
  patient_id: number
  medication_name: string
  dosage: string
  instructions: string
  scheduled_at: string
  end_at: string | null
  repeat_days: string
  caregiver_consent: boolean
  caregiver_phone: string | null
  status: 'scheduled' | 'taken' | 'skipped' | 'missed' | 'cancelled'
  delivery_status: string
  taken_at: string | null
  notification_attempts: number
}

export async function listReminders(includeCompleted = true): Promise<Reminder[]> {
  const response = await api.get<Reminder[]>('/api/v1/reminders', {
    params: { include_completed: includeCompleted },
  })
  return response.data
}

export async function createReminder(payload: {
  medication_name: string
  dosage: string
  instructions: string
  scheduled_at: string
  end_at?: string
  repeat_days?: string
  caregiver_consent?: boolean
  caregiver_phone?: string
}): Promise<Reminder> {
  const response = await api.post<Reminder>('/api/v1/reminders', payload)
  return response.data
}

export async function updateReminderStatus(
  id: number,
  status: 'taken' | 'skipped' | 'missed' | 'cancelled'
): Promise<Reminder> {
  const response = await api.patch<Reminder>(`/api/v1/reminders/${id}/${status}`)
  return response.data
}

export async function deleteReminder(id: number): Promise<void> {
  await api.delete(`/api/v1/reminders/${id}`)
}

export type AdherenceStats = {
  total_logged: number
  taken: number
  skipped: number
  missed: number
  adherence_percent: number
  notification_services: {
    web_push: { configured: boolean; status: string; detail: string }
    caregiver_sms: { configured: boolean; status: string; detail: string }
  }
}

export async function getAdherenceStats(): Promise<AdherenceStats> {
  const response = await api.get<AdherenceStats>('/api/v1/reminders/adherence')
  return response.data
}

// ── Health Education & Symptoms ──────────────────────────────────────────────
export type HealthContent = {
  id: number
  title: string
  description: string
  category: string
  language_code: string
  body: string
  publication_date: string
  author_id: number
  status?: string
  source_name?: string | null
  translation_status?: string
  reviewed_by?: string | null
  is_symptom_guide?: boolean
}

export async function listHealthContent(params?: {
  language_code?: string
  category?: string
  search?: string
  is_symptom_guide?: boolean
}): Promise<HealthContent[]> {
  const response = await api.get<HealthContent[]>('/api/v1/content', { params })
  return response.data
}

export async function listBookmarks(): Promise<Array<{ id: number; content_id: number }>> {
  const response = await api.get('/api/v1/education/bookmarks')
  return response.data
}

export async function addBookmark(contentId: number): Promise<void> {
  await api.post(`/api/v1/education/bookmarks/${contentId}`)
}

export async function removeBookmark(contentId: number): Promise<void> {
  await api.delete(`/api/v1/education/bookmarks/${contentId}`)
}

// ── Emergency & Facilities ───────────────────────────────────────────────────
export async function listEmergencyContacts(): Promise<Array<{ id: number; name: string; phone_number: string; region?: string; is_verified: boolean }>> {
  const response = await api.get('/api/v1/emergency/contacts')
  return response.data
}

export type PersonalEmergencyContact = {
  id: number
  name: string
  relationship: string | null
  phone_number: string
  is_primary: boolean
}

export async function listPersonalContacts(): Promise<PersonalEmergencyContact[]> {
  const response = await api.get('/api/v1/emergency/personal-contacts')
  return response.data
}

export async function addPersonalContact(payload: {
  name: string
  relationship?: string
  phone_number: string
  is_primary?: boolean
}): Promise<PersonalEmergencyContact> {
  const response = await api.post('/api/v1/emergency/personal-contacts', payload)
  return response.data
}

export async function deletePersonalContact(id: number): Promise<void> {
  await api.delete(`/api/v1/emergency/personal-contacts/${id}`)
}

export type FacilityItem = {
  id: string
  source: 'directory' | 'openstreetmap'
  name: string
  facility_type: string
  phone_number: string | null
  address: string
  region: string | null
  latitude: number | null
  longitude: number | null
  services: string | null
  emergency_available: boolean | null
  distance_km: number | null
  verified: boolean
}

export async function searchFacilities(params: {
  query?: string
  facility_type?: string
  lat?: number
  lon?: number
  radius_km?: number
  use_osm?: boolean
}): Promise<{ items: FacilityItem[]; osm_status: string; disclaimer: string }> {
  const response = await api.get('/api/v1/facilities/search', { params })
  return response.data
}

// ── AI Assistant, Translation & Simplification ───────────────────────────────
export type AiResult = {
  original_text?: string
  translated_text?: string
  simplified_text?: string
  provider?: string
  verification_warnings?: string[]
  disclaimer: string
}

export async function simplifyMedicalText(text: string, targetLanguage: SupportedLanguage): Promise<AiResult> {
  const response = await api.post<AiResult>('/api/v1/ai/simplification', {
    text,
    source_language: 'en',
    target_language: targetLanguage,
  })
  return response.data
}

export async function translateMedicalText(text: string, targetLanguage: SupportedLanguage, sourceLanguage: SupportedLanguage = 'en'): Promise<AiResult> {
  const response = await api.post<AiResult>('/api/v1/ai/translation', {
    text,
    source_language: sourceLanguage,
    target_language: targetLanguage,
  })
  return response.data
}

export type SymptomGuidance = {
  symptom: string
  overview: string
  self_care: string[]
  warning_signs: string[]
  seek_care: string
  emergency: boolean
  disclaimer: string
}

export async function getSymptomGuidance(
  symptom: string,
  severity: 'mild' | 'moderate' | 'severe' | undefined,
  language: SupportedLanguage
): Promise<SymptomGuidance> {
  const response = await api.post<SymptomGuidance>('/api/v1/ai/symptoms', { symptom, severity, language })
  return response.data
}

export async function extractMedicalEntities(text: string, targetLanguage: SupportedLanguage) {
  const response = await api.post('/api/v1/ai/extract', {
    text,
    source_language: 'en',
    target_language: targetLanguage,
  })
  return response.data as {
    entities: Array<{ entity_type: string; value: string; confidence: string; review_required: boolean }>
    disclaimer: string
  }
}

export type ConversationSummary = { id: number; title: string; language_code: string; updated_at: string }
export type ConversationMessage = {
  id: number
  role: 'user' | 'assistant'
  content: string
  urgent_flag: boolean
  provider: string | null
  sources: Array<{ title: string; source: string }>
  created_at: string
}

export async function listConversations(): Promise<ConversationSummary[]> {
  const response = await api.get('/api/v1/ai/conversations')
  return response.data
}

export async function getConversation(id: number): Promise<{ id: number; title: string; messages: ConversationMessage[] }> {
  const response = await api.get(`/api/v1/ai/conversations/${id}`)
  return response.data
}

export async function deleteConversation(id: number): Promise<void> {
  await api.delete(`/api/v1/ai/conversations/${id}`)
}

export async function chatWithPatient(
  message: string,
  language: SupportedLanguage,
  conversationId?: number
): Promise<{
  answer: string
  conversation_id: number | null
  urgent_flag: boolean
  provider: string
  sources: Array<{ title: string; source: string }>
  disclaimer: string
}> {
  const response = await api.post('/api/v1/ai/chat', {
    message,
    language,
    conversation_id: conversationId,
  })
  return response.data
}

export async function analyzeMedicalImage(file: File): Promise<{ filename: string; answer: string; disclaimer: string }> {
  const formData = new FormData()
  formData.append('file', file)
  const response = await api.post('/api/v1/ai/vision', formData)
  return response.data
}

// ── Doctor Appointments ──────────────────────────────────────────────────────
export type DoctorCard = {
  id: number
  full_name: string
  email: string
  facility_name: string | null
  specialization: string | null
  designation: string | null
  experience_years: number | null
  bio: string | null
  open_slots: number
}

export type AvailabilitySlot = {
  id: number
  doctor_id: number
  slot_date: string
  start_time: string
  end_time: string
  duration_minutes: number
  is_booked: boolean
}

export type AppointmentItem = {
  id: number
  patient_id: number
  patient_name: string
  doctor_id: number
  doctor_name: string
  slot_id: number | null
  appointment_date: string
  start_time: string
  end_time: string
  status: 'pending' | 'confirmed' | 'declined' | 'cancelled' | 'completed'
  reason: string | null
  doctor_notes: string | null
  follow_up_date: string | null
  follow_up_instructions: string | null
}

export async function listVerifiedDoctors(params?: { specialization?: string; search?: string }): Promise<DoctorCard[]> {
  const response = await api.get('/api/v1/appointments/doctors', { params })
  return response.data
}

export async function listDoctorSlots(doctorId: number, includeBooked = false): Promise<AvailabilitySlot[]> {
  const response = await api.get(`/api/v1/appointments/doctors/${doctorId}/slots`, {
    params: { include_booked: includeBooked },
  })
  return response.data
}

export async function publishDoctorSlots(payload: {
  slot_date: string
  start_time: string
  end_time: string
  duration_minutes: number
}): Promise<AvailabilitySlot[]> {
  const response = await api.post('/api/v1/appointments/slots', payload)
  return response.data
}

export async function removeDoctorSlot(slotId: number): Promise<void> {
  await api.delete(`/api/v1/appointments/slots/${slotId}`)
}

export async function bookAppointment(slotId: number, reason: string): Promise<AppointmentItem> {
  const response = await api.post('/api/v1/appointments/book', { slot_id: slotId, reason })
  return response.data
}

export async function listAppointments(status?: string): Promise<AppointmentItem[]> {
  const response = await api.get('/api/v1/appointments', { params: status ? { status } : undefined })
  return response.data
}

export async function transitionAppointment(
  id: number,
  action: 'confirm' | 'decline' | 'cancel' | 'complete',
  body?: { doctor_notes?: string; follow_up_date?: string; follow_up_instructions?: string }
): Promise<AppointmentItem> {
  const response = await api.patch(`/api/v1/appointments/${id}/${action}`, body || {})
  return response.data
}

// ── Worker ───────────────────────────────────────────────────────────────────
export type PatientSummary = { id: number; full_name: string; email: string; phone_number: string | null; preferred_language: string }
export type FollowUp = { id: number; patient_id: number; worker_id: number; due_at: string; notes: string; status: 'scheduled' | 'completed' | 'missed'; completed_at: string | null }

export async function listAssignedPatients(search?: string): Promise<PatientSummary[]> {
  const response = await api.get<PatientSummary[]>('/api/v1/worker/patients', { params: search ? { search } : undefined })
  return response.data
}

export async function listWorkerFollowUps(): Promise<FollowUp[]> {
  const response = await api.get<FollowUp[]>('/api/v1/worker/follow-ups')
  return response.data
}

export async function createFollowUp(payload: { patient_id: number; due_at: string; notes: string }): Promise<FollowUp> {
  const response = await api.post<FollowUp>('/api/v1/worker/follow-ups', payload)
  return response.data
}

export async function completeFollowUp(id: number): Promise<FollowUp> {
  const response = await api.patch<FollowUp>(`/api/v1/worker/follow-ups/${id}/complete`)
  return response.data
}

export async function listTranslationHistory(patientId: number) {
  const response = await api.get(`/api/v1/worker/patients/${patientId}/translation-history`)
  return response.data as Array<{
    id: number
    document_id: number
    original_text: string
    translated_text: string
    review_required: boolean
  }>
}

export async function getPatientAdherenceForWorker(patientId: number) {
  const response = await api.get(`/api/v1/worker/patients/${patientId}/adherence`)
  return response.data as { total_logged: number; taken: number; skipped: number; missed: number; adherence_percent: number }
}

// ── Admin ────────────────────────────────────────────────────────────────────
export type AdminAnalytics = {
  users: number
  patients: number
  doctors: number
  healthcare_workers: number
  pending_approvals: number
  active_users: number
  documents: number
  documents_processed: number
  translations: number
  follow_ups: number
  published_content: number
  active_reminders: number
  appointments_total: number
  appointments_by_status: Record<string, number>
  documents_by_category: Record<string, number>
  language_distribution: Record<string, number>
  adherence_summary: Record<string, number>
  ai_requests_total: number
  registrations_by_date: Array<{ date: string; count: number }>
  notifications_total: number
}

export async function listAdminAnalytics(): Promise<AdminAnalytics> {
  const response = await api.get<AdminAnalytics>('/api/v1/admin/analytics')
  return response.data
}

export type SystemMonitoring = {
  api_status: string
  database_status: string
  ai_provider: string
  ai_configured: boolean
  storage_provider: string
  scheduler_status: { running: boolean; backend: string; last_run: string | null; last_checked_due: number }
  notifications: {
    web_push: { configured: boolean; status: string; detail: string }
    caregiver_sms: { configured: boolean; status: string; detail: string }
  }
  metrics: {
    total_requests: number
    average_response_ms: number
    max_response_ms: number
    server_errors: number
    client_errors: number
    error_rate_percent: number
    uptime_seconds: number
    traffic_buckets: Array<{ label: string; requests: number; errors: number }>
  }
}

export async function getSystemMonitoring(): Promise<SystemMonitoring> {
  const response = await api.get<SystemMonitoring>('/api/v1/admin/system')
  return response.data
}

export type AdminUser = {
  id: number
  full_name: string
  email: string
  role: string
  is_active: boolean
  worker_approved: boolean | null
  is_doctor: boolean | null
  approval_status: string | null
  specialization: string | null
  created_at: string
}

export async function listAdminUsers(search?: string, role?: string): Promise<AdminUser[]> {
  const response = await api.get<AdminUser[]>('/api/v1/admin/users', { params: { search: search || undefined, role: role || undefined } })
  return response.data
}

export async function updateUserStatus(id: number, isActive: boolean): Promise<{ id: number; is_active: boolean }> {
  const response = await api.patch(`/api/v1/admin/users/${id}/status`, undefined, { params: { is_active: isActive } })
  return response.data
}

export async function approveWorker(id: number): Promise<void> {
  await api.post(`/api/v1/admin/healthcare-workers/${id}/approve`)
}

export async function rejectWorker(id: number, reason?: string): Promise<void> {
  await api.post(`/api/v1/admin/healthcare-workers/${id}/reject`, undefined, { params: reason ? { reason } : undefined })
}

export async function assignPatientToWorker(patientId: number, workerId: number): Promise<void> {
  await api.post(`/api/v1/admin/patient-access/${patientId}/workers/${workerId}`)
}

export async function listAssignments(): Promise<Array<{ id: number; patient_id: number; patient_name: string; worker_id: number; worker_name: string }>> {
  const response = await api.get('/api/v1/admin/assignments')
  return response.data
}

export async function listAdminContent(): Promise<HealthContent[]> {
  const response = await api.get<HealthContent[]>('/api/v1/admin/content')
  return response.data
}

export async function createHealthContent(payload: Record<string, unknown>): Promise<HealthContent> {
  const response = await api.post<HealthContent>('/api/v1/content', payload)
  return response.data
}

export async function deleteHealthContent(id: number): Promise<void> {
  await api.delete(`/api/v1/admin/content/${id}`)
}

export async function listAuditLogs(): Promise<Array<{ id: number; actor_id: number | null; action: string; entity_type: string; entity_id: number | null; details: string | null; created_at: string }>> {
  const response = await api.get('/api/v1/admin/audit-logs')
  return response.data
}

export async function listAdminFacilities() {
  const response = await api.get('/api/v1/admin/facilities')
  return response.data as Array<{ id: number; name: string; facility_type: string; region: string | null; address: string; phone_number: string | null }>
}

export async function createAdminFacility(payload: Record<string, unknown>) {
  const response = await api.post('/api/v1/admin/facilities', payload)
  return response.data
}

export async function deleteAdminFacility(id: number): Promise<void> {
  await api.delete(`/api/v1/admin/facilities/${id}`)
}
