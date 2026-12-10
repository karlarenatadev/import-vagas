/**
 * Autenticação JWT Bearer para o modo público do import vagas.
 */

const AUTH_TOKEN_KEY = 'import-vagas:auth-token'
export const UNAUTHORIZED_EVENT = 'import-vagas:unauthorized'

export interface AuthUser {
  user_id: string
  email: string
  is_authenticated: boolean
  app_mode: 'local' | 'public'
}

export interface AuthResponse {
  access_token: string
  token_type: string
  user: {
    id: string
    email: string
  }
}

export function getAuthToken(): string | null {
  try {
    const token = localStorage.getItem(AUTH_TOKEN_KEY)
    return token && token.trim() ? token.trim() : null
  } catch {
    return null
  }
}

export function setAuthToken(token: string): void {
  localStorage.setItem(AUTH_TOKEN_KEY, token.trim())
}

export function clearAuthToken(): void {
  localStorage.removeItem(AUTH_TOKEN_KEY)
}

async function extractAuthError(response: Response, fallback: string): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: unknown }
    if (typeof data.detail === 'string' && data.detail.trim()) {
      return data.detail
    }
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      const first = data.detail[0] as { msg?: string }
      if (first?.msg) return first.msg
    }
  } catch {
    // Ignora falha ao parsear JSON de erro
  }
  return fallback
}

export async function fetchCurrentUser(): Promise<AuthUser | null> {
  const response = await fetch('/api/auth/me', { cache: 'no-store' })
  if (response.status === 401) {
    return null
  }
  if (!response.ok) {
    throw new Error('Não foi possível verificar a sessão atual.')
  }
  return (await response.json()) as AuthUser
}

async function submitAuth(
  endpoint: '/api/auth/login' | '/api/auth/register',
  email: string,
  passphrase: string,
  fallbackError: string,
): Promise<AuthResponse> {
  const response = await fetch(endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(
      Object.fromEntries([
        ['email', email.trim()],
        ['password', passphrase],
      ]),
    ),
  })

  if (!response.ok) {
    throw new Error(await extractAuthError(response, fallbackError))
  }

  const data = (await response.json()) as AuthResponse
  setAuthToken(data.access_token)
  return data
}

export function loginUser(email: string, passphrase: string): Promise<AuthResponse> {
  return submitAuth('/api/auth/login', email, passphrase, 'E-mail ou senha inválidos.')
}

export function registerUser(email: string, passphrase: string): Promise<AuthResponse> {
  return submitAuth('/api/auth/register', email, passphrase, 'Não foi possível criar a conta.')
}
