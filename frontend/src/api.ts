import { useQuery } from '@tanstack/react-query'
import { createContext, useContext } from 'react'
import type { Account, Dataset, Experiment } from './types'

export const apiBase = import.meta.env.VITE_API_URL?.replace(/\/$/, '') || '/api'
export const apiDocs = apiBase + '/docs'

function detailMessage(detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((item) => item.msg).join(' ')
  return 'The service could not finish this request.'
}

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message) }
}

export async function request<T>(path: string, token = '', options: RequestInit = {}, blob = false): Promise<T> {
  const headers = new Headers(options.headers)
  if (!(options.body instanceof FormData) && options.body) headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', 'Bearer ' + token)
  const response = await fetch(apiBase + path, { ...options, headers })
  if (!response.ok) {
    const message = await response.json().catch(() => null)
    throw new ApiError(detailMessage(message?.detail), response.status)
  }
  if (response.status === 204) return undefined as T
  return blob ? response.blob() as Promise<T> : response.json() as Promise<T>
}

export function json(method: string, body?: unknown): RequestInit {
  return { method, body: body === undefined ? undefined : JSON.stringify(body) }
}

export function fileBody(file: File) {
  const form = new FormData()
  form.set('file', file)
  return { method: 'POST', body: form }
}

export async function download(path: string, token: string, name: string) {
  saveBlob(await request<Blob>(path, token, {}, true), name)
}

export function saveBlob(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = name
  anchor.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export const Session = createContext<{ token: string; account: Account; signIn: (account: Account) => void;
  signOut: () => Promise<void> } | null>(null)

export function useSession() {
  const session = useContext(Session)
  if (!session) throw new Error('Workspace session is missing.')
  return session
}

export function useResource<T>(path: string, enabled = true, interval?: number) {
  const { token } = useSession()
  return useQuery({ queryKey: [token, path], queryFn: () => request<T>(path, token),
    enabled, refetchInterval: interval })
}

export const useDatasets = () => useResource<Dataset[]>('/datasets')
export const useExperiments = () => useResource<Experiment[]>('/experiments')
export function useDatasetOptions(version: string) {
  const list = useDatasets()
  const known = list.data?.some((item) => item.version_id === version)
  const previous = useResource<Dataset>('/datasets/versions/' + version, Boolean(version && list.data && !known))
  const data = previous.data && !known ? [previous.data, ...(list.data || [])] : list.data
  return { ...list, data, error: list.error || previous.error, isError: list.isError || previous.isError }
}
export const asLabel = (value: string) => value.replaceAll('_', ' ').replace(/\b\w/g, (m) => m.toUpperCase())
export const humanNumber = (value: number | null | undefined) => value == null ? '—' :
  new Intl.NumberFormat(undefined, { maximumFractionDigits: 3 }).format(value)
export const errorText = (error: unknown) => error instanceof Error ? error.message : 'Something went wrong.'
