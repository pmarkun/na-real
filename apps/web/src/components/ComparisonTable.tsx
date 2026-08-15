import { useState, type CSSProperties } from 'react'
import { ArrowRight, BookOpenText, CheckCircle2, CircleHelp, FileText } from 'lucide-react'
import type { Candidate, CompareCell, CompareRow, Layer } from '../api'
import { CandidatePhoto } from './CandidatePhoto'

const specificityLabel: Record<CompareCell['specificity'], string> = { detailed: 'Proposta detalhada', general_mention: 'Menção geral', principle: 'Diretriz geral' }

function SourceLink({ cell }: { cell: CompareCell }) {
  return <a className="source-link" href={`/api/plans/${cell.plan_id}/document#page=${cell.page}`} target="_blank" rel="noreferrer"><FileText aria-hidden="true" />Ver no plano · p. {cell.page}</a>
}

function CellContent({ cell, layer }: { cell: CompareCell; layer: Layer }) {
  const sentenceEnd = layer === 'plain' ? cell.text.search(/[.!?](?:\s|$)/) : -1
  const lead = sentenceEnd >= 0 ? cell.text.slice(0, sentenceEnd + 1) : cell.text
  const detail = sentenceEnd >= 0 ? cell.text.slice(sentenceEnd + 1).trim() : ''
  return <>{layer === 'plain' ? <><p className="takeaway">{lead}</p>{detail ? <p className="cell-text">{detail}</p> : null}</> : <p className="cell-text">{cell.text}</p>}<div className="cell-meta"><SourceLink cell={cell} /><span className={`specificity ${cell.specificity}`}><i />{specificityLabel[cell.specificity]}</span></div></>
}

function CommitmentList({ cells = [], layer }: { cells?: CompareCell[]; layer: Layer }) {
  const [expanded, setExpanded] = useState(false)
  if (!cells.length) return <p className="missing">O plano não traz uma proposta aprovada sobre este tema.</p>
  const visible = expanded ? cells : cells.slice(0, 3)
  return <div className="commitment-list">
    {visible.map((cell, index) => <div className="commitment-item" key={cell.commitment_id}><span className="commitment-number">{index + 1}</span><CellContent cell={cell} layer={layer} /></div>)}
    {cells.length > 3 ? <button className="show-more" aria-expanded={expanded} onClick={() => setExpanded((current) => !current)}>{expanded ? 'Mostrar menos' : `Ver mais ${cells.length - 3} propostas`}</button> : null}
  </div>
}

function TopicIcon({ index }: { index: number }) { return index % 2 === 0 ? <BookOpenText aria-hidden="true" /> : <CheckCircle2 aria-hidden="true" /> }

export function ComparisonTable({ candidates, rows, layer }: { candidates: Candidate[]; rows: CompareRow[]; layer: Layer }) {
  if (!rows.length) return <section className="empty-state"><BookOpenText aria-hidden="true" /><h2>Ainda não há propostas aprovadas nesta área</h2><p>Os planos estão sendo analisados e cada explicação passa por revisão antes de aparecer aqui.</p></section>
  const gridStyle = { '--candidate-count': candidates.length } as CSSProperties
  return <>
    <section className="comparison-desktop" aria-label="Tabela de comparação">
      <div className="candidate-column-headings" style={gridStyle}><span />{candidates.map((candidate, index) => <strong className={`candidate-color-${index}`} key={candidate.id}>{candidate.name} ({candidate.party})</strong>)}</div>
      {rows.map((row, rowIndex) => <article className="comparison-row" style={gridStyle} key={row.topic_id}><h3><TopicIcon index={rowIndex} /><span>{row.topic_label}</span></h3>{candidates.map((candidate) => <div className="comparison-cell" key={candidate.id}><CommitmentList cells={row.cells[candidate.id]} layer={layer} /></div>)}</article>)}
    </section>
    <section className="comparison-mobile" aria-label="Comparação por candidatura">
      <div className="mobile-candidate-snap">{candidates.map((candidate, candidateIndex) => <article className={`mobile-candidate-card candidate-color-${candidateIndex}`} key={candidate.id}><header><CandidatePhoto candidate={candidate} size="small" /><strong>{candidate.name} ({candidate.party})</strong><span>{candidateIndex + 1} / {candidates.length}</span></header>{rows.map((row, rowIndex) => <section className="mobile-topic" key={row.topic_id}><h3><TopicIcon index={rowIndex} />{row.topic_label}{rowIndex === 1 ? <button className="glossary" title="Organizar o acesso para atender primeiro quem mais precisa."><CircleHelp /><span>O que é isso?</span></button> : null}</h3><CommitmentList cells={row.cells[candidate.id]} layer={layer} /></section>)}</article>)}</div>
      <p className="swipe-cue">Deslize para comparar <ArrowRight aria-hidden="true" /></p>
    </section>
  </>
}
