import { useLang } from '../i18n'

export default function Badge({ children, tone = 'gray' }: { children: React.ReactNode; tone?: 'gray' | 'red' | 'amber' | 'green' }) {
  const tones: Record<string, string> = {
    gray: 'bg-gray-100 text-gray-700 border-gray-200',
    red: 'bg-red-100 text-red-800 border-red-200',
    amber: 'bg-amber-100 text-amber-800 border-amber-200',
    green: 'bg-green-100 text-green-800 border-green-200',
  }
  return (
    <span className={`inline-flex items-center text-xs font-semibold px-2 py-0.5 rounded-full border ${tones[tone]}`}>{children}</span>
  )
}


// Blood-request lifecycle statuses have translations (blood.status.*);
// every other status renders as-is. The badge used to show raw English
// ("fulfilled", "matching", "contacted") inside Urdu/Pashto UI.
const BLOOD_STATUS_KEYS: Record<string, string> = {
  pending: 'blood.status.pending',
  matching: 'blood.status.matching',
  contacted: 'blood.status.contacted',
  fulfilled: 'blood.status.fulfilled',
  cancelled: 'blood.status.cancelled',
  expired: 'blood.status.expired',
  open: 'blood.status.open',
  // Donor-response statuses (timeline) and verification statuses (admin)
  // render through the same badge — they used to show raw English.
  accepted: 'blood.status.accepted',
  declined: 'blood.status.declined',
  completed: 'blood.status.completed',
  verified: 'blood.status.verified',
  rejected: 'blood.status.rejected',
  suspended: 'blood.status.suspended',
}

export function StatusBadge({ status }: { status?: string }) {
  const { t } = useLang()
  const s = (status || '').toLowerCase()
  const key = BLOOD_STATUS_KEYS[s]
  const label = key ? t(key) : status
  const tone =
    s === 'available' || s === 'verified' || s === 'fulfilled' || s === 'completed' || s === 'active' || s === 'matched'
      ? 'green'
      : s === 'unavailable' || s === 'cancelled' || s === 'removed' || s === 'rejected' || s === 'suspended' || s === 'expired'
        ? 'red'
        : s === 'critical' || s === 'high'
          ? 'red'
          : s === 'medium' || s === 'moderate' || s === 'pending' || s === 'under_review' || s === 'unconfirmed' || s === 'matching' || s === 'contacted'
            ? 'amber'
            : 'gray'
  return <Badge tone={tone as never}>{label}</Badge>
}
