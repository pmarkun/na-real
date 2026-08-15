import type { Candidate } from '../api'

export function CandidatePhoto({ candidate, size = 'medium' }: { candidate: Candidate; size?: 'small' | 'medium' }) {
  const initials = candidate.name.split(' ').slice(0, 2).map((part) => part[0]).join('')
  return candidate.photo_url
    ? <img className={`candidate-photo ${size}`} src={candidate.photo_url} alt={`Foto oficial de ${candidate.name}`} />
    : <span className={`candidate-photo fallback ${size}`} aria-hidden="true">{initials}</span>
}

