import { api } from './client'

export const listEndpoints = async (projectId) =>
  (await api.get('/projects/' + projectId + '/endpoints/')).results
export const getEndpoint = (id) => api.get('/endpoints/' + id + '/')
export const createEndpoint = ({ projectId, ...body }) =>
  api.post('/projects/' + projectId + '/endpoints/', body)
export const updateEndpoint = ({ id, ...body }) => api.patch('/endpoints/' + id + '/', body)
export const deleteEndpoint = (id) => api.delete('/endpoints/' + id + '/')
export const rotateSecret = ({ id, which }) =>
  api.post('/endpoints/' + id + '/rotate-secrets/', { which })
