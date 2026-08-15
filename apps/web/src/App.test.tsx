import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import App from './App'

vi.stubGlobal('fetch', vi.fn((url: string) => Promise.resolve({ ok: true, json: () => Promise.resolve(url.includes('/candidates') ? [] : []) })) as unknown as typeof fetch)

describe('Na Real', () => {
  it('renders the approved primary promise', () => {
    window.history.replaceState({}, '', '/comparar')
    render(<App />)
    expect(screen.getByRole('heading', { name: 'Entenda os planos. Compare na real.' })).toBeInTheDocument()
  })
})

