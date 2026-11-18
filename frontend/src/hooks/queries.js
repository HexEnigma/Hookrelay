import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import * as endpointsApi from '../api/endpoints'
import * as projectsApi from '../api/projects'

export const keys = {
  projects: ['projects'],
  project: (id) => ['projects', id],
  endpoints: (projectId) => ['projects', projectId, 'endpoints'],
  endpoint: (id) => ['endpoints', id],
}

export const useProjects = () => useQuery({ queryKey: keys.projects, queryFn: projectsApi.listProjects })

export const useProject = (id) =>
  useQuery({ queryKey: keys.project(id), queryFn: () => projectsApi.getProject(id), enabled: Boolean(id) })

export function useCreateProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: projectsApi.createProject,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.projects }),
  })
}

export function useUpdateProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: projectsApi.updateProject,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.projects }),
  })
}

export function useDeleteProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: projectsApi.deleteProject,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.projects }),
  })
}

export const useEndpoints = (projectId) =>
  useQuery({ queryKey: keys.endpoints(projectId), queryFn: () => endpointsApi.listEndpoints(projectId) })

export const useEndpoint = (id) =>
  useQuery({ queryKey: keys.endpoint(id), queryFn: () => endpointsApi.getEndpoint(id) })

export function useCreateEndpoint(projectId) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (body) => endpointsApi.createEndpoint({ projectId, ...body }),
    gcTime: 0, // do not keep one-time secrets in memory
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.endpoints(projectId) }),
  })
}

export function useUpdateEndpoint() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: endpointsApi.updateEndpoint,
    gcTime: 0,
    onSuccess: (data) => {
      const { secrets, ...endpoint } = data // eslint-disable-line no-unused-vars
      queryClient.setQueryData(keys.endpoint(endpoint.id), endpoint)
      queryClient.invalidateQueries({ queryKey: keys.endpoints(endpoint.project_id) })
    },
  })
}

export function useDeleteEndpoint(projectId) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: endpointsApi.deleteEndpoint,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.endpoints(projectId) }),
  })
}

export const useRotateSecret = () =>
  useMutation({ mutationFn: endpointsApi.rotateSecret, gcTime: 0 })
