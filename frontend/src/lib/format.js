const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'medium' })

export const formatDateTime = (iso) => (iso ? dateTime.format(new Date(iso)) : '-')

function span(seconds) {
  if (seconds < 60) return seconds + ' s'
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return minutes + ' min'
  const hours = Math.round(minutes / 60)
  if (hours < 48) return hours + ' h'
  return Math.round(hours / 24) + ' d'
}

export function timeAgo(iso, now = Date.now()) {
  if (!iso) return '-'
  const seconds = Math.round((now - new Date(iso).getTime()) / 1000)
  if (seconds < 0) return 'in ' + span(-seconds)
  if (seconds < 5) return 'just now'
  return span(seconds) + ' ago'
}

export const formatBytes = (bytes) => (bytes < 1024 ? bytes + ' B' : (bytes / 1024).toFixed(1) + ' KB')

export function formatDuration(ms) {
  if (ms === null || ms === undefined) return '-'
  return ms >= 1000 ? (ms / 1000).toFixed(1) + ' s' : ms + ' ms'
}
