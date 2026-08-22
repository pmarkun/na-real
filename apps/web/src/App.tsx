import { useCallback, useEffect, useMemo, useRef, useState, useTransition } from 'react'
import { BookOpenText, Filter, ListFilter, Plus, ShieldCheck, X } from 'lucide-react'
import { api, type Area, type Candidate, type Comparison, type Layer } from './api'
import Admin from './Admin'
import HowItWorks from './HowItWorks'
import { AreaIcon } from './components/Icons'
import { CandidatePhoto } from './components/CandidatePhoto'
import { CandidatePickerDialog } from './components/CandidatePickerDialog'
import { ComparisonTable } from './components/ComparisonTable'
import { SiteHeader } from './components/SiteHeader'
import { pickInitialCandidateIds } from './candidateSelection'

const layerLabels: Record<Layer, string> = { plain: 'Linguagem simples', faithful: 'Resumo fiel', original: 'Texto original' }
const mobileLayerLabels: Record<Layer, string> = { plain: 'Simples', faithful: 'Resumo fiel', original: 'Original' }
const featuredAreaSlugs = new Set(['economia', 'saude', 'educacao', 'seguranca', 'meio_ambiente', 'cultura', 'tecnologia'])
const query = () => new URLSearchParams(window.location.search)
const visibleArea = (area: string | null) => area && area !== 'visao_geral' ? area : 'economia'

function Comparator() {
  const [candidates, setCandidates] = useState<Candidate[]>([])
  const [areas, setAreas] = useState<Area[]>([])
  const [selectedIds, setSelectedIds] = useState<string[]>(() => query().get('candidatos')?.split(',').filter(Boolean) ?? [])
  const [area, setArea] = useState(visibleArea(query().get('area')))
  const [layer, setLayer] = useState<Layer>((query().get('camada') as Layer) ?? 'plain')
  const [differences, setDifferences] = useState(query().get('diferencas') === '1')
  const [topic, setTopic] = useState(query().get('topico') ?? 'all')
  const [comparison, setComparison] = useState<Comparison | null>(null)
  const [pickerOpen, setPickerOpen] = useState(false)
  const [error, setError] = useState('')
  const [isPending, startTransition] = useTransition()
  const pickerButtonRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    Promise.all([api.candidates(), api.areas()]).then(([candidateData, areaData]) => {
      setCandidates(candidateData); setAreas(areaData.filter((item) => item.slug !== 'visao_geral'))
      setSelectedIds((current) => current.length >= 2 ? current : pickInitialCandidateIds(candidateData))
    }).catch((reason: Error) => setError(reason.message))
  }, [])

  useEffect(() => {
    if (selectedIds.length < 2) return
    startTransition(async () => {
      try {
        const data = await api.compare(selectedIds, area, layer, differences)
        setComparison(data)
        setError('')
      } catch (reason) {
        setError((reason as Error).message)
      }
    })
    const url = new URL(window.location.href); url.pathname = '/comparar'; url.search = ''
    url.searchParams.set('candidatos', selectedIds.join(',')); url.searchParams.set('area', area); url.searchParams.set('camada', layer); url.searchParams.set('diferencas', differences ? '1' : '0')
    if (topic !== 'all') url.searchParams.set('topico', topic)
    window.history.replaceState({}, '', url)
  }, [selectedIds, area, layer, differences, topic])

  const selected = useMemo(() => selectedIds.map((id) => candidates.find((candidate) => candidate.id === id)).filter(Boolean) as Candidate[], [candidates, selectedIds])
  const featuredAreas = useMemo(() => areas.filter((item) => featuredAreaSlugs.has(item.slug)), [areas])
  const additionalAreas = useMemo(() => areas.filter((item) => !featuredAreaSlugs.has(item.slug)), [areas])
  const visibleRows = useMemo(() => comparison?.rows.filter((row) => topic === 'all' || row.topic_id === topic) ?? [], [comparison, topic])
  function toggleCandidate(id: string) { setSelectedIds((current) => current.includes(id) ? (current.length > 2 ? current.filter((item) => item !== id) : current) : (current.length < 4 ? [...current, id] : current)) }
  const closePicker = useCallback(() => {
    setPickerOpen(false)
    window.requestAnimationFrame(() => pickerButtonRef.current?.focus())
  }, [])
  async function share() { if (navigator.share) await navigator.share({ title: 'Na Real', text: 'Compare os planos em português claro.', url: window.location.href }); else await navigator.clipboard.writeText(window.location.href) }

  return <div className="app-shell"><SiteHeader onShare={share} /><main>
    <section className="intro" id="como-funciona"><div><h1>Entenda os planos. Compare na real.</h1><p>As propostas de cada candidatura em português claro — sempre com o trecho e a página do plano oficial.</p></div><aside><strong>Português claro</strong><span>para decidir melhor.</span></aside></section>
    <section className="candidate-picker" aria-label="Candidaturas selecionadas">
      <button ref={pickerButtonRef} className="add-candidate" type="button" aria-haspopup="dialog" aria-expanded={pickerOpen} onClick={() => setPickerOpen(true)}><Plus /><span>Escolher<br />candidatos</span></button>
      {selected.map((candidate, index) => <article className={`selected-candidate candidate-color-${index}`} key={candidate.id}><CandidatePhoto candidate={candidate} /><div><strong>{candidate.name}</strong><span>{candidate.party}</span></div><button aria-label={`Remover ${candidate.name}`} disabled={selected.length <= 2} onClick={() => toggleCandidate(candidate.id)}><X /></button></article>)}
    </section>
    {pickerOpen ? <CandidatePickerDialog candidates={candidates} selectedIds={selectedIds} onClose={closePicker} onToggle={toggleCandidate} /> : null}
    <nav className="area-nav" aria-label="Áreas do plano">{featuredAreas.map((item) => <button className={area === item.slug ? 'active' : ''} onClick={() => { setArea(item.slug); setTopic('all') }} key={item.slug}><AreaIcon area={item.slug} /><span>{item.label}</span></button>)}<label className={additionalAreas.some((item) => item.slug === area) ? 'more-areas active' : 'more-areas'}><ListFilter /><span>{additionalAreas.find((item) => item.slug === area)?.label ?? 'Mais áreas'}</span><select aria-label="Escolher outra área" value={additionalAreas.some((item) => item.slug === area) ? area : ''} onChange={(event) => { if (event.target.value) { setArea(event.target.value); setTopic('all') } }}><option value="">Mais áreas</option>{additionalAreas.map((item) => <option value={item.slug} key={item.slug}>{item.label}</option>)}</select></label></nav>
    <section className="comparison-controls"><label className="topic-control"><span>Tópico da proposta<strong>{topic === 'all' ? 'Todas as propostas' : comparison?.rows.find((row) => row.topic_id === topic)?.topic_label}</strong></span><select aria-label="Filtrar por tópico" value={topic} onChange={(event) => setTopic(event.target.value)}><option value="all">Todas as propostas</option>{comparison?.rows.map((row) => <option value={row.topic_id} key={row.topic_id}>{row.topic_label}</option>)}</select></label><div className="layer-control" role="group" aria-label="Camada de leitura">{(Object.keys(layerLabels) as Layer[]).map((item) => <button className={layer === item ? 'active' : ''} aria-label={layerLabels[item]} aria-pressed={layer === item} onClick={() => setLayer(item)} key={item}><BookOpenText /><span className="desktop-layer-label">{layerLabels[item]}</span><span className="mobile-layer-label" aria-hidden="true">{mobileLayerLabels[item]}</span></button>)}</div><button className={`differences-button ${differences ? 'active' : ''}`} aria-pressed={differences} onClick={() => setDifferences(!differences)}><Filter /><span>Só diferenças</span><i aria-hidden="true" /></button></section>
    {error ? <section className="error-state" role="alert"><h2>Não foi possível carregar a comparação</h2><p>{error}</p></section> : null}
    {isPending && !comparison ? <section className="loading-state">Preparando a comparação…</section> : null}
    {comparison ? <ComparisonTable candidates={comparison.candidates} rows={visibleRows} layer={layer} /> : null}
    <footer className="trust-note"><ShieldCheck />Toda explicação aponta para o plano oficial.</footer>
  </main></div>
}

export default function App() {
  if (window.location.pathname === '/admin') return <Admin />
  if (window.location.pathname === '/como-funciona') return <HowItWorks />
  return <Comparator />
}
