import { ArrowUp, Mic, Square, Volume2, VolumeX } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { canListen, listen, stopSpeaking } from '../voice'
import ToolTrace from './ToolTrace'

// Show **bold** and "- item" lines. React escapes all text, so nothing in a message can run as code.
function RichText({ text }) {
  const bold = (line) => line.split('**').map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part))
  return text.split('\n').map((line, i) => {
    if (line.trim() === '') return <div key={i} className="h-2" />
    if (/^[-*] /.test(line)) return <p key={i} className="pl-4 -indent-3">• {bold(line.slice(2))}</p>
    return <p key={i}>{bold(line)}</p>
  })
}

function Message({ message }) {
  if (message.role === 'user') {
    return <li className="max-w-[85%] self-end rounded-2xl rounded-br-sm bg-leaf px-4 py-2.5 text-white">{message.text}</li>
  }
  if (message.role === 'status') {
    return <li className="self-center rounded-full bg-marigold px-4 py-1.5 text-center text-sm font-semibold">{message.text}</li>
  }
  return (
    <li className="max-w-[92%] self-start rounded-2xl rounded-bl-sm bg-leaf-soft px-4 py-3 sm:max-w-[85%]">
      <ToolTrace tools={message.tools ?? []} />
      {message.text ? <RichText text={message.text} /> : (
        <p className="thinking flex h-6 items-center gap-1" aria-label="Genie is thinking">
          {[1, 2, 3].map((n) => <span key={n} className="h-2 w-2 rounded-full bg-leaf" />)}
        </p>
      )}
      {message.stats && <p className="mt-2 text-xs text-muted">{message.stats}</p>}
    </li>
  )
}

export default function Chat({ messages, ideas, busy, awaiting, onSend, speaking, setSpeaking }) {
  const [draft, setDraft] = useState('')
  const [stopListening, setStopListening] = useState(null)
  const end = useRef(null)

  useEffect(() => { end.current?.scrollIntoView({ block: 'end' }) }, [messages, awaiting]) // keep the newest message in view

  function send(text) {
    if (!text.trim() || busy) return
    onSend(text.trim())
    setDraft('')
  }

  function startListening() {
    stopSpeaking()
    const stop = listen({
      onText: (text, finished) => { setDraft(text); if (finished) send(text) },
      onEnd: () => setStopListening(null),
    })
    setStopListening(() => stop)
  }

  return (
    <section className="flex min-h-0 min-w-0 flex-1 flex-col">
      <div className="min-h-0 flex-1 overflow-y-auto px-4 py-6 sm:px-8">
        {messages.length === 0 ? (
          <div className="mx-auto flex h-full max-w-2xl flex-col justify-center">
            <h1 className="font-display text-4xl leading-tight font-bold sm:text-5xl">What are you hungry for?</h1>
            <p className="mt-2 text-lg text-muted">Tell me the taste, the budget and how fast. English or Hinglish, typed or spoken.</p>
            <div className="mt-6 flex flex-wrap gap-2">
              {ideas.map((idea) => (
                <button key={idea} onClick={() => send(idea)} disabled={busy}
                  className="min-h-11 rounded-full border border-leaf px-4 py-2 text-left font-medium text-leaf hover:bg-leaf hover:text-white">{idea}</button>
              ))}
            </div>
          </div>
        ) : (
          <ul className="mx-auto flex max-w-3xl flex-col gap-3" aria-live="polite">
            {messages.map((message, i) => <Message key={i} message={message} />)}
          </ul>
        )}
        <div ref={end} />
      </div>

      <footer className="border-t border-line px-4 py-3 sm:px-8">
        <div className="mx-auto max-w-3xl">
          {awaiting && !busy && (
            <div className="mb-3 flex gap-2">
              <button onClick={() => send('yes')} className="h-11 rounded-lg bg-marigold px-6 font-semibold hover:brightness-95">Yes, go ahead</button>
              <button onClick={() => send('no, not now')} className="h-11 rounded-lg border border-line px-5 font-medium hover:bg-leaf-soft">Not now</button>
            </div>
          )}
          <form onSubmit={(e) => { e.preventDefault(); send(draft) }} className="flex items-center gap-2">
            <input id="message" value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={1000} autoComplete="off" aria-label="Message to Genie"
              placeholder={stopListening ? 'Listening…' : 'Something spicy under ₹300, in 30 minutes'}
              className="h-12 min-w-0 flex-1 rounded-xl border border-line px-4 text-base" />
            {canListen && (
              <button type="button" onClick={stopListening ?? startListening} disabled={busy} aria-label={stopListening ? 'Stop listening' : 'Speak your order'}
                className={`grid h-12 w-12 shrink-0 place-items-center rounded-xl ${stopListening ? 'bg-chilli text-white' : 'bg-leaf-soft text-leaf'}`}>
                {stopListening ? <Square size={18} /> : <Mic size={20} />}
              </button>
            )}
            <button type="button" onClick={() => { stopSpeaking(); setSpeaking(!speaking) }} aria-pressed={speaking} aria-label="Read replies aloud"
              className={`hidden h-12 w-12 shrink-0 place-items-center rounded-xl sm:grid ${speaking ? 'bg-leaf text-white' : 'bg-leaf-soft text-leaf'}`}>
              {speaking ? <Volume2 size={20} /> : <VolumeX size={20} />}
            </button>
            <button disabled={busy || !draft.trim()} aria-label="Send" className="grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-leaf text-white hover:bg-leaf-dark">
              <ArrowUp />
            </button>
          </form>
          <p className="mt-2 text-xs text-muted">Voice input works only in Chrome and Edge.</p>
        </div>
      </footer>
    </section>
  )
}
