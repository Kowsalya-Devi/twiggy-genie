import { Check } from 'lucide-react'

export const STATUS_TEXT = {
  PLACED: 'Order placed', ACCEPTED: 'Restaurant accepted', PREPARING: 'Being cooked',
  OUT_FOR_DELIVERY: 'Out for delivery', DELIVERED: 'Delivered', CANCELLED: 'Cancelled',
}

export default function OrderTracker({ order, onCancel }) {
  const cancelled = order.status === 'CANCELLED'
  return (
    <section className="rounded-2xl bg-leaf p-5 text-white">
      <h2 className="font-display text-2xl leading-tight font-bold">{STATUS_TEXT[order.status]}</h2>
      <p className="text-white/85">Order #{order.order_id}, {order.restaurant_name}, ₹{order.total}</p>
      {!cancelled && (
        <ol className="mt-4 grid gap-2">
          {order.timeline.map((step) => (
            <li key={step.status} className={`flex items-center gap-3 ${step.done ? 'font-medium' : 'text-white/70'}`}>
              <span className={`grid h-6 w-6 place-items-center rounded-full ${step.done ? 'bg-marigold text-ink' : 'border-2 border-white/50'}`}>
                {step.done && <Check size={15} strokeWidth={3} />}
              </span>
              {STATUS_TEXT[step.status]}
              <time className="ml-auto text-sm">{new Date(step.at).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}</time>
            </li>
          ))}
        </ol>
      )}
      {order.can_cancel && (
        <button onClick={onCancel} className="mt-4 min-h-11 font-medium underline underline-offset-4">Cancel order</button>
      )}
    </section>
  )
}
