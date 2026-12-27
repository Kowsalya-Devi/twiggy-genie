import { X } from 'lucide-react'
import { useEffect, useRef } from 'react'

// A pop-up window. The browser's own <dialog> gives us the Esc key and keyboard focus handling for free.
export default function Dialog({ title, onClose, children }) {
  const ref = useRef(null)
  useEffect(() => { ref.current.showModal() }, [])
  return (
    <dialog ref={ref} onClose={onClose} className="m-auto w-[min(94vw,36rem)] rounded-2xl p-6 text-ink backdrop:bg-ink/60">
      <header className="mb-5 flex items-center justify-between gap-4">
        <h2 className="font-display text-2xl font-bold">{title}</h2>
        <button onClick={onClose} aria-label="Close" className="grid h-11 w-11 place-items-center rounded-full hover:bg-leaf-soft"><X /></button>
      </header>
      {children}
    </dialog>
  )
}
