import React, { createContext, useContext, useState, lazy, Suspense } from 'react'
import ReactDOM from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, NavLink, Routes, Route, Navigate, useLocation, useParams } from 'react-router-dom'
import { Blocks, LayoutDashboard, BookOpen, GitBranch, Sparkles, Compass, Settings, LogOut, Menu, X, ArrowRight, ChevronRight, GraduationCap, Loader2, KeyRound } from 'lucide-react'
import { api, useApi, setCsrf, type User, type Health, type LoginInput } from './api'
import { ToastProvider, roles, ErrorBox, Loading, FormDialog } from './components'
import { DashboardPage, CoursesPage, CoursePage, AssignmentPage, ProjectsPage, ShowcasePage, JobsPage, AdminPage } from './pages'
const ProjectPageBase = lazy(() => import('./project').then(module => ({ default: module.ProjectPage })))
function ProjectPage() { const { id } = useParams(); return <Suspense fallback={<Loading />}><ProjectPageBase key={id} /></Suspense> }
import './style.css'

const client = new QueryClient({ defaultOptions: { queries: { staleTime: 15000, retry: false } } })
export const UserContext = createContext<User>(null!)
export const useUser = () => useContext(UserContext)

function Login({ done }: { done: () => void }) {
  const [username, setUsername] = useState(''), [password, setPassword] = useState(''), [busy, setBusy] = useState(false), [error, setError] = useState('')
  const health = useApi<Health>('/health')
  return <main className="login-page"><div className="login-story"><div className="brand"><div className="brand-mark"><Blocks /></div><div>珞珈开源<small>LUOJIA OPEN</small></div></div><div className="story-content"><span className="eyebrow">CODE · COLLABORATE · GROW</span><h1>让每一行代码，<br />都有成长的回响。</h1><p>从第一次提交，到一起完成的作品。<br />在校园里，与代码、同伴和新的可能相遇。</p><div className="story-lines"><span>01 / 记录每一步</span><span>02 / 与同伴协作</span><span>03 / 让成果被看见</span></div></div><div className="hill hill-one" /><div className="hill hill-two" /><div className="story-footer">珞珈开源 · 校园代码协作与学习平台</div></div><div className="login-form"><div className="login-form-inner"><span className="eyebrow">WELCOME BACK</span><h2>从这里，继续探索。</h2><p className="muted">使用管理员分配的平台实名账号登录。</p><form onSubmit={async e => { e.preventDefault(); setBusy(true); setError(''); try { const input: LoginInput = { username, password }; const result = await api<{ user: User; csrf: string }>('/auth/login', 'POST', input); setCsrf(result.csrf); client.setQueryData(['/auth/me'], result); done() } catch (e) { setError(e instanceof Error ? e.message : '登录失败') } finally { setBusy(false) } }}><label className="field"><span>平台账号</span><input autoComplete="username" placeholder="输入你的用户名" required value={username} onChange={e => setUsername(e.target.value)} /></label><label className="field"><span>密码</span><input type="password" autoComplete="current-password" placeholder="输入密码" required value={password} onChange={e => setPassword(e.target.value)} /></label>{error && <ErrorBox error={error} />}<button className="button login-submit" disabled={busy}>{busy ? <Loader2 className="spin" size={18} /> : <>进入工作台 <ArrowRight size={18} /></>}</button></form><div className="login-note"><GraduationCap size={19} /><div>学校统一身份认证<small>接口已预留，当前尚未启用</small></div></div>{health.data && <div className="service-line"><span className={'dot ' + (health.data.gitea.available ? 'online' : '')} />Git 服务{health.data.gitea.available ? '已连接' : '未连接'}<span className={'dot ' + (health.data.ai.available ? 'online' : '')} />AI {health.data.ai.available ? '已配置' : '待配置'}</div>}</div></div></main>
}

function App() {
  const me = useApi<{ user: User; csrf: string }>('/auth/me')
  const health = useApi<Health>('/health', true, 30000)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [passwordOpen, setPasswordOpen] = useState(false)
  const location = useLocation()
  if (me.isLoading) return <Loading />
  if (!me.data) return <Login done={() => client.invalidateQueries({ queryKey: ['/auth/me'] })} />
  setCsrf(me.data.csrf)
  const user = me.data.user
  const links = [
    { to: '/', icon: LayoutDashboard, name: '学习工作台', end: true }, { to: '/courses', icon: BookOpen, name: '我的课程' },
    { to: '/projects', icon: GitBranch, name: '代码项目' }, { to: '/jobs', icon: Sparkles, name: '助手任务' },
    { to: '/showcase', icon: Compass, name: '校园成果' }, ...(user.role === 'admin' ? [{ to: '/admin', icon: Settings, name: '平台管理' }] : []),
  ]
  const active = links.find(x => x.end ? location.pathname === '/' : location.pathname.startsWith(x.to))
  return <UserContext.Provider value={user}><div className="app-shell"><aside className={'sidebar ' + (mobileOpen ? 'show' : '')}><NavLink to="/" className="brand"><div className="brand-mark"><Blocks size={23} /></div><div>珞珈开源<small>LUOJIA OPEN</small></div></NavLink><button className="mobile-close icon-button" onClick={() => setMobileOpen(false)} aria-label="关闭导航"><X /></button><div className="nav-label">你的学习空间</div><nav>{links.map(({ to, icon: Icon, name, end }) => <NavLink key={to} to={to} end={end} onClick={() => setMobileOpen(false)} className={({ isActive }) => 'nav-link ' + (isActive ? 'active' : '')}><Icon size={19} /><span>{name}</span></NavLink>)}</nav><div className="sidebar-guide"><div className="guide-icon"><GitBranch size={20} /></div><strong>每一次提交，都是成长。</strong><p>版本 = 一次保存的代码快照<br />分支 = 独立尝试新想法的空间</p></div><div className="sidebar-user"><div className="avatar">{user.name.slice(-2)}</div><div><strong>{user.name}</strong><small>{roles[user.role]} · {user.identity}</small></div><button className="icon-button" aria-label="退出登录" title="退出登录" onClick={async () => { await api('/auth/logout', 'POST'); client.clear(); setCsrf(''); await me.refetch() }}><LogOut size={17} /></button></div></aside><div className="main-wrap"><header className="topbar"><div className="breadcrumb"><button className="icon-button mobile-menu" onClick={() => setMobileOpen(true)} aria-label="打开导航"><Menu /></button><span>我的空间</span><ChevronRight size={14} /><strong>{active?.name || '课程与项目详情'}</strong></div><div className="topbar-right"><button className="icon-button" aria-label="修改密码" title="修改密码" onClick={() => setPasswordOpen(true)}><KeyRound size={17} /></button><span className="campus-label">校园协作 · 中文学习</span><span className="service-chip"><span className={'dot ' + (health.data?.ai.available ? 'online' : '')} />AI {health.data?.ai.available ? '已配置' : '待配置'}</span></div></header><main className="main-content"><Routes><Route path="/" element={<DashboardPage />} /><Route path="/courses" element={<CoursesPage />} /><Route path="/courses/:id" element={<CoursePage />} /><Route path="/assignments/:id" element={<AssignmentPage />} /><Route path="/projects" element={<ProjectsPage />} /><Route path="/projects/:id" element={<ProjectPage />} /><Route path="/showcase" element={<ShowcasePage />} /><Route path="/jobs" element={<JobsPage />} /><Route path="/admin" element={<AdminPage />} /><Route path="*" element={<Navigate to="/" />} /></Routes></main><footer className="app-footer"><span>珞珈开源 / LUOJIA OPEN</span><span>记录成长，连接同伴，沉淀成果。</span></footer></div></div>{passwordOpen && <FormDialog title="修改我的密码" fields={[{ name: "password", label: "新密码", type: "password", hint: "至少 8 个字符；修改后需要重新登录。" }]} onClose={() => setPasswordOpen(false)} onSubmit={async values => { await api(`/users/${user.id}/password`, "POST", values); setPasswordOpen(false); client.clear(); setCsrf(""); await me.refetch() }} />}</UserContext.Provider>
}

ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><QueryClientProvider client={client}><BrowserRouter><ToastProvider><App /></ToastProvider></BrowserRouter></QueryClientProvider></React.StrictMode>)
