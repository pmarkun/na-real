import { useEffect, useState } from 'react'
import { Check, ExternalLink, LogIn, RotateCcw, X } from 'lucide-react'
import { api, type AdminCommitment } from './api'
import { Brand } from './components/Brand'

export default function Admin() {
  const [authenticated, setAuthenticated] = useState<boolean | null>(null)
  const [password, setPassword] = useState('')
  const [items, setItems] = useState<AdminCommitment[]>([])
  const [state, setState] = useState('in_review')
  const [error, setError] = useState('')

  useEffect(() => { api.session().then(() => setAuthenticated(true)).catch(() => setAuthenticated(false)) }, [])
  useEffect(() => { if (authenticated) api.adminCommitments(state).then(setItems).catch((reason: Error) => setError(reason.message)) }, [authenticated, state])

  async function login(event: React.FormEvent) {
    event.preventDefault(); setError('')
    try { await api.login(password); setAuthenticated(true) } catch (reason) { setError((reason as Error).message) }
  }

  async function decide(item: AdminCommitment, decision: 'approved' | 'rejected' | 'in_review') {
    try {
      await api.review(item.id, { decision, plain_language: item.plain_language, faithful_summary: item.faithful_summary })
      setItems((current) => current.filter((entry) => entry.id !== item.id))
    } catch (reason) { setError((reason as Error).message) }
  }

  if (authenticated === null) return <main className="admin-loading">Carregando…</main>
  if (!authenticated) return <main className="login-page"><Brand /><form className="login-panel" onSubmit={login}><LogIn aria-hidden="true" /><h1>Revisão editorial</h1><p>Entre para conferir cada explicação junto ao trecho oficial.</p><label>Senha editorial<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoFocus /></label>{error ? <p className="form-error" role="alert">{error}</p> : null}<button className="button primary" type="submit">Entrar</button></form></main>

  return <main className="admin-page">
    <header><Brand /><div><h1>Fila editorial</h1><p>{items.length} itens nesta fila</p></div></header>
    <div className="admin-toolbar"><label>Estado<select value={state} onChange={(event) => setState(event.target.value)}><option value="in_review">Em revisão</option><option value="draft">Citação inválida</option><option value="approved">Aprovados</option><option value="rejected">Rejeitados</option></select></label><a href="/comparar">Abrir comparador <ExternalLink /></a></div>
    {error ? <p className="form-error" role="alert">{error}</p> : null}
    <section className="review-list">{items.map((item) => <article className="review-card" key={item.id}>
      <header><div><span>{item.area.replaceAll('_', ' ')}</span><h2>{item.topic}</h2></div><strong>{item.candidate} · {item.party}</strong></header>
      <div className="review-columns">
        <label>Linguagem simples<textarea value={item.plain_language} onChange={(event) => setItems((current) => current.map((entry) => entry.id === item.id ? { ...entry, plain_language: event.target.value } : entry))} /></label>
        <label>Resumo fiel<textarea value={item.faithful_summary} onChange={(event) => setItems((current) => current.map((entry) => entry.id === item.id ? { ...entry, faithful_summary: event.target.value } : entry))} /></label>
        <div><h3>Trecho original · p. {item.page}</h3><blockquote>{item.source_excerpt}</blockquote><a href={`/api/plans/${item.plan_id}/document#page=${item.page}`} target="_blank" rel="noreferrer">Abrir PDF <ExternalLink /></a></div>
      </div>
      <footer><span className={item.citation_valid ? 'valid' : 'invalid'}>{item.citation_valid ? 'Citação verificada' : 'Citação não encontrada'}</span><div><button onClick={() => decide(item, 'in_review')}><RotateCcw />Revisar</button><button className="reject" onClick={() => decide(item, 'rejected')}><X />Rejeitar</button><button className="approve" disabled={!item.citation_valid} onClick={() => decide(item, 'approved')}><Check />Aprovar</button></div></footer>
    </article>)}</section>
  </main>
}

