import * as http from './http/events'
import * as mock from './mock/events'

// Mock data is ON unless VITE_MOCK_EVENTS=false (set in frontend/.env.local in Phase 8).
export const USE_MOCK_EVENTS = import.meta.env.VITE_MOCK_EVENTS !== 'false'

const impl = USE_MOCK_EVENTS ? mock : http

export const listEvents = (...args) => impl.listEvents(...args)
export const getEvent = (...args) => impl.getEvent(...args)
export const replayEvent = (...args) => impl.replayEvent(...args)
export const getSummary = (...args) => impl.getSummary(...args)
export const getTimeseries = (...args) => impl.getTimeseries(...args)
export const requestDiagnosis = (...args) => impl.requestDiagnosis(...args)
export const getDiagnosis = (...args) => impl.getDiagnosis(...args)

export const sendTestEvent = (...args) => impl.sendTestEvent(...args)
