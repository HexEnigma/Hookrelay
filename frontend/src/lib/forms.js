import { ApiError } from '../api/client'

// Returns true when at least one server error was attached to a known form field.
export function applyServerErrors(error, setError, knownFields) {
  if (!(error instanceof ApiError)) return false
  let applied = false
  for (const [field, messages] of Object.entries(error.fields)) {
    if (knownFields.includes(field)) {
      setError(field, { type: 'server', message: messages[0] })
      applied = true
    }
  }
  return applied
}
