import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { AlertCircle, ArrowUpRight, Check, Loader2, X, FolderOpen } from 'lucide-react'
import { useRefresh } from './api'

export const roles: Record<string, string> = { admin: '管理员', teacher: '教师', ta: '助教', student: '学生' }
export const statuses: Record<string, string> = { awaiting_review: '待人工复核', approved: '已确认达标', graded: '已人工评分', revision_requested: '待修改', pending: '等待处理', running: '处理中', completed: '已完成', failed: '失败', suggested_pass: '建议达标', suspected_issue: '疑似未达标', uncertain: '无法判定' }
export const languages: Record<string, string> = { python: 'Python', c: 'C', cpp: 'C++', java: 'Java', javascript: 'JavaScript', typescript: 'TypeScript' }
export function date(value?: string | null) { return value ? new Date(value).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }) : '未设截止时间' }
export function Badge({ value }: { value: string }) { return <span className={'badge ' + value}>{statuses[value] || value}</span> }
export function Empty({ text = '还没有内容，从创建第一条记录开始。' }: { text?: string }) { return <div className="empty"><FolderOpen size={30} strokeWidth={1.2} /><p>{text}</p></div> }
export function Loading() { return <div className="empty"><Loader2 className="spin" /><p>正在读取数据…</p></div> }
export function ErrorBox({ error, retry }: { error: unknown; retry?: () => void }) { return <div className="error-box"><AlertCircle size={18} /><span>{error instanceof Error ? error.message : String(error)}</span>{retry && <button onClick={retry}>重试</button>}</div> }
export function PageTitle({ eyebrow, title, description, children }: { eyebrow: string; title: string; description: string; children?: ReactNode }) { return <div className="page-title"><div><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{description}</p></div><div className="title-actions">{children}</div></div> }
export function Section({ title, subtitle, children, actions }: { title: string; subtitle?: string; children: ReactNode; actions?: ReactNode }) { return <section className="panel"><div className="panel-head"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{actions}</div>{children}</section> }
export function IconLink() { return <ArrowUpRight size={17} /> }

const ToastContext = createContext<(text: string, error?: boolean) => void>(() => {})
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<{ text: string; error: boolean } | null>(null)
  useEffect(() => { if (toast) { const timer = setTimeout(() => setToast(null), 6000); return () => clearTimeout(timer) } }, [toast])
  return <ToastContext.Provider value={(text, error = false) => setToast({ text, error })}>{children}{toast && <div role="status" className={'toast ' + (toast.error ? 'danger' : '')}>{toast.error ? <AlertCircle size={18} /> : <Check size={18} />}{toast.text}<button aria-label="关闭提示" onClick={() => setToast(null)}><X size={16} /></button></div>}</ToastContext.Provider>
}
export function useAction() {
  const notify = useContext(ToastContext), refresh = useRefresh()
  return async <T,>(action: () => Promise<T>, message = '已保存'): Promise<T | undefined> => {
    try { const result = await action(); notify(message); await refresh(); return result }
    catch (error) { notify(error instanceof Error ? error.message : '操作失败', true); return undefined }
  }
}
export type FormValues = Record<string, string | number | boolean>
export interface Field { name: string; label: string; type?: 'text' | 'password' | 'number' | 'textarea' | 'select' | 'checkbox' | 'datetime-local'; options?: { value: string | number; label: string }[]; required?: boolean; hint?: string; numeric?: boolean; min?: number; max?: number }
export function Modal({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  const ref = useRef<HTMLDivElement>(null)
  const closeRef = useRef(onClose)
  closeRef.current = onClose
  useEffect(() => {
    const prior = document.activeElement as HTMLElement
    const el = ref.current!; el.querySelector<HTMLElement>('input,textarea,select,button')?.focus()
    const key = (event: KeyboardEvent) => {
      if (event.key === 'Escape') closeRef.current()
      if (event.key === 'Tab') {
        const targets = el.querySelectorAll<HTMLElement>('button,input,textarea,select,[tabindex="0"]')
        const first = targets[0], last = targets[targets.length - 1]
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus() }
        if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus() }
      }
    }
    document.addEventListener('keydown', key)
    return () => { document.removeEventListener('keydown', key); prior?.focus() }
  }, [])
  return <div className="modal-overlay"><div ref={ref} className="modal" role="dialog" aria-modal="true" aria-label={title}><div className="modal-head"><h2>{title}</h2><button className="icon-button" onClick={onClose} aria-label="关闭"><X size={20} /></button></div>{children}</div></div>
}
export function FormDialog({ title, fields, initial = {}, submitLabel = '保存', onSubmit, onClose }: { title: string; fields: Field[]; initial?: FormValues; submitLabel?: string; onSubmit: (values: FormValues) => Promise<unknown>; onClose: () => void }) {
  const [values, setValues] = useState<FormValues>(() => Object.fromEntries(fields.map(f => [f.name, initial[f.name] ?? (f.type === 'checkbox' ? false : f.type === 'select' ? f.options?.[0]?.value ?? '' : '')])))
  const [busy, setBusy] = useState(false), [error, setError] = useState('')
  useEffect(() => {
    setValues(previous => {
      let next = previous
      for (const field of fields) {
        if (field.type === 'select' && previous[field.name] === '' && field.options?.length && field.options[0].value !== '')
          next = { ...next, [field.name]: field.options[0].value }
      }
      return next
    })
  }, [fields])
  return <Modal title={title} onClose={onClose}><form onSubmit={async e => { e.preventDefault(); setBusy(true); setError(''); try { await onSubmit(values); onClose() } catch (e) { setError(e instanceof Error ? e.message : '保存失败') } finally { setBusy(false) } }}>
    <div className="form-fields">{fields.map(f => <label key={f.name} className={f.type === 'checkbox' ? 'checkbox-field' : 'field'}><span>{f.label}{f.required !== false && f.type !== 'checkbox' && <i> *</i>}</span>{f.type === 'textarea' ? <textarea required={f.required !== false} value={String(values[f.name])} onChange={e => setValues({ ...values, [f.name]: e.target.value })} rows={4} /> : f.type === 'select' ? <select value={String(values[f.name])} onChange={e => setValues({ ...values, [f.name]: f.numeric ? Number(e.target.value) : e.target.value })}>{f.options?.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}</select> : f.type === 'checkbox' ? <input type="checkbox" checked={Boolean(values[f.name])} onChange={e => setValues({ ...values, [f.name]: e.target.checked })} /> : <input type={f.type || 'text'} min={f.min} max={f.max} step={f.type === 'number' ? 'any' : undefined} required={f.required !== false} value={String(values[f.name])} onChange={e => setValues({ ...values, [f.name]: f.type === 'number' ? Number(e.target.value) : e.target.value })} />}{f.hint && <small>{f.hint}</small>}</label>)}</div>
    {error && <ErrorBox error={error} />}<div className="modal-footer"><button type="button" className="button secondary" onClick={onClose}>取消</button><button className="button" disabled={busy}>{busy && <Loader2 size={16} className="spin" />}{submitLabel}</button></div>
  </form></Modal>
}
