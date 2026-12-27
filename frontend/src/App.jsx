import { LogOut, Plug, RotateCcw, ShoppingBag, UserRound } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, chat, clearToken, followOrder, getToken, saveToken } from './api'
import CartPanel from './components/CartPanel'
import Chat from './components/Chat'
import Connect from './components/Connect'
import Login from './components/Login'
import Logo from './components/Logo'
import OrderTracker, { STATUS_TEXT } from './components/OrderTracker'
import Profile from './components/Profile'
import { allergenName, dietName } from './components/ProfileFields'
import { speak, stopSpeaking } from './voice'

const FINISHED = ['DELIVERED', 'CANCELLED']

export default function App() {
  const [token, setToken] = useState(getToken())
  if (!token) return <Login onToken={(t) => { saveToken(t); setToken(t) }} />
  return <Shop key={token} onLogout={() => { stopSpeaking(); clearToken(); setToken(null) }} />
}

function HeaderButton({ icon: Icon, label, onClick }) {
  return (
    <button onClick={onClick} title={label} aria-label={label} className="grid h-11 w-11 place-items-center rounded-full hover:bg-white/15">
      <Icon size={20} />
    </button>
  )
}

function Shop({ onLogout }) {
  const [profile, setProfile] = useState(null)
  const [cart, setCart] = useState(null)
  const [order, setOrder] = useState(null)
  const [messages, setMessages] = useState([])
  const [ideas, setIdeas] = useState([])
  const [awaiting, setAwaiting] = useState(false) // is a preview waiting for "yes"?
  const [busy, setBusy] = useState(false)
  const [speaking, setSpeaking] = useState(false)
  const [dialog, setDialog] = useState(null) // 'profile', 'connect' or null
  const [showCart, setShowCart] = useState(false) // phones only: the cart is a separate view
  const following = useRef(null) // id of the order we are receiving live updates for

  const say = (message) => setMessages((old) => [...old, message])

  // Receive live status updates for one order, and post each change into the chat (G3).
  const follow = useCallback(async (first) => {
    if (following.current === first.order_id) return
    following.current = first.order_id
    let status = first.status
    try {
      await followOrder(first.order_id, ({ order: next }) => {
        if (following.current !== next.order_id) return // a newer order took over
        setOrder(next)
        if (next.status !== status && next.status !== 'CANCELLED') say({ role: 'status', text: `Order #${next.order_id}: ${STATUS_TEXT[next.status]}` })
        status = next.status
      })
    } catch { /* connection lost: reloading the page picks the order up again */ }
    if (following.current === first.order_id) following.current = null
  }, [])

  // When the page opens: load everything we need, all at once.
  useEffect(() => {
    Promise.all([api.profile(), api.cart(), api.orders(), api.chatHistory()]).then(([p, c, o, h]) => {
      setProfile(p)
      setCart(c)
      setMessages(h.messages)
      setAwaiting(h.awaiting_confirmation)
      const active = o.orders.find((x) => !FINISHED.includes(x.status))
      if (active) { setOrder(active); follow(active) }
    }).catch((e) => (e.status === 401 ? onLogout() : say({ role: 'assistant', text: 'I could not reach the server. Please reload the page.' })))
    api.suggestions().then((s) => setIdeas(s.ideas)).catch(() => {})
  }, []) // eslint-disable-line react-hooks/exhaustive-deps -- run once

  // Send a message to Genie and update the screen as events arrive.
  async function send(text) {
    setBusy(true)
    setAwaiting(false)
    say({ role: 'user', text })
    say({ role: 'assistant', text: '', tools: [] })
    const editLast = (change) => setMessages((old) => {
      const i = old.findLastIndex((m) => m.role === 'assistant')
      return old.with(i, change(old[i]))
    })
    let reply = ''

    const handlers = {
      text: (e) => { reply += e.text; editLast((m) => ({ ...m, text: m.text + e.text })) },
      error: (e) => editLast((m) => ({ ...m, text: e.text })),
      tool_start: (e) => editLast((m) => ({ ...m, tools: [...m.tools, e] })),
      tool_end: (e) => editLast((m) => ({ ...m, tools: m.tools.map((t) => (t.id === e.id ? { ...t, ...e } : t)) })),
      cart: (e) => setCart(e.cart),
      order: (e) => { setOrder(e.order); if (!FINISHED.includes(e.order.status)) follow(e.order) },
      done: (e) => {
        setAwaiting(e.awaiting_confirmation)
        const cost = e.llm_calls ? `, ₹${e.cost_inr.toFixed(2)} of AI` : ', no AI needed'
        editLast((m) => ({ ...m, stats: `${e.tool_calls} tool calls, ${e.seconds.toFixed(1)} s${cost}` }))
      },
    }
    try {
      await chat(text, (event) => handlers[event.type]?.(event))
      if (speaking) speak(reply)
    } catch (e) {
      if (e.status === 401) return onLogout()
      editLast((m) => ({ ...m, text: 'I lost the connection. Please try again.' }))
    }
    setBusy(false)
  }

  async function changeQuantity(dishId, quantity) {
    try { setCart(await api.setQuantity(dishId, quantity)) } catch (e) { say({ role: 'assistant', text: e.message }) }
  }

  async function cancelOrder() {
    try {
      setOrder(await api.cancelOrder(order.order_id))
      say({ role: 'status', text: `Order #${order.order_id}: Cancelled` })
    } catch (e) { say({ role: 'assistant', text: e.message }) }
  }

  async function newChat() {
    await api.resetChat()
    setMessages([])
    setAwaiting(false)
  }

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-1 bg-leaf px-4 py-2 text-white sm:px-8">
        <Logo className="text-xl sm:text-2xl" />
        {profile && (
          <p className="ml-5 hidden truncate text-white/90 md:block">
            {profile.city}, {dietName(profile.diet)}{profile.allergens.length > 0 && `, no ${profile.allergens.map(allergenName).join(', ').toLowerCase()}`}
          </p>
        )}
        <div className="ml-auto flex">
          {!busy && messages.length > 0 && <HeaderButton icon={RotateCcw} label="New chat" onClick={newChat} />}
          <HeaderButton icon={Plug} label="Order from other assistants" onClick={() => setDialog('connect')} />
          <HeaderButton icon={UserRound} label="Your profile" onClick={() => setDialog('profile')} />
          <HeaderButton icon={LogOut} label="Log out" onClick={onLogout} />
        </div>
      </header>

      <div className="flex min-h-0 flex-1">
        <div className={`min-h-0 min-w-0 flex-1 lg:flex ${showCart ? 'hidden' : 'flex'}`}>
          <Chat messages={messages} ideas={ideas} busy={busy} awaiting={awaiting} onSend={send} speaking={speaking} setSpeaking={setSpeaking} />
        </div>
        <aside className={`w-full overflow-y-auto border-line p-6 lg:block lg:w-96 lg:border-l ${showCart ? 'block' : 'hidden'}`}>
          <div className="grid gap-8">
            {order && <OrderTracker order={order} onCancel={cancelOrder} />}
            <CartPanel cart={cart} busy={busy} onQuantity={changeQuantity} />
          </div>
        </aside>
      </div>

      <button onClick={() => setShowCart(!showCart)} className="flex h-12 items-center justify-center gap-2 bg-marigold font-semibold lg:hidden">
        <ShoppingBag size={18} />
        {showCart ? 'Back to chat' : cart?.item_count ? `View cart: ${cart.item_count} items, ₹${cart.total}` : 'View cart'}
      </button>

      {dialog === 'profile' && <Profile profile={profile} onClose={() => setDialog(null)} onSaved={(p) => { setProfile(p); setDialog(null) }} />}
      {dialog === 'connect' && <Connect onClose={() => setDialog(null)} />}
    </div>
  )
}
