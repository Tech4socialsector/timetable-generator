import { onBeforeUnmount, ref, watch } from 'vue'
import { call } from 'frappe-ui'
import { getSocket } from '@/socket'

// Live progress of a generation run: socket events with a polling fallback.
export function useProgress(versionRef, onDone) {
  const state = ref(null)
  let timer = null
  let socket = null
  let room = null // the version whose realtime room this page joined

  // Progress is sent only to the version's room; the server checks the user may read the version.
  const subscribe = () => room && socket?.emit('doc_subscribe', 'TT Version', room)

  const handler = (data) => {
    if (data?.version !== versionRef.value) return
    state.value = { ...(state.value || {}), progress: data, run_status: data.run_status || state.value?.run_status }
    if (data.stage === 'done') finish()
  }

  async function poll() {
    if (!versionRef.value) return
    try {
      const r = await call('timetable_app.api.scheduler.get_progress', { version: versionRef.value })
      state.value = r
      if (!['Queued', 'Running'].includes(r.run_status)) finish()
    } catch {
      /* keep polling */
    }
  }

  function start() {
    stop()
    if (!versionRef.value) return
    poll()
    timer = setInterval(poll, 4000)
    try {
      socket = getSocket()
      room = versionRef.value
      socket.on('tt_progress', handler)
      socket.on('connect', subscribe) // rooms are lost on reconnect
      subscribe()
    } catch {
      socket = null
    }
  }
  function stop() {
    clearInterval(timer)
    timer = null
    socket?.off('tt_progress', handler)
    socket?.off('connect', subscribe)
    if (room) socket?.emit('doc_unsubscribe', 'TT Version', room)
    room = null
  }
  function finish() {
    const v = versionRef.value
    stop()
    onDone?.(v)
  }

  watch(versionRef, start, { immediate: true })
  onBeforeUnmount(stop)
  return state
}
