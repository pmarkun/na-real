# Na Real

Ferramenta web local para comparar, em linguagem simples, os planos de governo das candidaturas à Presidência do Brasil em 2026. Cada explicação pública aponta para o trecho e a página do documento oficial do TSE.

O MVP está funcional: sincroniza dados reais do TSE, extrai PDFs por página, usa Gemini com saída estruturada, valida citações literalmente, oferece revisão editorial e publica somente compromissos aprovados no comparador responsivo.

- Especificação: [docs/ESPECIFICACAO.md](docs/ESPECIFICACAO.md)
- Conceito desktop: [docs/design/comparador-desktop.png](docs/design/comparador-desktop.png)
- Conceito mobile: [docs/design/comparador-mobile.png](docs/design/comparador-mobile.png)

## Requisitos

- Nix com flakes habilitados;
- uma `GEMINI_API_KEY` para processar novos planos;
- Google Chrome disponível no `PATH` para os testes Playwright.

Python, Node, pnpm, uv, SQLite, Poppler e Tesseract vêm do ambiente Nix do projeto.

## Subir localmente

Se você já tem um `.env` com a chave Gemini, preserve-o. Caso contrário:

```bash
cp .env.example .env
```

Preencha ao menos `GEMINI_API_KEY`. Para usar o painel editorial fora de uma máquina estritamente local, defina também valores fortes para `ADMIN_PASSWORD` e `SESSION_SECRET`.

Depois execute:

```bash
nix develop
just bootstrap
just db-migrate
just dev
```

Abra:

- comparador: `http://localhost:5173/comparar`
- painel editorial: `http://localhost:5173/admin`
- documentação da API: `http://localhost:8000/docs`

Em desenvolvimento, se `ADMIN_PASSWORD` estiver vazio ou ausente, a senha local é `admin-local`. Esse padrão nunca deve ser usado em produção.

Se a porta 8000 já estiver ocupada, mantenha frontend e API sincronizados assim:

```bash
API_PORT=8001 just dev
```

## Importar e analisar planos reais

Com a chave Gemini configurada:

```bash
# Baixa candidaturas presidenciais, fotos e planos disponíveis no TSE
just sync-tse

# Extrai os PDFs pendentes e gera compromissos estruturados
just parse-plans

# Faz uma prévia exaustiva de uma candidatura sem alterar o conteúdo publicado
just preview-plan --candidate LULA

# Gera prévias retomáveis dos dez planos, sem alterar o comparador público
just preview-all

# Importa os checkpoints, alinha temas e troca a versão pública atomicamente
just parse-plans
just release-extraction

# Tenta corrigir citações que não foram encontradas literalmente
just repair-citations

# Alinha compromissos equivalentes aos mesmos tópicos editoriais
just align-topics
```

O parser trabalha em lotes de páginas focais, com páginas vizinhas apenas como contexto,
e aceita zero, um ou muitos compromissos atômicos por página. Checkpoints versionados em
`data/checkpoints/` permitem retomar uma execução interrompida. O contrato classifica base
temporal e especificidade; a consolidação aceita somente compromissos futuros ou em
continuidade, com ação operacional detalhada. Ele usa OCR como fallback, registra hashes e
auditoria e deixa resultados novos em revisão. Citações inexistentes ou páginas inválidas
não podem ser aprovadas. As prévias ficam em `data/previews/` sem modificar a versão pública.
`release-extraction` só troca a geração aprovada se todos os planos tiverem itens válidos e
todos os temas tiverem sido alinhados.

Para uma avaliação local inicial dos itens cuja citação já foi validada:

```bash
just approve-valid
```

Esse comando é uma conveniência para a demonstração local e registra o ator `codex-local-review`. Em uso editorial real, revise os itens em `/admin` antes de aprová-los.

## Provedores de LLM

O pipeline depende da interface interna `LLMProvider`, e não de SDK ou plugin da OpenAI. O adaptador funcional do MVP é Gemini:

```dotenv
LLM_PROVIDER=gemini
LLM_MODEL=gemini-2.5-flash
GEMINI_API_KEY=
```

Outro provedor pode ser adicionado como novo adaptador sem mudar o banco, o pipeline ou o frontend. Um nome desconhecido falha com mensagem explícita.

## Dados e segurança

- `.env`, banco, PDFs, fotos e artefatos de processamento ficam fora do Git.
- A API pública retorna apenas conteúdo com estado `approved`.
- O painel usa cookie assinado, `HttpOnly` e `SameSite=Strict`, além de limite de tentativas de login.
- A chave Gemini é enviada em header e nunca deve aparecer em logs, URLs, fixtures ou commits.
- A fonte oficial é preservada e pode ser aberta diretamente na página citada.

Os arquivos locais ficam em `data/`. Para backup, copie o banco SQLite e os diretórios de documentos e mídia juntos.

## Contêiner e Railway

O `Dockerfile` gera um único serviço: compila o React e o FastAPI serve a SPA, a API,
as fotos e os PDFs. Em produção, configure um volume persistente montado em `/data` e:

```dotenv
APP_ENV=production
DATA_DIR=/data
DATABASE_URL=sqlite:////data/na-real.db
ADMIN_PASSWORD=uma-senha-forte
SESSION_SECRET=um-segredo-aleatorio-longo
```

O entrypoint aplica as migrações e, quando existir `/data/seed-data.tar.gz` mais novo,
extrai esse pacote antes de iniciar a API. Assim banco, fotos e PDFs podem ser enviados ao
volume sem entrar na imagem ou no Git. `railway.json` configura build pelo Dockerfile,
health check em `/api/health` e reinício em caso de falha.

## Comandos úteis

```bash
just db-migrate             # aplica migrações Alembic
just revalidate-citations   # revalida citações já persistidas
just smoke-gemini           # chamada externa opt-in ao Gemini
just check                  # lint, tipos, testes, build e Playwright
```

`just check` usa provedor falso e respostas simuladas no frontend: não acessa a rede e não depende da chave real. O smoke externo fica separado de propósito.

## Stack

- React, TypeScript e Vite;
- Python 3.12, FastAPI, Pydantic, SQLAlchemy e Alembic, gerenciados por uv;
- SQLite;
- interface própria de provedores LLM com Gemini;
- dados oficiais do Portal de Dados Abertos do TSE;
- Nix e `just` para operação reproduzível.
