import type { Candidate } from './api'

const INITIAL_CANDIDATE_NUMBERS = ['13', '22']

export function pickInitialCandidateIds(candidates: Candidate[], random = Math.random): string[] {
  const eligible = candidates.filter((candidate) => candidate.has_plan)
  const selected = INITIAL_CANDIDATE_NUMBERS
    .map((number) => eligible.find((candidate) => candidate.ballot_number === number))
    .filter((candidate): candidate is Candidate => Boolean(candidate))

  const randomPool = eligible.filter((candidate) => !selected.some((item) => item.id === candidate.id))
  if (randomPool.length > 0) {
    const randomIndex = Math.min(Math.floor(random() * randomPool.length), randomPool.length - 1)
    selected.push(randomPool[randomIndex])
  }

  for (const candidate of eligible) {
    if (selected.length >= 3) break
    if (!selected.some((item) => item.id === candidate.id)) selected.push(candidate)
  }

  return selected.slice(0, 3).map((candidate) => candidate.id)
}
