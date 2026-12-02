export type Mode = 'mock' | 'api'

export interface Connection {
  mode: Mode
  baseUrl: string
}
