import { api } from './client'

export const listAuditLog = (projectId, cursor) =>
  api.get('/projects/' + projectId + '/audit-log/' + (cursor ? '?cursor=' + encodeURIComponent(cursor) : ''))
