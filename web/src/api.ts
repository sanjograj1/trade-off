export interface Rules { cut: number; weights: Record<string, number>; ward_limit: number; program_limit: number; keep_programs: string[]; keep_wards: string[]; keep_projects: number[] }
export interface Line { id: number; title: string; program: string; category: string; cost: number; status: 'kept' | 'delayed' | 'cut'; delay: number; years: number[] }
export interface Result { total: number; available: number; spent: number; kept: number; small: number; changed: Line[]; programs: { name: string; lost: number; share: number }[] }
export interface WhatIf { project: Line; extra_money: number; impossible: string | null; swap: { worse_off: Line[]; better_off: Line[]; harm: number; tie: boolean } | null }
export interface Start { rules: Rules; samples: string[]; live: boolean; projects: Record<string, string>; wards: Record<string, string> }
export interface Reply { changes: string[]; unclear: string; rules: Rules }

export async function call<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined)
  const data = await response.json()
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'That did not work. Check the rules and try again.')
  return data
}

/** Amounts arrive in thousands of dollars. */
export const money = (thousands: number) => {
  const m = thousands / 1000
  return m >= 1000 ? `$${(m / 1000).toFixed(1)} billion` : `$${m >= 10 ? Math.round(m) : m.toFixed(1)} million`
}
