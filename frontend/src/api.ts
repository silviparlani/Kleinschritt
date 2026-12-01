let csrfToken: string | undefined
export function setCsrfToken(value?: string) { csrfToken = value }
export class ApiError extends Error {
  constructor(message: string, public code: string) { super(message) }
}
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 60000)
  try {
    const response = await fetch(`/api${path}`, {
      method: body ? 'POST' : 'GET', credentials: 'same-origin', cache: 'no-store',
      headers: body ? { 'Content-Type': 'application/json', 'X-Learning-Request': '1', ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {}) } : undefined,
      body: body ? JSON.stringify(body) : undefined, signal: controller.signal,
    })
    const data = await response.json()
    if (response.status === 401 && !path.startsWith('/auth/')) window.dispatchEvent(new Event('session-ended'))
    if (!response.ok) throw new ApiError(data.safeMessage || 'Something went wrong. Your saved practice is safe.', data.code)
    return data
  } catch (error) {
    if (error instanceof ApiError) throw error
    throw new ApiError('We couldn’t reach the app. Keep this page open to retain your answer, then try again.', 'CONNECTION')
  } finally { clearTimeout(timeout) }
}
