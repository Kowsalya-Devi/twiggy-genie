export default function Logo({ className = '' }) {
  return (
    <span className={`flex items-center gap-2 font-display font-bold ${className}`}>
      <svg viewBox="0 0 48 48" className="h-[1.25em] w-[1.25em]" aria-hidden="true">
        <path d="M9 40C6 19 18 6 42 6c0 23-12 36-31 33" fill="#ffb71b" />
        <path d="M6 45c6-14 14-23 26-30" fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" />
      </svg>
      Twiggy Genie
    </span>
  )
}
