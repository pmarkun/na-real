import { Menu, Share2 } from 'lucide-react'
import { useState } from 'react'
import { Brand } from './Brand'

export function SiteHeader({ onShare }: { onShare?: () => void }) {
  const [menuOpen, setMenuOpen] = useState(false)
  return (
    <header className="site-header">
      <button className="icon-button mobile-only" aria-label="Abrir menu" aria-expanded={menuOpen} onClick={() => setMenuOpen((current) => !current)}><Menu /></button>
      <Brand />
      <nav className={menuOpen ? 'open' : ''} aria-label="Navegação principal"><a className="active" href="/comparar">Comparar</a><a href="#como-funciona" onClick={() => setMenuOpen(false)}>Como funciona</a><a href="/admin">Revisar</a></nav>
      <div className="header-actions">
        <button className="button secondary copy-link" onClick={() => navigator.clipboard.writeText(window.location.href)}>Copiar link</button>
        <button className="button primary share-button" onClick={onShare}><Share2 /><span>Compartilhar</span></button>
      </div>
    </header>
  )
}
