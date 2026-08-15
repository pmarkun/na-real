# Instruções do projeto Na Real

Estas regras complementam as instruções globais da máquina.

## Escopo do MVP

- Trabalhar apenas com candidaturas à Presidência do Brasil em 2026.
- Usar nomes, partidos, fotos e propostas oficiais do TSE.
- Exibir de 2 a 4 candidaturas por comparação.
- Publicar apenas itens aprovados no painel editorial.
- Manter o acompanhamento pós-eleição fora do MVP.

## Arquitetura

- Preserve a separação `apps/web` (React/Vite) e `apps/api` (FastAPI).
- Use Python via `uv`; nunca use `pip` diretamente.
- O banco local é SQLite, gerenciado exclusivamente por migrações Alembic.
- Todo acesso a LLM passa pela interface `LlmProvider`; código de domínio não pode importar SDK de provedor.
- O adaptador funcional inicial é Gemini, selecionado por `LLM_PROVIDER=gemini`.
- Nunca publique saída do LLM sem validação estrutural, conferência da citação e aprovação editorial.

## Dados e neutralidade

- Preserve o PDF original, seu URL oficial, hash e data de sincronização.
- Não invente metas, prazos, custos, causalidade ou juízos de viabilidade.
- Quando o plano não disser algo, registre ausência; não complete por conhecimento externo.
- A linguagem simples deve reduzir jargão sem mudar agente, ação, objeto, condição, prazo ou intensidade.
- Cores de coluna são auxiliares de navegação e não podem reproduzir identidade partidária.

## Segurança

- `.env`, banco, downloads e uploads locais nunca entram no Git.
- Não imprima chaves, senhas ou conteúdo do `.env` em logs e saídas de testes.
- Rotas editoriais exigem sessão autenticada; toda mutação registra auditoria.

## Verificação

- Use `nix develop --command ...` quando executar ferramentas do projeto.
- Antes de finalizar mudanças, rode `just check` ou explique precisamente o que ainda não existe/falhou.
- Para UI, valide desktop e mobile e compare visualmente com `docs/design/`.

