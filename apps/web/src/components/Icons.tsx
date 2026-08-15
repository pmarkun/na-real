import { BookOpen, BriefcaseBusiness, GraduationCap, HeartPulse, Landmark, Leaf, ShieldCheck } from 'lucide-react'

const icons = { visao_geral: Landmark, economia: BriefcaseBusiness, saude: HeartPulse, educacao: GraduationCap, seguranca: ShieldCheck, meio_ambiente: Leaf } as const

export function AreaIcon({ area }: { area: string }) {
  const Icon = icons[area as keyof typeof icons] ?? BookOpen
  return <Icon aria-hidden="true" />
}

