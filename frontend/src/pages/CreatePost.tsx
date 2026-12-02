import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { communityApi } from '../api'
import { useAuth } from '../auth'

const CATEGORIES = [
  'blood_donation', 'general_donations', 'medical_assistance', 'organ_donation_education',
  'healthcare_awareness', 'patient_support', 'volunteer_activities', 'hospital_announcements', 'ai_health_education',
]

export default function CreatePost() {
  const { user, loading: authLoading } = useAuth()
  const navigate = useNavigate()
  const [title, setTitle] = useState('')
  const [body, setBody] = useState('')
  const [category, setCategory] = useState(CATEGORIES[0])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const post = await communityApi.createPost({ title, body, category })
      navigate(`/community/${post.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create post')
    } finally {
      setBusy(false)
    }
  }

  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">Please <a href="/login">log in</a> to create a post.</p>

  return (
    <div className="max-w-lg mx-auto">
      <h1 className="page-title mb-4">Create a Post</h1>
      <p className="alert alert-info mb-3">Posts that make medical claims (doctor, cure, guarantee, treatment) are automatically held for review.</p>
      <form onSubmit={submit} className="card flex flex-col gap-3">
        {error && <div className="alert alert-error">{error}</div>}
        <div><label className="label">Title</label><input className="input" required value={title} onChange={(e) => setTitle(e.target.value)} /></div>
        <div><label className="label">Category</label>
          <select className="input" value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORIES.map((c) => <option key={c} value={c}>{c.replace(/_/g, ' ')}</option>)}
          </select>
        </div>
        <div><label className="label">Body</label><textarea className="input" rows={6} required value={body} onChange={(e) => setBody(e.target.value)} /></div>
        <button className="btn btn-primary" disabled={busy}>{busy ? 'Posting…' : 'Publish post'}</button>
      </form>
    </div>
  )
}
