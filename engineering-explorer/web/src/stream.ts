export type Task = {
  type: 'node'
  node: string
  status: 'running' | 'completed' | 'failed'
  ms?: number
  update?: Record<string, unknown>
}

type Failure = {type:'error', category:string, message:string}
type Completion<T> = {type:'complete', proposal:T, execution_id:string, planner:string,
  model:string, generated_at:string, elapsed_ms:number}

export async function* stream<T>(url: string, body: object, signal: AbortSignal) {
  const response = await fetch(url, {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify(body), signal
  })
  if (!response.ok || !response.body) {
    const error = await response.json().catch(() => null)
    if (error?.type === 'error' && error.category) {
      yield error as Failure
      return
    }
    throw new Error('Proposal unavailable. Check the local API.')
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  try {
    while (true) {
      const {done, value} = await reader.read()
      if (done) throw new Error('Execution stream closed before completion.')
      buffer += value
      let boundary
      while ((boundary = buffer.indexOf('\n\n')) >= 0) {
        const frame = buffer.slice(0, boundary)
        buffer = buffer.slice(boundary + 2)
        if (frame.startsWith('data: ')) {
          yield JSON.parse(frame.slice(6)) as Task | Completion<T> | {type:'cancelled'} | Failure
        }
      }
    }
  } finally {
    await reader.cancel().catch(() => {})
  }
}
