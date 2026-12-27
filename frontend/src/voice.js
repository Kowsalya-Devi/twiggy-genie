// Voice in and out, using what the browser already has. No API key needed.
const Recognition = window.SpeechRecognition ?? window.webkitSpeechRecognition

export const canListen = Boolean(Recognition)

// Listen to one sentence. Returns a function that stops listening early.
export function listen({ onText, onEnd }) {
  const recognition = new Recognition()
  recognition.lang = 'en-IN' // Indian English; it copes well with Hinglish
  recognition.interimResults = true
  recognition.onresult = (event) => {
    const text = [...event.results].map((r) => r[0].transcript).join('')
    onText(text, event.results[event.results.length - 1].isFinal)
  }
  recognition.onerror = onEnd
  recognition.onend = onEnd
  recognition.start()
  return () => recognition.stop()
}

export function speak(text) {
  window.speechSynthesis.cancel()
  const speech = new SpeechSynthesisUtterance(text.replace(/[*#]/g, '').replace(/₹/g, 'rupees '))
  speech.lang = 'en-IN'
  window.speechSynthesis.speak(speech)
}

export const stopSpeaking = () => window.speechSynthesis.cancel()
