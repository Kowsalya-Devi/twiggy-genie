import { Minus, Plus, TriangleAlert } from 'lucide-react'

const DOT = { veg: 'border-green-700 bg-green-700', egg: 'border-amber-600 bg-amber-600', nonveg: 'border-red-700 bg-red-700' }

// The square veg / egg / non-veg mark printed on food packets in India.
function VegMark({ type }) {
  const [border, fill] = DOT[type].split(' ')
  return (
    <span title={type} className={`mt-1 grid h-4 w-4 shrink-0 place-items-center border-2 ${border}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${fill}`} />
    </span>
  )
}

export default function CartPanel({ cart, busy, onQuantity }) {
  if (!cart?.items.length) {
    return (
      <section>
        <h2 className="font-display text-2xl font-bold">Your cart</h2>
        <p className="mt-2 text-muted">Empty for now. Dishes appear here as Genie adds them.</p>
      </section>
    )
  }
  return (
    <section>
      <h2 className="font-display text-2xl font-bold">Your cart</h2>
      <p className="text-muted">{cart.restaurant_name}, about {cart.eta_minutes} min</p>
      <ul className="mt-4 grid gap-4">
        {cart.items.map((item) => (
          <li key={item.dish_id} className="flex gap-3">
            <VegMark type={item.veg_type} />
            <div className="min-w-0 flex-1">
              <p className="leading-snug font-medium">{item.name}</p>
              <p className="text-sm text-muted">₹{item.price}, spice {item.spice_level}/5</p>
            </div>
            <div className="flex h-9 shrink-0 items-center rounded-lg border border-leaf text-leaf">
              <button disabled={busy} aria-label={`One less ${item.name}`} onClick={() => onQuantity(item.dish_id, item.quantity - 1)} className="grid h-9 w-9 place-items-center"><Minus size={16} /></button>
              <span className="w-5 text-center font-semibold">{item.quantity}</span>
              <button disabled={busy || item.quantity >= 20} aria-label={`One more ${item.name}`} onClick={() => onQuantity(item.dish_id, item.quantity + 1)} className="grid h-9 w-9 place-items-center"><Plus size={16} /></button>
            </div>
          </li>
        ))}
      </ul>
      <p className="mt-5 flex items-baseline justify-between border-t border-line pt-4">
        <span className="font-medium">Total, free delivery</span>
        <span className="font-display text-3xl font-bold">₹{cart.total}</span>
      </p>
      {cart.warnings.map((warning) => (
        <p key={warning} className="mt-3 flex gap-2 rounded-lg bg-marigold p-3 text-sm font-medium">
          <TriangleAlert size={18} className="shrink-0" /> {warning}
        </p>
      ))}
    </section>
  )
}
