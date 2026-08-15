from __future__ import annotations

AREAS: list[dict[str, str | int]] = [
    {"slug": "visao_geral", "label": "Visão geral", "order": 0},
    {"slug": "economia", "label": "Economia", "order": 10},
    {"slug": "saude", "label": "Saúde", "order": 20},
    {"slug": "educacao", "label": "Educação", "order": 30},
    {"slug": "seguranca", "label": "Segurança", "order": 40},
    {"slug": "meio_ambiente", "label": "Meio ambiente", "order": 50},
    {"slug": "trabalho_renda", "label": "Trabalho e renda", "order": 60},
    {"slug": "infraestrutura", "label": "Infraestrutura", "order": 70},
    {"slug": "assistencia_social", "label": "Assistência social", "order": 80},
    {"slug": "direitos_cidadania", "label": "Direitos e cidadania", "order": 90},
    {"slug": "gestao_publica", "label": "Gestão pública", "order": 100},
    {"slug": "relacoes_exteriores_defesa", "label": "Relações exteriores", "order": 110},
    {"slug": "outros", "label": "Outros", "order": 120},
]

AREA_SLUGS = {str(area["slug"]) for area in AREAS}
