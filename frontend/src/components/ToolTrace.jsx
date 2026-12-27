import { Check, LoaderCircle, ShieldAlert, ShieldCheck } from 'lucide-react'

const LABELS = {
  search_restaurants: 'Searching restaurants', get_menu: 'Reading the menu', get_usual: 'Checking your favourites',
  add_to_cart: 'Adding to cart', update_cart_item: 'Updating the cart', view_cart: 'Checking the cart',
  preview_order: 'Preparing your bill', place_order: 'Placing the order', track_order: 'Checking the order', cancel_order: 'Cancelling the order',
}

// {min_spice: 4, max_price: 300} -> "min spice 4, max price 300"
const describe = (args) =>
  Object.entries(args).filter(([key, value]) => key !== 'confirmation_id' && value !== false && value !== null).map(([key, value]) => `${key.replaceAll('_', ' ')} ${value}`).join(', ')

function Icon({ tool }) {
  if (tool.ok === undefined) return <LoaderCircle size={18} className="animate-spin text-muted" />
  return tool.ok ? <Check size={18} className="text-leaf" /> : <ShieldAlert size={18} className="text-chilli" />
}

// The list of tool calls Genie made for one answer, updated live.
export default function ToolTrace({ tools }) {
  if (tools.length === 0) return null
  return (
    <ol className="mb-3 grid gap-2 border-b border-line pb-3 text-sm">
      {tools.map((tool) => (
        <li key={tool.id} className="flex gap-2">
          <span className="mt-0.5"><Icon tool={tool} /></span>
          <div className="min-w-0">
            <span className="font-semibold">{LABELS[tool.name] ?? tool.name}</span>
            {tool.ms !== undefined && <span className="text-muted"> {tool.ms} ms</span>}
            <span className="block break-words text-muted">{describe(tool.args)}</span>
            {tool.summary && <span className={`block break-words ${tool.ok ? '' : 'font-medium text-chilli'}`}>{tool.summary}</span>}
            {tool.injection_removed && (
              <span className="mt-1 inline-flex items-center gap-1 rounded-full bg-marigold px-2 py-0.5 font-medium">
                <ShieldCheck size={14} /> Hidden instructions removed from restaurant text
              </span>
            )}
          </div>
        </li>
      ))}
    </ol>
  )
}
