import { BookOpen, BriefcaseBusiness, Cpu, GraduationCap, HeartPulse, Landmark, Leaf, Palette, ShieldCheck } from 'lucide-react'

const icons = { visao_geral: Landmark, economia: BriefcaseBusiness, saude: HeartPulse, educacao: GraduationCap, seguranca: ShieldCheck, meio_ambiente: Leaf, cultura: Palette, tecnologia: Cpu } as const

export function AreaIcon({ area }: { area: string }) {
  const Icon = icons[area as keyof typeof icons] ?? BookOpen
  return <Icon aria-hidden="true" />
}
