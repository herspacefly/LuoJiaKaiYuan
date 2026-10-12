import { lazy, Suspense, useState, useRef } from 'react'
import { Link, useParams, Navigate, useLocation } from 'react-router-dom'
import { GitBranch, Plus, Upload, RefreshCw } from 'lucide-react'
import { api, useApi, useRefresh, type Assignment, type Workspace, type Project, type Job } from './api'
import { Loading, ErrorBox, Section, FormDialog, Badge, useAction, date, type FormValues } from './components'
import { openFields, openBody } from './open'

const Workbench = lazy(() => import('./project').then(m => ({ default: m.ProjectPage })))

export function PublishSubmissionDialog({ submissionId, onClose }: { submissionId: number; onClose: () => void }) {
  const refresh = useRefresh(), requested = useRef(false), [jobId, setJobId] = useState<number | null>(null), job = useApi<Job>('/jobs/' + jobId, Boolean(jobId), 1500), action = useAction()
  if (jobId) return <Section title={`发布任务 #${jobId}`} actions={<button className="text-link" onClick={onClose}>收起</button>}><Badge value={job.data?.status || 'pending'} /><p>{String(job.data?.result?.progress || '等待复制指定提交的文件树…')}</p>{job.data?.error && <ErrorBox error={job.data.error} retry={job.data.status === 'failed' ? () => action(() => api(`/jobs/${jobId}/retry`, 'POST'), '发布任务已重新加入队列') : undefined} />}{job.data?.status === 'completed' && <Link className="button" to={'/open/repos/' + job.data.result?.project_id}>查看独立开源项目</Link>}<p className="muted">仅复制当前提交的文件树。成绩、反馈和其他历史不会复制；以后双方各自更新。</p></Section>
  return <FormDialog title={`发布提交 #${submissionId} 的独立版本`} fields={openFields} initial={{ category: '作业成果' }} submitLabel="确认并创建发布任务" onClose={() => { if (!requested.current) onClose() }} onSubmit={async (values: FormValues) => { const job = await api<Job>(`/submissions/${submissionId}/publish`, 'POST', openBody(values)); requested.current = true; setJobId(job.id); await refresh() }} />
}

export function WorkspacePanel({ assignment }: { assignment: Assignment }) {
  const id = assignment.id, query = useApi<Workspace[]>(`/assignments/${id}/workspaces`, true, 3000), [selected, setSelected] = useState<number | null>(null), [dialog, setDialog] = useState(''), action = useAction(), refresh = useRefresh()
  const versions = useApi<{ submission_id: number; project_id: number; sha: string }[]>(`/assignments/${id}/legacy-versions`, dialog === 'import')
  const staff = ['teacher', 'ta', 'admin'].includes(assignment.my_role), workspace = query.data?.find(w => w.id === selected) || query.data?.[0]
  return <Section title={staff ? '学生作业工作区' : '我的私有作业工作区'} subtitle={assignment.team ? '负责人创建小组工作区并邀请课程成员，使用分支、任务和合并请求协作。' : '在这份作业中直接编辑、上传、保存版本和提交。'} actions={workspace && workspace.status === 'completed' && <div className="button-row"><Link className="text-link" to={`/assignments/${id}/workspace/${workspace.project_id}`}>展开工作区</Link>{workspace.project.is_owner && <button className="text-link" onClick={() => setDialog('import')}>导入历史版本</button>}{!staff && workspace.project.writable && <button className="button small-button" onClick={() => setDialog('submit')}><Upload size={15} />提交当前版本</button>}</div>}>{query.isLoading ? <Loading /> : query.error ? <ErrorBox error={query.error} retry={() => query.refetch()} /> : !workspace ? <div className="workspace-start"><GitBranch size={30} /><h3>{staff ? '学生尚未创建工作区' : '从这里开始完成作业'}</h3><p>这份作业拥有独立的私有 Git 仓库，保存的版本仅用于当前作业。</p>{!staff && <button className="button" onClick={() => action(() => api(`/assignments/${id}/workspaces`, 'POST'), '私有工作区初始化任务已创建')}><Plus size={16} />开始作业</button>}</div> : <>{query.data && query.data.length > 1 && <select aria-label="选择作业工作区" value={workspace.id} onChange={e => setSelected(Number(e.target.value))}>{query.data.map(w => <option value={w.id} key={w.id}>{w.project.owner_name} · {w.project.name}</option>)}</select>}{workspace.status !== 'completed' ? <div className="workspace-start"><Badge value={workspace.status} /><p>{workspace.progress}</p>{workspace.error && <ErrorBox error={workspace.error} retry={workspace.status === 'failed' ? () => action(() => api(`/jobs/${workspace.job_id}/retry`, 'POST'), '初始化任务已重试') : undefined} />}</div> : <Suspense fallback={<Loading />}><Workbench key={workspace.project_id} projectId={workspace.project_id} embedded /></Suspense>}</>}{dialog === 'submit' && workspace && <FormDialog title="提交这份作业的固定版本" fields={[{ name: 'branch', label: '提交分支', hint: '提交绑定分支当前 SHA，后续编辑不会改变此次提交。' }]} initial={{ branch: 'main' }} onClose={() => setDialog('')} submitLabel="提交并开始分析" onSubmit={async values => { await api(`/assignments/${id}/submissions`, 'POST', { ...values, project_id: workspace.project_id }); await refresh() }} />}{dialog === 'import' && workspace && <FormDialog title="从课程历史导入版本" fields={[{ name: 'version', label: '旧提交版本', type: 'select', options: [{ value: '', label: '手动填写仓库与版本，或选择下方提交' }, ...(versions.data || []).map(v => ({ value: String(v.submission_id), label: `提交 #${v.submission_id} · ${v.sha.slice(0, 8)}` }))], required: false, hint: '文件导入新的 import 分支，当前分支与原提交记录都保留。' }, { name: 'project_id', label: '历史仓库编号（手动导入）', type: 'number', required: false }, { name: 'ref', label: '历史分支或 SHA（手动导入）', required: false, hint: '仅可导入本人有权限的同课程历史版本。' }]} initial={{ ref: 'main' }} onClose={() => setDialog('')} onSubmit={async values => { const source = versions.data?.find(v => String(v.submission_id) === values.version); if (!source && !Number(values.project_id)) throw new Error('请选择提交版本，或填写历史仓库编号与分支'); await api(`/workspaces/${workspace.id}/import`, 'POST', { project_id: source?.project_id || Number(values.project_id), ref: source?.sha || String(values.ref || 'main') }); await refresh() }} />}</Section>
}

export function AssignmentWorkspacePage() {
  const id = Number(useParams().id), projectId = Number(useParams().projectId), query = useApi<Assignment>(`/assignments/${id}`)
  const location = useApi<{ assignment_id: number | null }>(`/projects/${projectId}/location`)
  if (query.isLoading || location.isLoading) return <Loading />
  if (query.error || !query.data) return <ErrorBox error={query.error || '作业不存在'} />
  if (location.error || location.data?.assignment_id !== id) return <ErrorBox error={location.error || '此工作区属于其他作业，请从对应课程进入。'} />
  return <><Link className="text-link" to={'/assignments/' + id}>← 返回作业、提交与反馈</Link><h1>{query.data.title}</h1><p className="muted">{query.data.course_name} · {date(query.data.deadline)}</p><Suspense fallback={<Loading />}><Workbench projectId={projectId} embedded /></Suspense></>
}

export function LegacyProjectRedirect() {
  const id = Number(useParams().id), location = useLocation(), query = useApi<Project>(`/projects/${id}`), mapping = useApi<{ assignment_id: number | null; purpose: string; course_id: number | null }>(`/projects/${id}/location`)
  if (query.isLoading || mapping.isLoading) return <Loading />
  if (query.error || mapping.error || !query.data || !mapping.data) return <ErrorBox error={query.error || mapping.error || '仓库不存在'} />
  if (mapping.data.purpose === 'open') return <Navigate replace to={'/open/repos/' + id + location.search} />
  if (mapping.data.assignment_id) return <Navigate replace to={`/assignments/${mapping.data.assignment_id}/workspace/${id}${location.search}`} />
  return <Navigate replace to={`/courses/${mapping.data.course_id}/legacy/${id}${location.search}`} />
}

export function CourseRepositoryPage() {
  const courseId = Number(useParams().courseId), id = Number(useParams().projectId)
  const query = useApi<{ purpose: string; course_id: number | null }>(`/projects/${id}/location`)
  if (query.isLoading) return <Loading />
  if (query.error || query.data?.purpose !== 'coursework' || query.data.course_id !== courseId) return <ErrorBox error={query.error || '仓库不属于本课程。'} />
  return <><Link className="text-link" to={'/courses/' + courseId}>← 返回课程</Link><p className="muted">课程模板或历史仓库，保留为作业版本的来源。新作业在各自工作区完成。</p><Suspense fallback={<Loading />}><Workbench projectId={id} /></Suspense></>
}
