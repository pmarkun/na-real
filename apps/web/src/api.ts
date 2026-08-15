export type Candidate = {
  id: string
  external_id: string
  ballot_number: string
  name: string
  full_name: string
  party: string
  registration_status: string
  photo_url: string | null
  has_plan: boolean
  plan_id: string | null
}

export type Area = { slug: string; label: string; order: number }
export type Layer = 'plain' | 'faithful' | 'original'

export type CompareCell = {
  commitment_id: string
  text: string
  plain_language: string
  faithful_summary: string
  source_excerpt: string
  page: number
  page_end: number
  specificity: 'detailed' | 'general_mention' | 'principle'
  plan_id: string
}

export type CompareRow = {
  topic_id: string
  topic_slug: string
  topic_label: string
  cells: Record<string, CompareCell[]>
}

export type Comparison = {
  area: string
  layer: Layer
  candidates: Candidate[]
  rows: CompareRow[]
}

export type AdminCommitment = {
  id: string
  candidate: string
  party: string
  area: string
  topic_id: string
  topic: string
  plain_language: string
  faithful_summary: string
  source_excerpt: string
  page: number
  page_end: number
  plan_id: string
  specificity: string
  confidence: number
  citation_valid: boolean
  editorial_state: string
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, { credentials: 'include', ...options })
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: 'Erro inesperado' })) as { detail?: string }
    throw new Error(body.detail ?? 'Erro inesperado')
  }
  return response.json() as Promise<T>
}

export const api = {
  candidates: () => request<Candidate[]>('/api/elections/2026/candidates'),
  areas: () => request<Area[]>('/api/areas'),
  compare: (ids: string[], area: string, layer: Layer, differences: boolean) => {
    const params = new URLSearchParams({ area, layer, differences_only: String(differences) })
    ids.forEach((id) => params.append('candidate_ids', id))
    return request<Comparison>(`/api/compare?${params}`)
  },
  login: (password: string) => request<{ authenticated: boolean }>('/api/admin/login', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ password }),
  }),
  session: () => request<{ authenticated: boolean; editor: string }>('/api/admin/session'),
  adminCommitments: (state = 'in_review') => request<AdminCommitment[]>(`/api/admin/commitments?state=${encodeURIComponent(state)}`),
  review: (id: string, payload: Record<string, unknown>) => request<{ id: string; editorial_state: string }>(`/api/admin/commitments/${id}`, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
  }),
}
