import { useState, type FormEvent } from 'react'
import { BriefcaseBusiness, Eye, EyeOff, Loader2, Lock, Mail } from 'lucide-react'
import { loginUser, registerUser, type AuthUser } from '../lib/auth'

interface Props {
  onAuthenticated: (user: AuthUser) => void
}

type AuthMode = 'login' | 'register'

export function AuthScreen({ onAuthenticated }: Props) {
  const [mode, setMode] = useState<AuthMode>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const isRegister = mode === 'register'

  const handleModeChange = (nextMode: AuthMode) => {
    setMode(nextMode)
    setError('')
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (submitting) return

    const trimmedEmail = email.trim()
    if (!trimmedEmail || !trimmedEmail.includes('@')) {
      setError('Informe um e-mail válido.')
      return
    }
    if (password.length < 6) {
      setError('A senha deve ter pelo menos 6 caracteres.')
      return
    }

    setSubmitting(true)
    setError('')

    try {
      const response = isRegister
        ? await registerUser(trimmedEmail, password)
        : await loginUser(trimmedEmail, password)

      onAuthenticated({
        user_id: response.user.id,
        email: response.user.email,
        is_authenticated: true,
        app_mode: 'public',
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha na autenticação.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="app-shell arcade-shell noise auth-shell">
      <div className="arcade-background" aria-hidden="true">
        <span className="maze-grid" />
        <span className="pellet-field" />
      </div>

      <main className="auth-stage">
        <section className="auth-card" aria-label="Autenticação">
          <div className="auth-brand">
            <div className="brand-mark" aria-hidden="true">
              <BriefcaseBusiness size={20} />
            </div>
            <div>
              <div className="brand-name">
                <span>import</span>
                <strong>vagas</strong>
              </div>
              <span className="brand-subtitle">copiloto multi-agente de carreira</span>
            </div>
          </div>

          <div className="auth-tabs" role="tablist" aria-label="Modo de acesso">
            <button
              type="button"
              role="tab"
              aria-selected={!isRegister}
              className={`auth-tab ${!isRegister ? 'active' : ''}`}
              onClick={() => handleModeChange('login')}
            >
              Entrar
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={isRegister}
              className={`auth-tab ${isRegister ? 'active' : ''}`}
              onClick={() => handleModeChange('register')}
            >
              Criar conta
            </button>
          </div>

          <div className="auth-copy">
            <h1>{isRegister ? 'Crie sua conta' : 'Acesse sua esteira de carreira'}</h1>
            <p>
              {isRegister
                ? 'Cadastre seu e-mail e senha para salvar perfil, vagas, matches e PDI.'
                : 'Entre com seu e-mail e senha para retomar seu diagnóstico e candidaturas.'}
            </p>
          </div>

          <form className="auth-form" onSubmit={handleSubmit} noValidate>
            <label className="auth-field">
              <span>E-mail</span>
              <div className="auth-input-wrap">
                <Mail size={16} aria-hidden="true" />
                <input
                  type="email"
                  name="email"
                  autoComplete="email"
                  placeholder="voce@exemplo.com"
                  value={email}
                  onChange={e => setEmail(e.target.value)}
                  disabled={submitting}
                  required
                />
              </div>
            </label>

            <label className="auth-field">
              <span>Senha</span>
              <div className="auth-input-wrap">
                <Lock size={16} aria-hidden="true" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  name="password"
                  autoComplete={isRegister ? 'new-password' : 'current-password'}
                  placeholder="Mínimo 6 caracteres"
                  value={password}
                  onChange={e => setPassword(e.target.value)}
                  disabled={submitting}
                  minLength={6}
                  required
                />
                <button
                  type="button"
                  className="auth-visibility-btn"
                  onClick={() => setShowPassword(v => !v)}
                  aria-label={showPassword ? 'Ocultar senha' : 'Mostrar senha'}
                >
                  {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
            </label>

            {error && (
              <div className="auth-error" role="alert">
                {error}
              </div>
            )}

            <button type="submit" className="auth-submit" disabled={submitting}>
              {submitting ? (
                <>
                  <Loader2 size={16} className="spin" aria-hidden="true" />
                  <span>{isRegister ? 'Criando conta...' : 'Entrando...'}</span>
                </>
              ) : (
                <span>{isRegister ? 'Criar conta e entrar' : 'Entrar'}</span>
              )}
            </button>
          </form>
        </section>
      </main>
    </div>
  )
}
