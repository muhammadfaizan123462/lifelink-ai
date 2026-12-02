export default function EmptyState({ title, body, action }: { title: string; body?: string; action?: React.ReactNode }) {
  return (
    <div className="card text-center py-12 px-6">
      <div className="text-base font-semibold text-gray-900">{title}</div>
      {body && <p className="text-sm text-gray-500 mt-1.5 max-w-md mx-auto">{body}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}
