export default function Badge({ children, tone = 'gray' }: { children: React.ReactNode; tone?: 'gray' | 'red' | 'teal' | 'amber' | 'green' }) {
  const tones: Record<string, string> = {
    gray: 'bg-gray-100 text-gray-700 border-gray-300',
    red: 'bg-red-100 text-red-800 border-red-300',
    teal: 'bg-teal-100 text-teal-800 border-teal-300',
    amber: 'bg-amber-100 text-amber-800 border-amber-300',
    green: 'bg-green-100 text-green-800 border-green-300',
  }
  return (
    <span className={`inline-block text-xs font-semibold px-2 py-0.5 rounded-full border ${tones[tone]}`}>{children}</span>
  )
}

export function DemoBadge() {
  return <Badge tone="amber">DEMO</Badge>
}

export function StatusBadge({ status }: { status?: string }) {
  const s = (status || '').toLowerCase()
  const tone =
    s === 'available' || s === 'verified' || s === 'fulfilled' || s === 'completed' || s === 'active'
      ? 'green'
      : s === 'unavailable' || s === 'cancelled' || s === 'removed' || s === 'rejected' || s === 'suspended'
        ? 'red'
        : s === 'critical' || s === 'high'
          ? 'red'
          : s === 'medium' || s === 'moderate' || s === 'pending' || s === 'under_review' || s === 'unconfirmed'
            ? 'amber'
            : s === 'open' || s === 'matched' || s === 'low'
              ? 'teal'
              : 'gray'
  return <Badge tone={tone as never}>{status}</Badge>
}
