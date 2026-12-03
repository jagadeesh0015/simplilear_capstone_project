export async function apiFetch(path: string, options: RequestInit = {}, token?: string): Promise<Response> {
  if (!path.startsWith('/') || path.startsWith('//')) throw new Error('Invalid API path')
  const url = new URL(path, window.location.origin)
  if (url.origin !== window.location.origin) throw new Error('Invalid API origin')
  const headers = new Headers(options.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  return fetch(`${url.pathname}${url.search}`, { ...options, headers, credentials: 'same-origin' })
}