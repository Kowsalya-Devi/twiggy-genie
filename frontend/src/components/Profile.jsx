import { useState } from 'react'
import { api } from '../api'
import Dialog from './Dialog'
import ProfileFields from './ProfileFields'

export default function Profile({ profile, onSaved, onClose }) {
  const [form, setForm] = useState(profile)
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    try {
      onSaved(await api.saveProfile({ ...form, budget: Number(form.budget) }))
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <Dialog title="Your profile" onClose={onClose}>
      <form onSubmit={submit} className="grid gap-4">
        <ProfileFields form={form} setForm={setForm} />
        <p className="text-sm text-muted">Diet and allergies are enforced by the server on every order, whichever assistant places it.</p>
        {error && <p role="alert" className="font-medium text-chilli">{error}</p>}
        <button className="h-12 rounded-lg bg-leaf text-lg font-semibold text-white hover:bg-leaf-dark">Save</button>
      </form>
    </Dialog>
  )
}
