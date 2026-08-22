import { expect, test, type Page } from '@playwright/test'

const candidates = [
  { id: 'lula', external_id: '13', ballot_number: '13', name: 'LULA', full_name: 'LUIZ INÁCIO LULA DA SILVA', party: 'PT', registration_status: '#NE', photo_url: null, has_plan: true, plan_id: 'plan-lula' },
  { id: 'renan', external_id: '14', ballot_number: '14', name: 'RENAN SANTOS', full_name: 'RENAN SANTOS', party: 'MISSÃO', registration_status: '#NE', photo_url: null, has_plan: true, plan_id: 'plan-renan' },
  { id: 'hertz', external_id: '16', ballot_number: '16', name: 'HERTZ DIAS', full_name: 'HERTZ DIAS', party: 'PSTU', registration_status: '#NE', photo_url: null, has_plan: true, plan_id: 'plan-hertz' },
  { id: 'flavio', external_id: '22', ballot_number: '22', name: 'FLAVIO BOLSONARO', full_name: 'FLAVIO BOLSONARO', party: 'PL', registration_status: '#NE', photo_url: null, has_plan: true, plan_id: 'plan-flavio' },
  { id: 'zema', external_id: '30', ballot_number: '30', name: 'ZEMA', full_name: 'ROMEU ZEMA NETO', party: 'NOVO', registration_status: '#NE', photo_url: null, has_plan: true, plan_id: 'plan-zema' },
]

const areas = [
  { slug: 'visao_geral', label: 'Visão geral', order: 1 },
  { slug: 'economia', label: 'Economia', order: 2 },
  { slug: 'saude', label: 'Saúde', order: 3 },
  { slug: 'educacao', label: 'Educação', order: 4 },
  { slug: 'seguranca', label: 'Segurança', order: 5 },
  { slug: 'meio_ambiente', label: 'Meio ambiente', order: 6 },
  { slug: 'cultura', label: 'Cultura', order: 7 },
  { slug: 'tecnologia', label: 'Tecnologia', order: 8 },
]

function cell(candidate: string, layer: string) {
  return {
    commitment_id: `${candidate}-commitment`,
    text: layer === 'original' ? 'Trecho literal do documento oficial.' : layer === 'faithful' ? 'Resumo fiel da proposta.' : 'A proposta explicada em linguagem simples.',
    plain_language: 'A proposta explicada em linguagem simples.',
    faithful_summary: 'Resumo fiel da proposta.',
    source_excerpt: 'Trecho literal do documento oficial.',
    page: 6,
    page_end: 6,
    specificity: 'detailed',
    plan_id: `plan-${candidate}`,
  }
}

async function mockApi(page: Page) {
  await page.route('**/api/elections/2026/candidates', (route) => route.fulfill({ json: candidates }))
  await page.route('**/api/areas', (route) => route.fulfill({ json: areas }))
  await page.route('**/api/compare?**', (route) => {
    const url = new URL(route.request().url())
    const layer = url.searchParams.get('layer') ?? 'plain'
    const area = url.searchParams.get('area') ?? 'visao_geral'
    const selectedCandidates = url.searchParams.getAll('candidate_ids').map((id) => candidates.find((candidate) => candidate.id === id)).filter(Boolean)
    route.fulfill({ json: {
      area,
      layer,
      candidates: selectedCandidates,
      rows: [
        { topic_id: 'topic-1', topic_slug: 'projeto', topic_label: 'Projeto de país e princípios', cells: { lula: [cell('lula', layer)], renan: [cell('renan', layer)], hertz: [cell('hertz', layer)] } },
        { topic_id: 'topic-2', topic_slug: 'democracia', topic_label: 'Democracia e participação', cells: { lula: [cell('lula', layer)], hertz: [cell('hertz', layer)] } },
      ],
    } })
  })
}

test.beforeEach(async ({ page }) => {
  await mockApi(page)
})

test('explica a metodologia e apresenta autoria e contato', async ({ page }) => {
  await page.goto('/como-funciona')

  await expect(page.getByRole('heading', { name: 'Do PDF oficial à comparação — sem esconder o caminho.' })).toBeVisible()
  await expect(page.getByText('ATENÇÃO: A extração pode errar')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'O que a IA faz — e o que ela não faz' })).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Limites que a gente assume' })).toHaveCount(0)
  await expect(page.getByText('os dez planos foram liberados em lote')).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Pedro Markun' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'pedro@markun.com.br' })).toHaveAttribute('href', 'mailto:pedro@markun.com.br')
  await expect(page.getByRole('link', { name: 'Fork me on GitHub' })).toHaveAttribute('href', 'https://github.com/pmarkun/na-real')
  await expect(page.getByRole('link', { name: 'Revisar' })).toHaveCount(0)
  await expect(page.locator('.site-header nav a[href="/como-funciona"]')).toHaveClass(/active/)
})

test('abre com Lula, Flávio, um terceiro candidato e linguagem simples', async ({ page }) => {
  await page.goto('/comparar')

  const selected = page.locator('.selected-candidate')
  await expect(selected).toHaveCount(3)
  await expect(selected.filter({ hasText: 'LULA' })).toHaveCount(1)
  await expect(selected.filter({ hasText: 'FLAVIO BOLSONARO' })).toHaveCount(1)
  await expect(page.getByRole('button', { name: 'Economia' })).toHaveClass(/active/)
  await expect(page.getByRole('button', { name: 'Visão geral' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Linguagem simples' })).toHaveAttribute('aria-pressed', 'true')
  await expect(page).toHaveURL(/camada=plain/)
})

test('restaura estado, troca camada e filtra tópicos', async ({ page }) => {
  const consoleErrors: string[] = []
  page.on('console', (message) => { if (message.type() === 'error') consoleErrors.push(message.text()) })
  await page.goto('/comparar?candidatos=lula,renan,hertz&area=saude&camada=plain&diferencas=0')

  await expect(page.getByRole('heading', { name: 'Entenda os planos. Compare na real.' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Saúde' })).toHaveClass(/active/)
  await expect(page.locator('.takeaway:visible').first()).toHaveText('A proposta explicada em linguagem simples.')

  await page.getByRole('button', { name: 'Resumo fiel' }).click()
  await expect(page.getByRole('button', { name: 'Resumo fiel' })).toHaveAttribute('aria-pressed', 'true')
  await expect(page.locator('.cell-text:visible').first()).toHaveText('Resumo fiel da proposta.')
  await expect(page).toHaveURL(/camada=faithful/)

  await page.getByLabel('Filtrar por tópico').selectOption('topic-2')
  await expect(page.locator('h3:visible', { hasText: 'Democracia e participação' }).first()).toBeVisible()
  await expect(page.locator('h3:visible', { hasText: 'Projeto de país e princípios' })).toHaveCount(0)
  await expect(page).toHaveURL(/topico=topic-2/)
  expect(consoleErrors).toEqual([])
})

test('fecha o seletor ao adicionar e permite trocar uma candidatura', async ({ page }, testInfo) => {
  await page.goto('/comparar?candidatos=lula,renan,hertz&area=economia&camada=plain&diferencas=0')

  const opener = page.getByRole('button', { name: 'Escolher candidatos' })
  await opener.click()
  const dialog = page.getByRole('dialog', { name: 'Escolher candidatos' })
  await expect(dialog).toBeVisible()
  await expect(page.getByRole('button', { name: 'Fechar seletor de candidatos' })).toBeFocused()
  await page.keyboard.press('Shift+Tab')
  await expect(dialog.getByRole('button', { name: /ZEMA/ })).toBeFocused()

  await dialog.getByRole('button', { name: /ZEMA/ }).click()
  await expect(dialog).toHaveCount(0)
  await expect(opener).toBeFocused()
  await expect(page.locator('.selected-candidate')).toHaveCount(4)
  await expect(page).toHaveURL(/candidatos=lula%2Crenan%2Chertz%2Czema/)
  if (testInfo.project.name === 'mobile') {
    const viewport = page.viewportSize()
    const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth)
    expect(scrollWidth).toBeLessThanOrEqual(viewport?.width ?? 390)
  }

  await opener.click()
  await dialog.getByRole('button', { name: /ZEMA/ }).click()
  await expect(dialog).toBeVisible()
  await expect(page.locator('.selected-candidate')).toHaveCount(3)
  await dialog.getByRole('button', { name: /FLAVIO BOLSONARO/ }).click()
  await expect(dialog).toHaveCount(0)
  await expect(page.locator('.selected-candidate').filter({ hasText: 'FLAVIO BOLSONARO' })).toHaveCount(1)

  await opener.click()
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
  await expect(opener).toBeFocused()
})

test('mantém o fechamento acessível do seletor no mobile', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile', 'Fluxo específico do viewport mobile')
  await page.goto('/comparar?candidatos=lula,renan,hertz&area=economia&camada=plain&diferencas=0')

  await page.getByRole('button', { name: 'Escolher candidatos' }).click()
  const dialog = page.getByRole('dialog', { name: 'Escolher candidatos' })
  const close = page.getByRole('button', { name: 'Fechar seletor de candidatos' })
  await expect(dialog).toBeVisible()
  await expect(close).toBeVisible()
  await expect(dialog).toHaveCSS('transform', 'none')

  const dialogBox = await dialog.boundingBox()
  const closeBox = await close.boundingBox()
  const viewport = page.viewportSize()
  expect(dialogBox?.y).toBeGreaterThanOrEqual(20)
  expect((dialogBox?.y ?? 0) + (dialogBox?.height ?? 0)).toBeLessThanOrEqual(viewport?.height ?? 0)
  expect(closeBox?.y).toBeGreaterThanOrEqual(dialogBox?.y ?? 0)

  await close.click()
  await expect(dialog).toHaveCount(0)
})

test('empilha candidaturas por tópico sem cortar conteúdo no mobile', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile', 'Fluxo específico do viewport mobile')
  await page.goto('/comparar?candidatos=lula,renan,hertz&area=visao_geral&camada=plain&diferencas=0')

  await expect(page.getByRole('button', { name: 'Cultura' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Tecnologia' })).toBeVisible()
  const comparison = page.getByRole('region', { name: 'Comparação por tópico' })
  await expect(comparison.locator('.mobile-topic-comparison')).toHaveCount(2)
  await expect(comparison.locator('.mobile-topic-comparison').first().locator('.mobile-proposal')).toHaveCount(3)
  const viewport = page.viewportSize()
  const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth)
  expect(scrollWidth).toBeLessThanOrEqual(viewport?.width ?? 390)

  const menu = page.getByRole('button', { name: 'Abrir menu' })
  await menu.click()
  await expect(menu).toHaveAttribute('aria-expanded', 'true')
  await expect(page.getByRole('navigation', { name: 'Navegação principal' })).toBeVisible()
})
