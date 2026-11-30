import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError } from '../api/client'
import * as auditApi from '../api/audit'
import * as endpointsApi from '../api/endpoints'
import * as eventsApi from '../api/events'
import * as feedbackApi from '../api/feedback'
import * as projectsApi from '../api/projects'

const IS_TEST = import.meta.env.MODE === 'test'
export const POLL_FEED_MS = 10000
export const POLL_EVENT_MS = IS_TEST ? 50 : 5000
export const POLL_DIAGNOSIS_MS = IS_TEST ? 50 : 2000
const ACTIVE_STATUSES = ['pending', 'retrying', 'in_progress']
const RANGE_MS = { '24h': 86400000, '7d': 7 * 86400000, '30d': 30 * 86400000 }

export const keys = {
  projects: ['projects'],
  project: (id) => ['projects', id],
  endpoints: (projectId) => ['projects', projectId, 'endpoints'],
  endpoint: (id) => ['endpoints', id],
  events: (projectId) => ['projects', projectId, 'events'],
  eventList: (projectId, filters) => ['projects', projectId, 'events', 'list', filters],
  event: (id) => ['events', id],
  summary: (projectId, range) => ['projects', projectId, 'summary', range],
  timeseries: (projectId, range) => ['projects', projectId, 'timeseries', range],
  diagnosis: (id) => ['events', id, 'diagnosis'],
}

// ---- projects ----------------------------------------------------------------------------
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

// ---- endpoints ---------------------------------------------------------------------------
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

// ---- events ------------------------------------------------------------------------------
// The range filter is converted to an absolute time when the request is made, so the query key
// stays stable ('7d') instead of changing every render.
export function rangeToFrom(range) {
  return RANGE_MS[range] ? new Date(Date.now() - RANGE_MS[range]).toISOString() : undefined
}

export function useEventsInfinite(projectId, filters) {
  return useInfiniteQuery({
    queryKey: keys.eventList(projectId, filters),
    queryFn: ({ pageParam }) =>
      eventsApi.listEvents(projectId, {
        status: filters.status,
        endpoint: filters.endpoint,
        q: filters.q,
        from: rangeToFrom(filters.range),
        cursor: pageParam,
        limit: 25,
      }),
    initialPageParam: undefined,
    getNextPageParam: (lastPage) => lastPage.next || undefined,
    refetchInterval: POLL_FEED_MS, // pauses automatically while the tab is in the background
  })
}

export const useRecentEvents = (projectId) =>
  useQuery({
    queryKey: [...keys.events(projectId), 'recent'],
    queryFn: () => eventsApi.listEvents(projectId, { limit: 10 }),
    refetchInterval: POLL_FEED_MS,
  })

export const useEvent = (id) =>
  useQuery({
    queryKey: keys.event(id),
    queryFn: () => eventsApi.getEvent(id),
    refetchInterval: (query) =>
      query.state.data && ACTIVE_STATUSES.includes(query.state.data.status) ? POLL_EVENT_MS : false,
  })

export function useReplay() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, confirm }) => eventsApi.replayEvent(id, confirm ? { confirm: true } : {}),
    onMutate: async ({ id }) => {
      await queryClient.cancelQueries({ queryKey: keys.event(id), exact: true })
      const previous = queryClient.getQueryData(keys.event(id))
      if (previous) {
        queryClient.setQueryData(keys.event(id), {
          ...previous,
          status: 'pending',
          next_attempt_at: new Date().toISOString(),
        })
      }
      return { previous }
    },
    onError: (error, variables, context) => {
      if (context && context.previous) queryClient.setQueryData(keys.event(variables.id), context.previous)
    },
    onSettled: (data, error, variables) => {
      queryClient.invalidateQueries({ queryKey: keys.event(variables.id), exact: true })
      queryClient.invalidateQueries({ queryKey: keys.events(variables.projectId) })
      queryClient.invalidateQueries({ queryKey: ['projects', variables.projectId, 'summary'] })
    },
  })
}

export const useSendTestEvent = (projectId) => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (endpointId) => eventsApi.sendTestEvent(endpointId, projectId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: keys.events(projectId) })
      queryClient.invalidateQueries({ queryKey: ['projects', projectId, 'summary'] })
    },
  })
}

// ---- dashboard ---------------------------------------------------------------------------
export const useSummary = (projectId, range) =>
  useQuery({
    queryKey: keys.summary(projectId, range),
    queryFn: () => eventsApi.getSummary(projectId, range),
    refetchInterval: POLL_FEED_MS,
  })

export const useTimeseries = (projectId, range) =>
  useQuery({
    queryKey: keys.timeseries(projectId, range),
    queryFn: () => eventsApi.getTimeseries(projectId, range),
    refetchInterval: POLL_FEED_MS,
  })

// ---- diagnosis ---------------------------------------------------------------------------
export const useDiagnosis = (eventId, enabled) =>
  useQuery({
    queryKey: keys.diagnosis(eventId),
    enabled,
    queryFn: async () => {
      try {
        return await eventsApi.getDiagnosis(eventId)
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) return null // none requested yet
        throw error
      }
    },
    refetchInterval: (query) =>
      query.state.data && query.state.data.status === 'pending' ? POLL_DIAGNOSIS_MS : false,
  })

export function useRequestDiagnosis() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: eventsApi.requestDiagnosis,
    onSuccess: (data, eventId) => queryClient.setQueryData(keys.diagnosis(eventId), data),
  })
}

// ---- feedback and audit ------------------------------------------------------------------
export const useSendFeedback = () => useMutation({ mutationFn: feedbackApi.sendFeedback })

export const useAuditLog = (projectId) =>
  useInfiniteQuery({
    queryKey: ['projects', projectId, 'audit'],
    queryFn: ({ pageParam }) => auditApi.listAuditLog(projectId, pageParam),
    initialPageParam: undefined,
    getNextPageParam: (lastPage) => lastPage.next || undefined,
  })
