import { useEffect, useRef } from 'react'
import { Check, X } from 'lucide-react'
import type { Candidate } from '../api'
import { CandidatePhoto } from './CandidatePhoto'

interface CandidatePickerDialogProps {
  candidates: Candidate[]
  selectedIds: string[]
  onClose: () => void
  onToggle: (id: string) => void
}

export function CandidatePickerDialog({ candidates, selectedIds, onClose, onToggle }: CandidatePickerDialogProps) {
  const dialogRef = useRef<HTMLElement>(null)
  const closeButtonRef = useRef<HTMLButtonElement>(null)
  const selectedSet = new Set(selectedIds)

  useEffect(() => {
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    closeButtonRef.current?.focus()

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose()
      if (event.key !== 'Tab') return

      const focusable = dialogRef.current?.querySelectorAll<HTMLElement>('button:not(:disabled)')
      if (!focusable?.length) return
      const first = focusable[0]
      const last = focusable[focusable.length - 1]
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => {
      window.removeEventListener('keydown', handleKeyDown)
      document.body.style.overflow = previousOverflow
    }
  }, [onClose])

  function chooseCandidate(candidate: Candidate) {
    const isSelected = selectedSet.has(candidate.id)
    const cannotRemove = isSelected && selectedIds.length <= 2
    const cannotAdd = !isSelected && selectedIds.length >= 4
    if (!candidate.has_plan || cannotRemove || cannotAdd) return

    onToggle(candidate.id)
    if (!isSelected) onClose()
  }

  return (
    <div className="candidate-dialog-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
      <section ref={dialogRef} className="candidate-dialog" role="dialog" aria-modal="true" aria-labelledby="candidate-dialog-title">
        <header className="candidate-dialog-header">
          <div>
            <h2 id="candidate-dialog-title">Escolher candidatos</h2>
            <p>Compare de 2 a 4 candidaturas.</p>
          </div>
          <div className="candidate-dialog-actions">
            <span>{selectedIds.length} de 4</span>
            <button ref={closeButtonRef} type="button" aria-label="Fechar seletor de candidatos" onClick={onClose}><X /></button>
          </div>
        </header>

        <div className="candidate-options">
          {candidates.map((candidate) => {
            const isSelected = selectedSet.has(candidate.id)
            const cannotRemove = isSelected && selectedIds.length <= 2
            const cannotAdd = !isSelected && selectedIds.length >= 4
            const unavailable = !candidate.has_plan || cannotRemove || cannotAdd
            const status = !candidate.has_plan
              ? 'Sem plano disponível'
              : cannotRemove
                ? 'Mínimo de 2 selecionadas'
                : cannotAdd
                  ? 'Retire uma para trocar'
                  : isSelected
                    ? 'Selecionada · toque para retirar'
                    : 'Toque para comparar'

            return (
              <button
                className={isSelected ? 'candidate-option selected' : 'candidate-option'}
                type="button"
                key={candidate.id}
                disabled={!candidate.has_plan}
                aria-disabled={unavailable}
                aria-pressed={isSelected}
                onClick={() => chooseCandidate(candidate)}
              >
                <CandidatePhoto candidate={candidate} size="small" />
                <span className="candidate-option-copy">
                  <strong>{candidate.name}</strong>
                  <small>{candidate.party} · {status}</small>
                </span>
                <span className="candidate-option-check" aria-hidden="true">{isSelected ? <Check /> : null}</span>
              </button>
            )
          })}
        </div>
      </section>
    </div>
  )
}
