export default function EmptyState({ title, body, action }: { title: string; body?: string; action?: React.ReactNode }) {
  return (
    <div className="card text-center py-10">
      <div className="text-lg font-semibold text-gray-700">{title}</div>
      {body && <p className="text-sm text-gray-500 mt-2">{body}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}
