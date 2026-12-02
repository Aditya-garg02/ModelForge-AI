import { describe, expect, it, vi } from 'vitest'
import { asLabel, fileBody, humanNumber, json, request } from './api'

describe('workspace API', () => {
  it('sends an authenticated JSON request', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(new Response('{"value":42}', { status: 200 }))
    try {
      await expect(request('/predict', 'session', json('POST', { value: 3 }))).resolves.toEqual({ value: 42 })
      const [url, options] = fetchMock.mock.calls[0]
      expect(url).toBe('/api/predict')
      expect(new Headers(options?.headers).get('Authorization')).toBe('Bearer session')
      expect(new Headers(options?.headers).get('Content-Type')).toBe('application/json')
    } finally { fetchMock.mockRestore() }
  })
  it('lets fetch set the multipart boundary and surfaces server validation messages', async () => {
    const mock = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(new Response('{"detail":"Missing field"}', { status: 422 }))
    try {
      await expect(request('/datasets', 'session', fileBody(new File(['x'], 'x.csv')))).rejects.toThrow('Missing field')
      expect(new Headers(mock.mock.calls[0][1]?.headers).has('Content-Type')).toBe(false)
    } finally { mock.mockRestore() }
  })
  it('humanizes API labels and handles unavailable metrics', () => {
    expect(asLabel('f1_macro')).toBe('F1 Macro')
    expect(humanNumber(null)).toBe('—')
  })
})
