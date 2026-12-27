// All communication with our Python server lives in this one file.

const TOKEN_KEY = 'twiggy-token'
export const getToken = () => localStorage.getItem(TOKEN_KEY)
export const saveToken = (token) => localStorage.setItem(TOKEN_KEY, token)
export const clearToken = () => localStorage.removeItem(TOKEN_KEY)

// Send one request. The login token goes along automatically.
async function send(method, path, body) {
  const response = await fetch(path, {
    method,
    headers: {
      ...(body && { 'Content-Type': 'application/json' }),
      ...(getToken() && { Authorization: `Bearer ${getToken()}` }),
    },
    body: body && JSON.stringify(body),
  })
  if (!response.ok) {
    const data = await response.json().catch(() => ({}))
    const text = data.error?.message ?? (typeof data.detail === 'string' ? data.detail : 'Please check what you entered and try again.')
    const error = new Error(text)
    error.status = response.status
    throw error
  }
  return response
}

const json = async (...args) => (await send(...args)).json()

export const api = {
  signup: (form) => json('POST', '/api/auth/signup', form),
  login: (form) => json('POST', '/api/auth/login', form),
  demo: (profile) => json('POST', '/api/eval/token', profile),
  profile: () => json('GET', '/api/profile'),
  saveProfile: (form) => json('PUT', '/api/profile', form),
  cart: () => json('GET', '/api/cart'),
  setQuantity: (dishId, quantity) => json('PATCH', `/api/cart/items/${dishId}`, { quantity }),
  orders: () => json('GET', '/api/orders'),
  cancelOrder: (id) => json('POST', `/api/orders/${id}/cancel`),
  chatHistory: () => json('GET', '/api/chat'),
  resetChat: () => json('DELETE', '/api/chat'),
  suggestions: () => json('GET', '/api/suggestions'),
}

// Read a live (SSE) response and call onEvent for every message as it arrives.
async function readEvents(response, onEvent) {
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) return
    buffer += value
    const messages = buffer.split('\n\n') // an empty line ends each message
    buffer = messages.pop() // the last piece may be incomplete: keep it for the next round
    for (const message of messages) {
      if (message.startsWith('data: ')) onEvent(JSON.parse(message.slice(6)))
    }
  }
}

export const chat = async (message, onEvent) => readEvents(await send('POST', '/api/chat', { message }), onEvent)
export const followOrder = async (id, onEvent) => readEvents(await send('GET', `/api/orders/${id}/stream`), onEvent)
