import { api } from './client'

export const listProjects = async () => (await api.get('/projects/')).results
export const getProject = (id) => api.get('/projects/' + id + '/')
export const createProject = (body) => api.post('/projects/', body)
export const updateProject = ({ id, ...body }) => api.patch('/projects/' + id + '/', body)
export const deleteProject = (id) => api.delete('/projects/' + id + '/')
