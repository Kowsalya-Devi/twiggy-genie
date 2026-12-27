import { useState } from 'react'
import { api } from '../api'
import Logo from './Logo'
import ProfileFields, { inputStyle } from './ProfileFields'

// One-click test users, so anyone can try the app without signing up.
const DEMOS = [
  { title: 'Vegetarian, no peanuts', city: 'Bengaluru', profile: { diet: 'veg', allergens: ['peanut'], city: 'Bengaluru', budget: 500 } },
  { title: 'Non-veg, no shellfish', city: 'Chennai', profile: { diet: 'nonveg', allergens: ['shellfish'], city: 'Chennai', budget: 800 } },
  { title: 'Jain, no gluten', city: 'Mumbai', profile: { diet: 'jain', allergens: ['gluten'], city: 'Mumbai', budget: 400 } },
]
const EMPTY = { email: '', password: '', name: '', address: '', city: 'Bengaluru', diet: 'veg', allergens: [], budget: 500 }

export default function Login({ onToken }) {
  const [isNew, setIsNew] = useState(false)
  const [form, setForm] = useState(EMPTY)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function enter(getTokenFrom) {
    setBusy(true)
    setError('')
    try {
      onToken((await getTokenFrom()).token)
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }

  function submit(event) {
    event.preventDefault() // stop the browser from reloading the page
    enter(() => (isNew ? api.signup({ ...form, budget: Number(form.budget) }) : api.login({ email: form.email, password: form.password })))
  }

  const set = (field) => (event) => setForm({ ...form, [field]: event.target.value })

  return (
    <main className="grid min-h-full lg:grid-cols-[1.1fr_1fr]">
      <section className="flex flex-col justify-between gap-10 bg-leaf px-6 py-8 text-white sm:px-12 lg:py-12">
        <Logo className="text-2xl" />
        <div>
          <h1 className="max-w-xl font-display text-4xl leading-tight font-bold sm:text-5xl">Say what you feel like eating. Genie gets it right.</h1>
          <p className="mt-4 max-w-md text-lg text-white/85">It knows your diet and allergies, and never orders until you say yes.</p>
          <p className="mt-10 mb-3 font-medium">Try it now, no sign-up needed:</p>
          <div className="grid max-w-xl gap-3 sm:grid-cols-3">
            {DEMOS.map((demo) => (
              <button key={demo.title} disabled={busy} onClick={() => enter(() => api.demo(demo.profile))}
                className="rounded-xl bg-marigold p-4 text-left text-ink hover:bg-white">
                <span className="block leading-snug font-semibold">{demo.title}</span>
                <span className="mt-1 block text-sm">{demo.city}</span>
              </button>
            ))}
          </div>
        </div>
        <p className="text-sm text-white/75">120 restaurants and 3,000 dishes in 6 cities. Demo app: no real food is delivered.</p>
      </section>

      <section className="flex items-center justify-center px-6 py-10 sm:px-12">
        <form onSubmit={submit} className="grid w-full max-w-md gap-4">
          <h2 className="font-display text-3xl font-bold">{isNew ? 'Create your account' : 'Log in'}</h2>
          <label className="text-sm font-medium">Email
            <input id="email" type="email" required className={inputStyle} value={form.email} onChange={set('email')} autoComplete="email" />
          </label>
          <label className="text-sm font-medium">Password
            <input id="password" type="password" required minLength={6} className={inputStyle} value={form.password} onChange={set('password')}
              autoComplete={isNew ? 'new-password' : 'current-password'} />
          </label>
          {isNew && <ProfileFields form={form} setForm={setForm} />}
          {error && <p role="alert" className="font-medium text-chilli">{error}</p>}
          <button disabled={busy} className="h-12 rounded-lg bg-leaf text-lg font-semibold text-white hover:bg-leaf-dark">
            {isNew ? 'Create account' : 'Log in'}
          </button>
          <button type="button" onClick={() => { setIsNew(!isNew); setError('') }} className="min-h-11 font-medium text-leaf underline underline-offset-4">
            {isNew ? 'I already have an account' : 'New here? Create an account'}
          </button>
        </form>
      </section>
    </main>
  )
}
