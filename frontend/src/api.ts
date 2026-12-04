// LifeLink AI API client — same origin, API under /api, token in localStorage.
import { LANG_STORAGE_KEY } from './i18n'

const TOKEN_KEY = 'lifelink_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}
export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

// Requests time out after 10 seconds and turn into a retryable error instead
// of a skeleton that never resolves (see LoadError). Callers show the error
// message and a "Try again" button.
const REQUEST_TIMEOUT_MS = 10_000

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { ...(options.headers as Record<string, string> || {}) }
  const token = getToken()
  if (token) headers['Authorization'] = `Bearer ${token}`
  if (options.body && !(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS)
  let res: Response
  try {
    res = await fetch(path, { ...options, headers, signal: controller.signal })
  } catch (err) {
    clearTimeout(timer)
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new Error('Request timed out. Check your connection and try again.')
    }
    throw err
  }
  clearTimeout(timer)
  if (!res.ok) {
    let msg = `Request failed (${res.status})`
    try {
      const data = await res.json()
      if (data && data.detail) msg = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)
    } catch {
      // keep default message
    }
    const err = new Error(msg) as Error & { status?: number }
    err.status = res.status
    throw err
  }
  if (res.status === 204) return undefined as unknown as T
  const text = await res.text()
  return text ? (JSON.parse(text) as T) : (undefined as unknown as T)
}

export const get = <T,>(path: string) => request<T>(path)
export const post = <T,>(path: string, body?: unknown) =>
  request<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) })
export const put = <T,>(path: string, body?: unknown) =>
  request<T>(path, { method: 'PUT', body: body === undefined ? undefined : JSON.stringify(body) })
export const del = <T,>(path: string) => request<T>(path, { method: 'DELETE' })

// ---------- Types ----------
export interface User {
  id: number
  name: string
  email: string
  role: string
  city?: string | null
  phone?: string | null
  is_admin?: boolean
  is_verified?: boolean
  is_active?: boolean
  created_at?: string
}
export interface AuthResponse { access_token: string; token_type: string; user: User }

export interface BloodDonor {
  id?: number
  user_id?: number
  full_name?: string
  name?: string
  blood_group: string
  city: string
  lat?: number | null
  lng?: number | null
  availability_status?: string
  distance_km?: number | null
  last_donation_date?: string | null
  available_from?: string | null
  consent_to_requests?: boolean
  is_demo?: boolean
  // Phase 3 — lifetime donation count + thank-you badges (public row).
  donation_count?: number
  badges?: string[]
}
export interface BloodRequest {
  id: number
  requester_id?: number
  patient_ref?: string
  blood_group: string
  units: number
  hospital_id?: number | null
  hospital_name?: string
  department?: string
  city: string
  lat?: number | null
  lng?: number | null
  required_at?: string
  urgency: string
  contact_person?: string
  contact_phone?: string
  status: string
  expires_at?: string | null
  reminder_sent_at?: string | null
  created_at?: string
  is_demo?: boolean
  responses?: BloodResponse[]
}
export interface BloodResponse { id: number; request_id: number; donor_id: number; donor_name?: string; status: string; notes?: string; responded_at?: string }
export interface StatusHistoryItem { id?: number; old_status?: string; new_status: string; changed_by?: number; changed_at?: string }

// ---------- Phase 1: trust + blood loop ----------
export interface TrustReport {
  id: number
  reporter_id?: number | null
  reporter_name?: string | null
  target_type: string
  target_id: number
  target_label?: string | null
  reason: string
  details?: string | null
  status: string
  created_at?: string
}
export interface VerificationRequestRow {
  id: number
  user_id: number
  user_name?: string | null
  kind: string
  subject_id?: number | null
  subject_label?: string | null
  document_url?: string | null
  note?: string | null
  status: string
  review_note?: string | null
  created_at?: string
}
export interface NotificationPreferences {
  user_id: number
  blood_requests: boolean
  donor_invitations: boolean
  verification_updates: boolean
  community: boolean
  reminders: boolean
  // Phase 3 — web push (browser notifications for reminders).
  web_push?: boolean
}
export interface EmergencyContact {
  id: number
  user_id: number
  name: string
  phone: string
  relation?: string | null
  is_whatsapp: boolean
}
export interface EmergencyProfile {
  user_id: number
  full_name?: string | null
  blood_group?: string | null
  allergies?: string | null
  medications?: string | null
  preferred_hospital?: string | null
  notes?: string | null
  consent_given: boolean
  consent_at?: string | null
}

export interface Hospital {
  id: number
  name: string
  slug?: string
  is_verified?: boolean
  verification_status?: string
  address?: string
  city: string
  lat?: number | null
  lng?: number | null
  phone?: string
  emergency_phone?: string | null
  departments?: string[] | { name: string; description?: string }[]
  services?: string[]
  has_blood_bank?: boolean
  wheelchair_accessible?: boolean
  hours?: string
  last_updated_at?: string
  is_demo?: boolean
}
export interface InventoryItem {
  id?: number
  blood_group?: string
  item_name?: string
  category?: string
  units_available?: number
  quantity?: number
  status: string
  verified_at?: string | null
  updated_at?: string
}
export interface EmergencyRequest {
  id: number
  emergency_type: string
  patient_location?: string
  hospital_name?: string
  blood_group?: string | null
  units?: number | null
  supply_needed?: string
  contact_person?: string
  urgency?: string
  status: string
  instructions?: string
  created_at?: string
  is_demo?: boolean
}

export interface CommunityPost {
  id: number
  author_id?: number
  author_name?: string
  author_is_verified?: boolean
  category: string
  title: string
  body: string
  image_url?: string | null
  status?: string
  is_verified_campaign?: boolean
  likes_count?: number
  comments_count?: number
  shares_count?: number
  created_at?: string
  is_demo?: boolean
  community_id?: number | null
  community_name?: string | null
  community_kind?: string | null
  group_id?: number | null
  group_name?: string | null
}
export interface Community {
  id: number
  name: string
  slug: string
  kind: string
  city?: string | null
  description?: string | null
  member_count?: number
  group_count?: number
  is_member?: boolean
  is_demo?: boolean
}
export interface CommunityGroup {
  id: number
  community_id: number
  community_name?: string | null
  name: string
  description?: string | null
  member_count?: number
  is_member?: boolean
  is_demo?: boolean
}
export interface CommunityDetail extends Community {
  groups?: CommunityGroup[]
  is_member?: boolean
}
export interface CommunityComment { id: number; post_id: number; author_id?: number; author_name?: string; parent_id?: number | null; body: string; created_at?: string }
export interface Campaign {
  id: number
  org_id?: number
  org_name?: string
  title: string
  description?: string
  category?: string
  city?: string
  start_date?: string
  end_date?: string
  volunteers_needed?: number
  status?: string
  created_at?: string
  is_demo?: boolean
}
export interface Conversation { id: number; participants?: { id: number; name: string }[]; last_message?: string; updated_at?: string; context_type?: string }
export interface ChatMessage { id: number; conversation_id: number; sender_id: number; sender_name?: string; body: string; attachment_url?: string | null; is_read?: boolean; created_at?: string }

export interface Screener { id: string; name: string; description?: string; questions_count?: number; disclaimer?: string; questions?: Question[] }
export interface Question { id: string; text: string; type: 'yes_no' | 'scale' | 'choice'; options?: string[]; weight?: number }
export interface ScreenResult { band: 'low' | 'moderate' | 'high' | string; result_text: string; recommendations?: string[]; disclaimer: string; doctor_review_available?: boolean; screening_id?: number; id?: number }
export interface Screening { id: number; screener_id: string; result_band?: string; result_text?: string; doctor_review_requested?: boolean; doctor_review_status?: string; created_at?: string }

export interface MarketplaceItem {
  id: number
  donor_id?: number
  donor_name?: string
  title: string
  category: string
  description?: string
  condition?: string
  city?: string
  lat?: number | null
  lng?: number | null
  status: string
  image_url?: string | null
  created_at?: string
  is_demo?: boolean
}
export interface MarketplaceRequestItem { id: number; item_id: number; item_title?: string; requester_id?: number; requester_name?: string; message?: string; status: string; handover_status?: string; handover_at?: string | null }

export interface OrganConsent { consent_status: string; donation_intent?: string | null; consent_recorded_at?: string; referred_institution?: string | null; notes?: string }

// ---------- Phase 2: healthcare ecosystem ----------
export interface Doctor {
  id: number
  name: string
  specialty: string
  qualifications?: string | null
  hospital_id?: number | null
  hospital_name?: string | null
  city: string
  phone?: string | null
  days?: string | null
  hours?: string | null
  is_verified?: boolean
  is_demo?: boolean
}
export interface Appointment {
  id: number
  doctor_id: number
  doctor_name?: string | null
  doctor_specialty?: string | null
  hospital_name?: string | null
  user_id: number
  user_name?: string | null
  preferred_date?: string | null
  preferred_time?: string | null
  reason?: string | null
  status: string
  note?: string | null
  created_at?: string
}
export interface Pharmacy {
  id: number
  name: string
  city: string
  address?: string | null
  phone?: string | null
  hours?: string | null
  is_24h?: boolean
  services?: string[]
  is_verified?: boolean
  is_demo?: boolean
}
export interface MedicineInfo {
  id: number
  name: string
  category?: string | null
  use_text: string
  important_notes?: string | null
  is_demo?: boolean
}
export interface Lab {
  id: number
  name: string
  city: string
  address?: string | null
  phone?: string | null
  hours?: string | null
  home_sampling?: boolean
  tests?: string[]
  is_verified?: boolean
  is_demo?: boolean
}
export interface AmbulanceProvider {
  id: number
  name: string
  city: string
  phone: string
  areas?: string[]
  provider_type: string
  is_verified?: boolean
  is_demo?: boolean
}
export interface VitalReading {
  id: number
  user_id: number
  member_id?: number | null
  member_name?: string | null
  kind: string
  systolic?: number | null
  diastolic?: number | null
  value?: number | null
  unit?: string | null
  recorded_at?: string | null
  notes?: string | null
  created_at?: string
}
export interface HealthReminder {
  id: number
  user_id: number
  member_id?: number | null
  member_name?: string | null
  kind: string
  title: string
  remind_at: string
  repeat: string
  is_done?: boolean
  created_at?: string
}
export interface FamilyMember {
  id: number
  user_id: number
  name: string
  relation?: string | null
  birth_year?: number | null
  blood_group?: string | null
  notes?: string | null
  consent_given?: boolean
  consent_at?: string | null
  created_at?: string
}
export interface EducationArticle {
  id: number
  title: string
  category: string
  summary?: string | null
  body?: string | null
  language: string
  reviewed?: boolean
  is_demo?: boolean
  created_at?: string
}
export interface HelpRequest {
  id: number
  user_id: number
  user_name?: string | null
  title: string
  kind: string
  city?: string | null
  details?: string | null
  status: string
  is_demo?: boolean
  created_at?: string
}
export interface Caregiver {
  id: number
  user_id: number
  name: string
  city: string
  skills?: string[]
  availability?: string | null
  is_verified?: boolean
  is_demo?: boolean
  created_at?: string
}
export interface CampaignRegistration {
  id: number
  user_id: number
  user_name?: string | null
  status: string
  created_at?: string
}
export interface Institution { id?: number; name: string; city?: string; contact?: string; note?: string; is_demo?: boolean }
export interface OrganInfoSource { label: string; url: string }
export interface OrganCentre {
  name: string
  city: string
  organs: string[]
  note: string
  sources: OrganInfoSource[]
}
export interface OrganInfo {
  checked_on: string
  disclaimer: string
  law: { title: string; summary: string; points: string[]; sources: OrganInfoSource[] }
  centres: OrganCentre[]
  abroad: {
    summary: string
    organs: { organ: string; status: string; destination: string; note: string }[]
    available_in_pakistan: string
    visa_note: string
    cost_note: string
    sources: OrganInfoSource[]
  }
  free_donation: { title: string; summary: string; points: string[]; sources: OrganInfoSource[] }
  deceased: { title: string; summary: string; points: string[]; sources: OrganInfoSource[] }
}
export interface AppNotification { id: number; type?: string; title: string; body?: string; link?: string | null; is_read?: boolean; created_at?: string }
export interface AdminStats { [key: string]: unknown }

// ---------- Shared formatting ----------
// ONE date formatter for every user-facing date. Never render a raw ISO
// timestamp (e.g. 2026-12-01T17:28:33.963370) to users. Dates follow the
// current UI language: ur-PK in Urdu, en-GB in English and Roman Urdu
// (Latin script, so Urdu-script month names would be unreadable there),
// ps-AF in Pashto.
// Pashto has no month names in Intl/CLDR, so toLocaleDateString('ps-AF')
// falls back to English ("Dec 14, 2026") — the campaign dates showed
// English in Pashto mode while Urdu showed localised months. Use the
// standard Pashto Gregorian month names instead (agent-written — needs a
// native-speaker check, like the other Pashto strings).
const PS_MONTHS = ['جنوري', 'فبروري', 'مارچ', 'اپریل', 'مې', 'جون', 'جولای', 'اګست', 'ستمبر', 'اکتوبر', 'نومبر', 'دسمبر']
function formatDatePashto(d: Date): string {
  return `${d.getDate()} ${PS_MONTHS[d.getMonth()]}، ${d.getFullYear()}`
}
function dateLocale(): string {
  // Read the language from localStorage, NOT from <html lang>: setLang writes
  // localStorage synchronously before React re-renders, while <html lang> is
  // only updated in an effect AFTER the render — so reading the DOM here
  // formatted dates in the PREVIOUS language for one render after every
  // language switch (dates stayed Urdu after switching back to English).
  try {
    const saved = localStorage.getItem(LANG_STORAGE_KEY)
    if (saved === 'en' || saved === 'ur-roman') return 'en-GB'
    if (saved === 'ur') return 'ur-PK'
    if (saved === 'ps') return 'ps-AF'
  } catch {
    // storage unavailable — fall through to <html lang>
  }
  const htmlLang = document.documentElement.lang
  if (htmlLang === 'ur') return 'ur-PK'
  if (htmlLang === 'ps') return 'ps-AF'
  return 'en-GB'
}
export function formatDate(value?: string | null): string {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return '—'
  if (dateLocale() === 'ps-AF') return formatDatePashto(d)
  return d.toLocaleDateString(dateLocale(), { day: 'numeric', month: 'short', year: 'numeric' })
}
export function formatDateTime(value?: string | null): string {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return '—'
  // hour12: true in BOTH languages — en-GB defaults to 24-hour ("19:27")
  // while ur-PK defaults to 12-hour ("07:27 PM"), so times looked
  // inconsistent after a language switch.
  if (dateLocale() === 'ps-AF') {
    return `${formatDatePashto(d)}، ${d.toLocaleTimeString('ps-AF', { hour: '2-digit', minute: '2-digit', hour12: true })}`
  }
  return d.toLocaleString(dateLocale(), { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: true })
}
export function plural(count: number, singular: string, pluralForm?: string): string {
  return `${count} ${count === 1 ? singular : pluralForm ?? singular + 's'}`
}

// ---------- Auth ----------
export const authApi = {
  register: (data: { name: string; email: string; password: string; role: string; city?: string; phone?: string }) =>
    post<User>('/api/auth/register', data),
  login: (data: { email: string; password: string }) => post<AuthResponse>('/api/auth/login', data),
  me: () => get<User>('/api/auth/me'),
  publicUser: (id: number) => get<User>(`/api/users/${id}`),
}

// ---------- Blood ----------
export const bloodApi = {
  registerDonor: (data: Record<string, unknown>) => post<BloodDonor>('/api/blood/donors', data),
  myProfile: () => get<BloodDonor>('/api/blood/donors/me'),
  setAvailability: (data: { availability_status: string; last_donation_date?: string | null }) =>
    post<BloodDonor>('/api/blood/donors/availability', data),
  logDonation: (data: { donation_date?: string | null }) =>
    post<BloodDonor>('/api/blood/donors/log-donation', data),
  listDonors: (params: Record<string, string>) => {
    const q = new URLSearchParams(params).toString()
    return get<BloodDonor[]>(`/api/blood/donors${q ? `?${q}` : ''}`)
  },
  createRequest: (data: Record<string, unknown>) => post<BloodRequest>('/api/blood/requests', data),
  listRequests: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<BloodRequest[]>(`/api/blood/requests${q ? `?${q}` : ''}`)
  },
  getRequest: (id: number | string) => get<BloodRequest>(`/api/blood/requests/${id}`),
  respond: (id: number | string, data: { status: string; notes?: string }) =>
    post<BloodResponse>(`/api/blood/requests/${id}/respond`, data),
  close: (id: number | string, data: { status: string }) =>
    post<BloodRequest>(`/api/blood/requests/${id}/close`, data),
  confirmStillNeeded: (id: number | string) =>
    post<BloodRequest>(`/api/blood/requests/${id}/confirm-still-needed`, {}),
  listResponses: (id: number | string) => get<BloodResponse[]>(`/api/blood/requests/${id}/responses`),
  history: (id: number | string) => get<StatusHistoryItem[]>(`/api/blood/requests/${id}/history`),
}

// ---------- Trust (Phase 1): reports + verification requests ----------
export const trustApi = {
  submitReport: (data: { target_type: string; target_id: number; reason: string; details?: string }) =>
    post<TrustReport>('/api/trust/reports', data),
  myReports: () => get<TrustReport[]>('/api/trust/reports/mine'),
  submitVerification: (data: { kind: string; subject_id?: number | null; document_url?: string | null; note?: string }) =>
    post<VerificationRequestRow>('/api/trust/verification-requests', data),
  myVerificationRequests: () => get<VerificationRequestRow[]>('/api/trust/verification-requests/mine'),
}

// ---------- Hospitals ----------
export const hospitalApi = {
  list: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<Hospital[]>(`/api/hospitals${q ? `?${q}` : ''}`)
  },
  get: (id: number | string) => get<Hospital>(`/api/hospitals/${id}`),
  create: (data: Record<string, unknown>) => post<Hospital>('/api/hospitals', data),
  update: (id: number | string, data: Record<string, unknown>) => put<Hospital>(`/api/hospitals/${id}`, data),
  verify: (id: number | string) => post<Hospital>(`/api/hospitals/${id}/verify`, {}),
  inventory: (id: number | string) => get<{ blood?: InventoryItem[]; supplies?: InventoryItem[] } | InventoryItem[]>(`/api/hospitals/${id}/inventory`),
  updateInventory: (id: number | string, data: Record<string, unknown>) =>
    put<unknown>(`/api/hospitals/${id}/inventory`, data),
  staff: (id: number | string) => get<{ id: number; user_id: number; user_name?: string | null; role_in_hospital?: string | null; is_authorized?: boolean }[]>(`/api/hospitals/${id}/staff`),
  addStaff: (id: number | string, data: Record<string, unknown>) => post<unknown>(`/api/hospitals/${id}/staff`, data),
  requests: (id: number | string) => get<BloodRequest[]>(`/api/hospitals/${id}/requests`),
}

// ---------- Emergency ----------
export const emergencyApi = {
  create: (data: Record<string, unknown>) => post<EmergencyRequest>('/api/emergency', data),
  list: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<EmergencyRequest[]>(`/api/emergency${q ? `?${q}` : ''}`)
  },
  get: (id: number | string) => get<EmergencyRequest>(`/api/emergency/${id}`),
  setStatus: (id: number | string, data: { status: string }) => put<EmergencyRequest>(`/api/emergency/${id}/status`, data),
  // Phase 1: the user's own emergency contacts (max 3) + saved profile.
  listContacts: () => get<EmergencyContact[]>('/api/emergency-contacts'),
  addContact: (data: { name: string; phone: string; relation?: string; is_whatsapp?: boolean }) =>
    post<EmergencyContact>('/api/emergency-contacts', data),
  updateContact: (id: number | string, data: { name?: string; phone?: string; relation?: string; is_whatsapp?: boolean }) =>
    put<EmergencyContact>(`/api/emergency-contacts/${id}`, data),
  deleteContact: (id: number | string) => del<void>(`/api/emergency-contacts/${id}`),
  getProfile: () => get<EmergencyProfile>('/api/emergency-profile'),
  saveProfile: (data: Record<string, unknown>) => put<EmergencyProfile>('/api/emergency-profile', data),
}

// ---------- Community ----------
export const communityApi = {
  listPosts: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<CommunityPost[]>(`/api/community/posts${q ? `?${q}` : ''}`)
  },
  createPost: (data: Record<string, unknown>) => post<CommunityPost>('/api/community/posts', data),
  getPost: (id: number | string) => get<CommunityPost & { comments?: CommunityComment[] }>(`/api/community/posts/${id}`),
  like: (id: number | string) => post<unknown>(`/api/community/posts/${id}/like`, {}),
  comment: (id: number | string, data: { body: string; parent_id?: number }) =>
    post<CommunityComment>(`/api/community/posts/${id}/comment`, data),
  share: (id: number | string) => post<unknown>(`/api/community/posts/${id}/share`, {}),
  save: (id: number | string) => post<unknown>(`/api/community/posts/${id}/save`, {}),
  report: (id: number | string, data: { reason: string; details?: string }) =>
    post<unknown>(`/api/community/posts/${id}/report`, data),
  followAuthor: (id: number | string) => post<unknown>(`/api/community/posts/${id}/follow-author`, {}),
  listCampaigns: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<Campaign[]>(`/api/community/campaigns${q ? `?${q}` : ''}`)
  },
  createCampaign: (data: Record<string, unknown>) => post<Campaign>('/api/community/campaigns', data),
  getCampaign: (id: number | string) => get<Campaign>(`/api/community/campaigns/${id}`),
  registerCampaign: (id: number | string) => post<unknown>(`/api/community/campaigns/${id}/register`, {}),
  // Phase 2: cancel an RSVP + organiser dashboard.
  unregisterCampaign: (id: number | string) => post<unknown>(`/api/community/campaigns/${id}/unregister`, {}),
  myCampaignRegistration: (id: number | string) =>
    get<{ registered: boolean; status: string | null; campaign_id: number }>(`/api/community/campaigns/${id}/my-registration`),
  campaignRegistrations: (id: number | string) =>
    get<CampaignRegistration[]>(`/api/community/campaigns/${id}/registrations`),
  confirmRegistration: (campaignId: number | string, regId: number | string) =>
    post<unknown>(`/api/community/campaigns/${campaignId}/registrations/${regId}/confirm`, {}),
  closeCampaign: (id: number | string) => post<Campaign>(`/api/community/campaigns/${id}/close`, {}),
  trending: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<CommunityPost[]>(`/api/community/trending${q ? `?${q}` : ''}`)
  },
  communities: () => get<Community[]>('/api/community/communities'),
  createCommunity: (data: { name: string; kind: string; city?: string; description?: string }) =>
    post<Community>('/api/community/communities', data),
  getCommunity: (id: number | string) => get<CommunityDetail>(`/api/community/communities/${id}`),
  joinCommunity: (id: number | string) => post<unknown>(`/api/community/communities/${id}/join`, {}),
  leaveCommunity: (id: number | string) => post<unknown>(`/api/community/communities/${id}/leave`, {}),
  groups: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<CommunityGroup[]>(`/api/community/groups${q ? `?${q}` : ''}`)
  },
  createGroup: (data: { community_id: number; name: string; description?: string }) =>
    post<CommunityGroup>('/api/community/groups', data),
  getGroup: (id: number | string) => get<CommunityGroup>(`/api/community/groups/${id}`),
  joinGroup: (id: number | string) => post<unknown>(`/api/community/groups/${id}/join`, {}),
  leaveGroup: (id: number | string) => post<unknown>(`/api/community/groups/${id}/leave`, {}),
}

// ---------- Chat ----------
export const chatApi = {
  conversations: () => get<Conversation[]>('/api/chat/conversations'),
  createConversation: (data: { participant_id: number; context_type?: string; context_id?: number }) =>
    post<Conversation>('/api/chat/conversations', data),
  messages: (id: number | string) => get<ChatMessage[]>(`/api/chat/conversations/${id}/messages`),
  sendMessage: (id: number | string, data: { body: string; attachment_url?: string }) =>
    post<ChatMessage>(`/api/chat/conversations/${id}/messages`, data),
  markRead: (id: number | string) => post<unknown>(`/api/chat/conversations/${id}/read`, {}),
  report: (id: number | string) => post<unknown>(`/api/chat/conversations/${id}/report`, {}),
  block: (id: number | string) => post<unknown>(`/api/chat/conversations/${id}/block`, {}),
}

// ---------- Matching ----------
export const matchingApi = {
  items: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<unknown[]>(`/api/match/items${q ? `?${q}` : ''}`)
  },
  blood: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<unknown[]>(`/api/match/blood${q ? `?${q}` : ''}`)
  },
  hospitals: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<unknown[]>(`/api/match/hospitals${q ? `?${q}` : ''}`)
  },
  organ: () => get<{ institutions?: Institution[]; info?: string } | Institution[]>('/api/match/organ'),
}

// ---------- Admin ----------
export const adminApi = {
  verifications: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<unknown[]>(`/api/admin/verifications${q ? `?${q}` : ''}`)
  },
  approveVerification: (kind: string, id: number | string) =>
    post<unknown>(`/api/admin/verifications/${kind}/${id}/approve`, {}),
  rejectVerification: (kind: string, id: number | string) =>
    post<unknown>(`/api/admin/verifications/${kind}/${id}/reject`, {}),
  reports: () => get<unknown[]>('/api/admin/reports'),
  resolveReport: (id: number | string, data: { action: string; notes?: string }) =>
    post<unknown>(`/api/admin/reports/${id}/resolve`, data),
  users: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<User[]>(`/api/admin/users${q ? `?${q}` : ''}`)
  },
  suspendUser: (id: number | string) => post<unknown>(`/api/admin/users/${id}/suspend`, {}),
  unsuspendUser: (id: number | string) => post<unknown>(`/api/admin/users/${id}/unsuspend`, {}),
  auditLog: () => get<unknown[]>('/api/admin/audit-log'),
  inventoryMonitor: () => get<unknown[]>('/api/admin/inventory-monitor'),
  stats: () => get<AdminStats>('/api/admin/stats'),
  // Phase 1: trust reports + verification request queues.
  trustReports: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<TrustReport[]>(`/api/admin/trust-reports${q ? `?${q}` : ''}`)
  },
  resolveTrustReport: (id: number | string, data: { action: string; notes?: string }) =>
    post<unknown>(`/api/admin/trust-reports/${id}/resolve`, data),
  verificationRequests: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<VerificationRequestRow[]>(`/api/admin/verification-requests${q ? `?${q}` : ''}`)
  },
  decideVerificationRequest: (id: number | string, data: { decision: string; review_note?: string }) =>
    post<unknown>(`/api/admin/verification-requests/${id}/decision`, data),
}

// ---------- Disease prediction ----------
export interface DiseaseFeatureOption { value: number | string; label: string }
export interface DiseaseFeature {
  key: string
  label: string
  input_type: 'number' | 'yes_no' | 'choice'
  unit?: string | null
  min?: number | null
  max?: number | null
  options?: DiseaseFeatureOption[]
  default?: number | string | null
}
export interface DiseaseModel {
  disease_id: string
  name: string
  description: string
  type: 'ml' | 'rule_based' | 'symptom_model'
  test_accuracy: number | null
  balanced_accuracy: number | null
  dataset_source: string | null
  features: DiseaseFeature[] | null
  screener_id: string | null
  symptoms?: string[] | null
  notes?: string | null
}
export interface DiseaseTopFeature { key: string; label: string; value: number; contribution: number }
export interface DiseasePredictResult {
  disease_id: string
  name: string
  probability: number
  predicted_class: string
  risk_band: 'low' | 'moderate' | 'high'
  top_features: DiseaseTopFeature[]
  test_accuracy: number | null
  balanced_accuracy: number | null
  dataset_source: string | null
  disclaimer: string
}
export interface SymptomRanked { disease: string; probability: number }
export interface SymptomPredictResult {
  symptoms_used: string[]
  ranked: SymptomRanked[]
  test_accuracy: number | null
  balanced_accuracy: number | null
  dataset_source: string | null
  model_type: string | null
  disclaimer: string
  data_note: string | null
}
export const diseaseApi = {
  models: () => get<DiseaseModel[]>('/api/disease-predict/models'),
  predict: (diseaseId: string, inputs: Record<string, unknown>) =>
    post<DiseasePredictResult>(`/api/disease-predict/${diseaseId}`, { inputs }),
  predictSymptoms: (symptoms: string[]) =>
    post<SymptomPredictResult>('/api/disease-predict/symptoms', { symptoms }),
}

// ---------- Health Lab ----------
export const healthLabApi = {
  screeners: () => get<Screener[]>('/api/health-lab/screeners'),
  screener: (id: string) => get<Screener>(`/api/health-lab/screeners/${id}`),
  screen: (id: string, answers: Record<string, unknown>) =>
    post<ScreenResult>(`/api/health-lab/screen/${id}`, { answers }),
  requestReview: (id: number | string) => post<unknown>(`/api/health-lab/screenings/${id}/request-review`, {}),
  myScreenings: () => get<Screening[]>('/api/health-lab/my-screenings'),
}

// ---------- Marketplace ----------
export const marketplaceApi = {
  items: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<MarketplaceItem[]>(`/api/marketplace/items${q ? `?${q}` : ''}`)
  },
  createItem: (data: Record<string, unknown>) => post<MarketplaceItem>('/api/marketplace/items', data),
  getItem: (id: number | string) => get<MarketplaceItem>(`/api/marketplace/items/${id}`),
  requestItem: (id: number | string, data: { message?: string }) =>
    post<MarketplaceRequestItem>(`/api/marketplace/items/${id}/request`, data),
  acceptRequest: (id: number | string) => post<MarketplaceRequestItem>(`/api/marketplace/requests/${id}/accept`, {}),
  declineRequest: (id: number | string) => post<MarketplaceRequestItem>(`/api/marketplace/requests/${id}/decline`, {}),
  completeRequest: (id: number | string) => post<MarketplaceRequestItem>(`/api/marketplace/requests/${id}/complete`, {}),
  // Phase 2 safeguard: donor marks an item as given away directly.
  markGiven: (id: number | string) => post<MarketplaceItem>(`/api/marketplace/items/${id}/mark-given`, {}),
  myRequests: () => get<MarketplaceRequestItem[]>('/api/marketplace/my-requests'),
}

// ---------- Organ ----------
export const organApi = {
  registerInterest: (data: { consent_status: string; donation_intent?: string; institution?: string; notes?: string }) =>
    post<OrganConsent>('/api/organ/register-interest', data),
  myConsent: () => get<OrganConsent>('/api/organ/my-consent'),
  withdraw: () => post<OrganConsent>('/api/organ/withdraw-consent', {}),
  institutions: () => get<{ institutions: Institution[]; note?: string }>('/api/organ/institutions'),
  info: () => get<OrganInfo>('/api/organ/info'),
}

// ---------- Phase 2: healthcare ecosystem ----------
export const ecoApi = {
  // Doctors + appointments
  doctors: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<Doctor[]>(`/api/eco/doctors${q ? `?${q}` : ''}`)
  },
  getDoctor: (id: number | string) => get<Doctor>(`/api/eco/doctors/${id}`),
  requestAppointment: (data: { doctor_id: number; preferred_date?: string; preferred_time?: string; reason?: string }) =>
    post<Appointment>('/api/eco/appointments', data),
  myAppointments: () => get<Appointment[]>('/api/eco/appointments/mine'),
  cancelAppointment: (id: number | string) => post<Appointment>(`/api/eco/appointments/${id}/cancel`, {}),
  decideAppointment: (id: number | string, data: { decision: string; note?: string }) =>
    post<Appointment>(`/api/eco/appointments/${id}/decide`, data),
  // Directories
  pharmacies: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<Pharmacy[]>(`/api/eco/pharmacies${q ? `?${q}` : ''}`)
  },
  medicines: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<MedicineInfo[]>(`/api/eco/medicines${q ? `?${q}` : ''}`)
  },
  labs: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<Lab[]>(`/api/eco/labs${q ? `?${q}` : ''}`)
  },
  ambulance: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<AmbulanceProvider[]>(`/api/eco/ambulance${q ? `?${q}` : ''}`)
  },
  // Vitals + reminders
  vitals: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<VitalReading[]>(`/api/eco/vitals${q ? `?${q}` : ''}`)
  },
  addVital: (data: Record<string, unknown>) => post<VitalReading>('/api/eco/vitals', data),
  deleteVital: (id: number | string) => del<void>(`/api/eco/vitals/${id}`),
  reminders: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<HealthReminder[]>(`/api/eco/reminders${q ? `?${q}` : ''}`)
  },
  addReminder: (data: Record<string, unknown>) => post<HealthReminder>('/api/eco/reminders', data),
  doneReminder: (id: number | string) => post<HealthReminder>(`/api/eco/reminders/${id}/done`, {}),
  deleteReminder: (id: number | string) => del<void>(`/api/eco/reminders/${id}`),
  // Family
  family: () => get<FamilyMember[]>('/api/eco/family'),
  addFamilyMember: (data: Record<string, unknown>) => post<FamilyMember>('/api/eco/family', data),
  updateFamilyMember: (id: number | string, data: Record<string, unknown>) =>
    put<FamilyMember>(`/api/eco/family/${id}`, data),
  deleteFamilyMember: (id: number | string) => del<void>(`/api/eco/family/${id}`),
  // Education
  education: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<EducationArticle[]>(`/api/eco/education${q ? `?${q}` : ''}`)
  },
  getArticle: (id: number | string) => get<EducationArticle>(`/api/eco/education/${id}`),
  // Help requests
  helpRequests: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<HelpRequest[]>(`/api/eco/help-requests${q ? `?${q}` : ''}`)
  },
  createHelpRequest: (data: Record<string, unknown>) => post<HelpRequest>('/api/eco/help-requests', data),
  fulfillHelpRequest: (id: number | string) => post<HelpRequest>(`/api/eco/help-requests/${id}/fulfill`, {}),
  cancelHelpRequest: (id: number | string) => post<HelpRequest>(`/api/eco/help-requests/${id}/cancel`, {}),
  // Caregivers
  caregivers: (params: Record<string, string> = {}) => {
    const q = new URLSearchParams(params).toString()
    return get<Caregiver[]>(`/api/eco/caregivers${q ? `?${q}` : ''}`)
  },
  createCaregiver: (data: Record<string, unknown>) => post<Caregiver>('/api/eco/caregivers', data),
  deleteCaregiver: (id: number | string) => del<void>(`/api/eco/caregivers/${id}`),
}

// ---------- Upload / notifications / health ----------
export const uploadApi = {
  upload: async (file: File): Promise<{ url: string }> => {
    const form = new FormData()
    form.append('file', file)
    return request<{ url: string }>('/api/upload', { method: 'POST', body: form })
  },
}
export const notificationApi = {
  list: () => get<AppNotification[]>('/api/notifications'),
  markRead: (id: number | string) => post<unknown>(`/api/notifications/${id}/read`, {}),
  markAllRead: () => post<unknown>('/api/notifications/read-all', {}),
  // Phase 1: notification preferences.
  getPreferences: () => get<NotificationPreferences>('/api/notifications/preferences'),
  updatePreferences: (data: Partial<NotificationPreferences>) =>
    put<NotificationPreferences>('/api/notifications/preferences', data),
}
export const healthApi = {
  check: () => get<{ ok: boolean; version?: string; db?: string }>('/api/health'),
}

// ---------- Phase 3: intelligence ----------
// Assistant answers are rule-based (no LLM): navigation + general info
// only, red-flag escalation, and a refusal for anything clinical.
export interface AssistantAnswer {
  answer: string
  intent: string
  lang: string
  red_flag: boolean
  links: { label: string; to: string }[]
}
export interface AssistantMessage {
  id: number
  role: string
  body: string
  intent?: string | null
  red_flag?: boolean
  lang?: string | null
  created_at?: string | null
}
export interface TimelineItem {
  kind: string
  date?: string | null
  title: string
  detail?: string | null
  status?: string | null
  link?: string | null
  member_name?: string | null
}
export interface Analytics {
  requests_by_city: { city: string; total: number; fulfilled: number }[]
  fulfilment: { total: number; fulfilled: number; median_hours?: number | null; measured: number }
  monthly: { month: string; requests: number; fulfilled: number }[]
  donors_by_group: { blood_group: string; count: number }[]
  appointments_by_status: { status: string; count: number }[]
  reminders_due: number
  push: { subscriptions: number; users_with_push: number; web_push_enabled: number }
}
export interface PushStatus {
  vapid_configured: boolean
  public_key?: string | null
  subscribed: boolean
  subscriptions: number
}
export interface DonorBadges {
  donation_count: number
  badges: string[]
  eligible: boolean
  available_from?: string | null
}
export const intelApi = {
  askAssistant: (message: string, lang?: string) =>
    post<AssistantAnswer>('/api/intel/assistant/ask', { message, lang }),
  assistantHistory: () => get<AssistantMessage[]>('/api/intel/assistant/history'),
  timeline: (memberId?: number) =>
    get<TimelineItem[]>(`/api/intel/timeline${memberId ? `?member_id=${memberId}` : ''}`),
  analytics: () => get<Analytics>('/api/intel/admin/analytics'),
  pushStatus: () => get<PushStatus>('/api/intel/push/status'),
  pushSubscribe: (data: { endpoint: string; p256dh: string; auth: string }) =>
    post<PushStatus>('/api/intel/push/subscribe', data),
  pushUnsubscribe: (endpoint: string) => post<PushStatus>('/api/intel/push/unsubscribe', { endpoint }),
  pushTest: () => post<{ sent: number; failed: number; reason: string }>('/api/intel/push/test', {}),
  pushDispatchDue: () =>
    post<{ checked: number; sent: number; failed: number; skipped: number }>('/api/intel/push/dispatch-due', {}),
  privacyExport: () => get<Record<string, unknown>>('/api/intel/privacy/export'),
  privacyConsents: () =>
    get<{
      audit: { action: string; entity_type?: string | null; created_at?: string | null; details?: unknown }[]
      organ_consent?: { consent_status: string; donation_intent?: string | null } | null
      emergency_profile?: { consent_given: boolean } | null
    }>('/api/intel/privacy/consents'),
  privacyDelete: (password: string) =>
    post<{ ok: boolean; anonymized: boolean }>('/api/intel/privacy/delete', { password }),
  myBadges: () => get<DonorBadges>('/api/intel/donors/me/badges'),
}
