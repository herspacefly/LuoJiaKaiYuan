import { useQuery, useQueryClient } from '@tanstack/react-query'
import type { components } from './api-schema'

let csrf = ''
export function setCsrf(value: string) { csrf = value }
export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch('/api/v1' + path, {
    method, credentials: 'same-origin', headers: {
      ...(body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(method === 'GET' ? {} : { 'X-CSRF-Token': csrf }),
    }, body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body),
  })
  if (!response.ok) {
    const data = await response.json().catch(() => ({ detail: '服务暂时无法连接' }))
    throw new Error(Array.isArray(data.detail) ? data.detail.map((x: { loc: string[]; msg: string }) => x.loc.slice(1).join('.') + ': ' + x.msg).join('；') : data.detail || '请求失败')
  }
  return response.json()
}
export type LoginInput = components['schemas']['LoginIn']
export type UserInput = components['schemas']['UserIn']
export type AssignmentInput = components['schemas']['AssignmentIn']
export function useApi<T>(path: string, enabled = true, interval?: number) {
  return useQuery<T>({ queryKey: [path], queryFn: () => api<T>(path), enabled, refetchInterval: interval, retry: false })
}
export function useRefresh() {
  const client = useQueryClient()
  return () => client.invalidateQueries()
}
export async function chatStream(body: unknown, onDelta: (text: string) => void) {
  const response = await fetch('/api/v1/ai/chat', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf }, body: JSON.stringify(body) })
  if (!response.ok) throw new Error((await response.json()).detail || 'AI 连接失败')
  const reader = response.body!.getReader(), decoder = new TextDecoder()
  let buffer = '', id = 0
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const events = buffer.split('\n\n'); buffer = events.pop()!
    for (const event of events) {
      const type = event.split('\n').find(x => x.startsWith('event:'))?.slice(6).trim()
      const data = event.split('\n').find(x => x.startsWith('data:'))?.slice(5).trim()
      if (!data) continue
      const payload = JSON.parse(data)
      if (type === 'error') throw new Error(payload.message)
      if (type === 'delta') onDelta(payload.text)
      if (type === 'done') id = payload.conversation_id
    }
  }
  if (!id) throw new Error('模型响应已中断，请重试或查看对话记录。')
  return id
}

export type User = components['schemas']['UserOut']
export interface Health { gitea: { available: boolean; version?: string; message?: string }; ai: { available: boolean; mode: string; model: string; message: string }; sso: { message: string } }
export type Course = components['schemas']['CourseView']
export type Project = components['schemas']['ProjectView']
export type OpenProject = components['schemas']['OpenProjectOut']
export type Workspace = components['schemas']['WorkspaceView']
export type CourseProgress = components['schemas']['CourseProgressOut']
export type Profile = components['schemas']['ProfileOut']
export type Release = components['schemas']['ReleaseOut']
export type Discussion = components['schemas']['DiscussionOut']
export type WorkflowList = components['schemas']['WorkflowListOut']

export type Assignment = components['schemas']['AssignmentView']
export type Finding = components['schemas']['Finding']
export type Assessment = components['schemas']['AssessmentOut']
export type Submission = components['schemas']['SubmissionView']
export interface Job { id: number; kind: string; status: string; error: string; attempts: number; payload: Record<string, unknown>; result: { text?: string; kind?: string; [key: string]: unknown } | null; created_at: string }
export interface FileData { text: string; sha: string; name: string }
export interface GitCommit { sha: string; commit: { message: string; author: { name: string; date: string } } }
export interface GitPull { number: number; title: string; body: string; state: string; merged: boolean; head: { ref: string }; base: { ref: string }; user: { login: string } }
export interface GitIssue { number: number; title: string; body: string; state: string; assignees: { login: string }[] }
export interface Member { user_id: number; name: string; username: string; role?: string; permission?: string; identity?: string }
export interface IntegrityReport { id: number; created_at: string; threshold: number; pairs: { left_id: number; right_id: number; left_name: string; right_name: string; left_sha: string; right_sha: string; left_versions?: { id: number; commit_sha: string; submitted_at: string }[]; right_versions?: { id: number; commit_sha: string; submitted_at: string }[]; similarity: number; matches: { language: string; left: { path: string; start: number; end: number; snippet?: string }; right: { path: string; start: number; end: number; snippet?: string } }[] }[]; verdicts: { left_id: number; right_id: number; verdict: string; note: string }[] }
export type Dashboard = components['schemas']['DashboardOut']

