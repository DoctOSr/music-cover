/**
 * Lazily fetch audio payloads (waveform peaks + base64 for audition) for a project's stems.
 * Used by 分离台 and RVC 音色; decoding happens only when the user presses play.
 */
import { onBeforeUnmount, reactive, watch, type Ref } from 'vue'
import { clearProjectAudio, loadStemPayload } from './audio'
import { humanizeError } from './errors'
import { t } from './i18n'
import { toast } from './toast'
import type { AudioPayload, Stem } from './types'

export interface StemPayloadEntry {
  status: 'loading' | 'ok' | 'error'
  payload: AudioPayload | null
  peaks: number[]
  error: string
}

const CONCURRENCY = 3

export function useStemPayloads(projectId: Ref<string | null>, stems: Ref<Stem[]>) {
  const entries = reactive<Record<string, StemPayloadEntry>>({})
  let token = 0
  let lastPid: string | null = null
  let disposed = false

  async function fetchOne(pid: string, stem: Stem, myToken: number): Promise<void> {
    const existing = entries[stem.id]
    if (existing && existing.status === 'ok') return
    entries[stem.id] = { status: 'loading', payload: null, peaks: [], error: '' }
    try {
      const payload = await loadStemPayload(pid, stem.id)
      if (disposed || myToken !== token) return
      entries[stem.id] = { status: 'ok', payload, peaks: payload.peaks || [], error: '' }
    } catch (err) {
      if (disposed || myToken !== token) return
      entries[stem.id] = { status: 'error', payload: null, peaks: [], error: humanizeError(err) }
    }
  }

  async function sync(): Promise<void> {
    const pid = projectId.value
    const list = stems.value || []
    const myToken = ++token
    if (lastPid && lastPid !== pid) {
      clearProjectAudio(lastPid)
    }
    lastPid = pid
    const ids = new Set(list.map((s) => s.id))
    for (const key of Object.keys(entries)) {
      if (!ids.has(key)) delete entries[key]
    }
    if (!pid) return
    const queue = list.filter((s) => {
      const e = entries[s.id]
      return !e || e.status === 'error'
    })
    if (!queue.length) return
    // Mark everything that will be fetched so the UI shows skeleton bars immediately.
    for (const s of queue) {
      if (!entries[s.id] || entries[s.id].status !== 'loading') {
        entries[s.id] = { status: 'loading', payload: null, peaks: [], error: '' }
      }
    }
    const worker = async (): Promise<void> => {
      while (queue.length) {
        if (disposed || myToken !== token) return
        const stem = queue.shift()
        if (!stem) return
        await fetchOne(pid, stem, myToken)
      }
    }
    await Promise.all(Array.from({ length: Math.min(CONCURRENCY, queue.length) }, () => worker()))
    if (disposed || myToken !== token) return
    const failed = list.filter((s) => entries[s.id]?.status === 'error')
    if (failed.length) {
      toast.warning(
        t('{n} 条音轨的波形/试听加载失败', { n: failed.length }),
        failed.map((s) => t('「{label}」：{err}', { label: s.label, err: entries[s.id]?.error || t('加载失败') })).join(t('；')),
      )
    }
  }

  async function retry(stem: Stem): Promise<void> {
    const pid = projectId.value
    if (!pid) return
    const myToken = token
    await fetchOne(pid, stem, myToken)
  }

  watch(
    [projectId, () => (stems.value || []).map((s) => s.id).join('|')],
    () => {
      void sync()
    },
    { immediate: true },
  )

  onBeforeUnmount(() => {
    disposed = true
    token++
    // Release compressed payloads of this project when leaving the stage/page; re-fetched on return.
    clearProjectAudio(lastPid)
  })

  return { entries, retry, sync }
}
