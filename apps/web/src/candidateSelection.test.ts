import { describe, expect, it } from 'vitest'
import type { Candidate } from './api'
import { pickInitialCandidateIds } from './candidateSelection'

const candidate = (id: string, ballotNumber: string, hasPlan = true): Candidate => ({
  id,
  external_id: ballotNumber,
  ballot_number: ballotNumber,
  name: id.toUpperCase(),
  full_name: id.toUpperCase(),
  party: 'PARTIDO',
  registration_status: '#NE',
  photo_url: null,
  has_plan: hasPlan,
  plan_id: hasPlan ? `plan-${id}` : null,
})

describe('pickInitialCandidateIds', () => {
  const candidates = [
    candidate('lula', '13'),
    candidate('renan', '14'),
    candidate('hertz', '16'),
    candidate('flavio', '22'),
    candidate('zema', '30'),
  ]

  it('mantém Lula e Flávio e sorteia o terceiro entre os demais', () => {
    expect(pickInitialCandidateIds(candidates, () => 0)).toEqual(['lula', 'flavio', 'renan'])
    expect(pickInitialCandidateIds(candidates, () => 0.99)).toEqual(['lula', 'flavio', 'zema'])
  })

  it('ignora candidaturas sem plano', () => {
    const withoutFlavioPlan = candidates.map((item) => item.id === 'flavio' ? { ...item, has_plan: false, plan_id: null } : item)
    expect(pickInitialCandidateIds(withoutFlavioPlan, () => 0)).toEqual(['lula', 'renan', 'hertz'])
  })
})
