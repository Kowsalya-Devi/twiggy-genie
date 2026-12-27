import { Check, Copy } from 'lucide-react'
import { useState } from 'react'
import { getToken } from '../api'
import Dialog from './Dialog'

function Snippet({ title, code }) {
  const [copied, setCopied] = useState(false)
  async function copy() {
    await navigator.clipboard.writeText(code)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }
  return (
    <section>
      <div className="flex items-center justify-between">
        <h3 className="font-semibold">{title}</h3>
        <button onClick={copy} className="flex min-h-11 items-center gap-1.5 px-2 text-sm font-medium text-leaf">
          {copied ? <Check size={16} /> : <Copy size={16} />} {copied ? 'Copied' : 'Copy'}
        </button>
      </div>
      <pre className="overflow-x-auto rounded-lg bg-leaf-dark p-3 text-sm text-white">{code}</pre>
    </section>
  )
}

// Shows how to order from other AI assistants through our MCP server.
export default function Connect({ onClose }) {
  const url = `${window.location.origin}/mcp`
  const auth = `Bearer ${getToken()}`
  const cursor = JSON.stringify({ mcpServers: { twiggy: { url, headers: { Authorization: auth } } } }, null, 2)
  return (
    <Dialog title="Order from other assistants" onClose={onClose}>
      <div className="grid grid-cols-1 gap-4">
        <p>Twiggy is an MCP server, so Claude, Cursor and others can order for you with the same safety rules.</p>
        <Snippet title="Claude Code" code={`claude mcp add --transport http twiggy ${url} --header "Authorization: ${auth}"`} />
        <Snippet title="Cursor (~/.cursor/mcp.json)" code={cursor} />
        <p className="text-sm text-muted">These contain your personal access token. Treat it like a password.</p>
      </div>
    </Dialog>
  )
}
