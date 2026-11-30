import { api } from '../client'

function query(params) {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') search.set(key, value)
  })
  const text = search.toString()
  return text ? '?' + text : ''
}

export const listEvents = (projectId, params = {}) =>
  api.get('/projects/' + projectId + '/events/' + query(params))
export const getEvent = (id) => api.get('/events/' + id + '/')
export const replayEvent = (id, body = {}) => api.post('/events/' + id + '/replay/', body)
export const getSummary = (projectId, range) =>
  api.get('/projects/' + projectId + '/dashboard/summary/' + query({ range }))
export const getTimeseries = (projectId, range) =>
  api.get('/projects/' + projectId + '/dashboard/timeseries/' + query({ range }))
export const requestDiagnosis = (id) => api.post('/events/' + id + '/diagnosis/')
export const getDiagnosis = (id) => api.get('/events/' + id + '/diagnosis/')

export const sendTestEvent = (endpointId) => api.post('/endpoints/' + endpointId + '/send-test/')
