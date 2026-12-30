const stages = [
  'Package inspection',
  'Vulnerability checks',
  'Suspicious-script review',
]

function wait(milliseconds, signal) {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(resolve, milliseconds)
    signal?.addEventListener('abort', () => {
      window.clearTimeout(timer)
      reject(new DOMException('Demo stopped.', 'AbortError'))
    }, { once: true })
  })
}

/** UI-only progress preview. It never reads or analyzes package contents. */
export async function runAnalysisUiDemo(onStage, signal) {
  for (let index = 0; index < stages.length; index += 1) {
    if (signal?.aborted) throw new DOMException('Demo stopped.', 'AbortError')
    onStage(index)
    await wait(650, signal)
  }

  return { kind: 'demo-complete' }
}
