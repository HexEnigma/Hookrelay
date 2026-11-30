import { api } from './client'

export const sendFeedback = (body) => api.post('/feedback/', body)
