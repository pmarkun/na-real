import { ArrowRight, Menu, Share2 } from 'lucide-react'
import { useState } from 'react'
import { Brand } from './Brand'

type SiteHeaderProps = {
  activePage?: 'compare' | 'method' | 'review'
  onShare?: () => void
}

export function SiteHeader({ activePage = 'compare', onShare }: SiteHeaderProps) {
  const [menuOpen, setMenuOpen] = useState(false)
  return (
    <header className="site-header">
      <button className="icon-button mobile-only" aria-label="Abrir menu" aria-expanded={menuOpen} onClick={() => setMenuOpen((current) => !current)}><Menu /></button>
      <Brand />
      <nav className={menuOpen ? 'open' : ''} aria-label="Navegação principal"><a className={activePage === 'compare' ? 'active' : ''} href="/comparar">Comparar</a><a className={activePage === 'method' ? 'active' : ''} href="/como-funciona" onClick={() => setMenuOpen(false)}>Como funciona</a><a className={activePage === 'review' ? 'active' : ''} href="/admin">Revisar</a></nav>
      <div className="header-actions">
        <button className="button secondary copy-link" onClick={() => navigator.clipboard.writeText(window.location.href)}>Copiar link</button>
        {activePage === 'method'
          ? <a className="button primary share-button" href="/comparar"><ArrowRight /><span>Ir para o comparador</span></a>
          : <button className="button primary share-button" onClick={onShare}><Share2 /><span>Compartilhar</span></button>}
      </div>
    </header>
  )
}
