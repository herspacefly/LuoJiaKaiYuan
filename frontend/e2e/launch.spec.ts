import { test, expect, type Page } from '@playwright/test'
import { spawn } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..')
const launcher = join(root, '启动珞珈开源.cmd')

// 显式启用的本机验收：会停止和重启本项目服务，不纳入普通界面测试。
test.skip(process.platform !== 'win32' || process.env.RUN_WINDOWS_LAUNCH !== '1', '设置 RUN_WINDOWS_LAUNCH=1 才执行真实 Windows 启停验收')

async function run(program: string, args: string[], env = process.env, verbatim = false) {
  await new Promise<void>((done, fail) => {
    const child = spawn(program, args, {
      cwd: root, env, stdio: 'ignore', windowsHide: true,
      windowsVerbatimArguments: verbatim, timeout: 120000,
    })
    child.on('error', fail)
    child.on('exit', code => code === 0 ? done() : fail(new Error(`启动验收命令失败 (${code})；请查看 .data/launch.log 和服务日志`)))
  })
}

async function launch() {
  // 模拟从资源管理器启动：不继承开发终端提供的 pwsh / git PATH。
  const windows = process.env.SystemRoot || 'C:\\Windows'
  await run(process.env.ComSpec || join(windows, 'System32/cmd.exe'),
    ['/d', '/s', '/c', `""${launcher}" -NoBrowser"`],
    { ...process.env, PATH: `${windows};${join(windows, 'System32')};${join(windows, 'System32/Wbem')}` }, true)
}

function processes(service: 'api' | 'gitea'): number[] {
  const records = JSON.parse(readFileSync(join(root, '.data', `${service}-process.json`), 'utf8').replace(/^\uFEFF/, ''))
  return records.map((entry: { pid: number }) => entry.pid).sort((a: number, b: number) => a - b)
}

async function verifySession(page: Page, username: string) {
  await page.reload()
  await expect(page.getByRole('heading', { name: /欢迎回到珞珈/ })).toBeVisible({ timeout: 30000 })
  const response = await page.request.get('/api/v1/auth/me')
  expect(response.status()).toBe(200)
  expect((await response.json()).user.username).toBe(username)
}

async function login(page: Page, username: string) {
  const logout = page.getByRole('button', { name: '退出登录', exact: true })
  if (await logout.count()) {
    await logout.click()
    await expect(page.getByRole('link', { name: '实名登录', exact: true })).toBeVisible()
  }
  await page.goto('/login')
  await page.getByLabel('平台账号').fill(username)
  await page.getByLabel('密码', { exact: true }).fill('Luojia!Demo2026')
  await page.getByRole('button', { name: '进入工作台' }).click()
  await expect(page.getByRole('heading', { name: /欢迎回到珞珈/ })).toBeVisible({ timeout: 30000 })
  await verifySession(page, username)
}

test('双击入口：冷启动、重复与同时点击、Git 恢复、完整重启均可真实登录', async ({ page }) => {
  test.setTimeout(420000)
  const stop = () => run('pwsh', ['-NoProfile', '-File', join(root, 'scripts/stop.ps1')])
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  try {
    await stop()
    await launch()
    await login(page, 'student')
    const initialApi = processes('api'), initialGit = processes('gitea')
    expect(initialApi.length).toBeGreaterThan(0)
    expect(initialGit).toHaveLength(1)

    await launch()
    expect(processes('api')).toEqual(initialApi)
    expect(processes('gitea')).toEqual(initialGit)
    await verifySession(page, 'student')
    await login(page, 'teacher')

    await Promise.all([launch(), launch()])
    expect(processes('api')).toEqual(initialApi)
    expect(processes('gitea')).toEqual(initialGit)
    await verifySession(page, 'teacher')
    await login(page, 'student')
    await login(page, 'teacher')
    const invalid = await page.request.post('/api/v1/auth/login', { data: { username: 'student', password: 'incorrect-password' } })
    expect(invalid.status()).toBe(401)

    process.kill(initialGit[0])
    await launch()
    expect(processes('api')).toEqual(initialApi)
    expect(processes('gitea')).not.toEqual(initialGit)
    await verifySession(page, 'teacher')
    await login(page, 'student')

    await stop()
    await launch()
    expect(processes('api')).not.toEqual(initialApi)
    await verifySession(page, 'student')
    await login(page, 'teacher')
    await page.getByRole('button', { name: '退出登录', exact: true }).click()
    await expect(page.getByRole('link', { name: '实名登录', exact: true })).toBeVisible()
    expect((await page.request.get('/api/v1/auth/me')).status()).toBe(401)
    expect(errors).toEqual([])
  } finally {
    // 失败时也恢复网站，避免验收结束后把用户的本机服务留在停止状态。
    await launch()
  }
})
