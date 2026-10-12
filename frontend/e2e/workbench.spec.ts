import { test, expect } from '@playwright/test'

async function login(page: import('@playwright/test').Page, username: string) {
  await page.goto('/')
  await page.getByLabel('平台账号').fill(username)
  await page.getByLabel('密码', { exact: true }).fill('Luojia!Demo2026')
  await page.getByRole('button', { name: '进入工作台' }).click()
  await expect(page.getByRole('heading', { name: /欢迎回到珞珈/ })).toBeVisible()
}

test('学生工作台、固定版本与真实代码编辑器', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await login(page, 'student')
  await page.screenshot({ path: '../.data/screenshots/student-dashboard.png', fullPage: true })
  await page.getByRole('link', { name: '代码项目', exact: true }).click()
  await page.getByRole('heading', { name: '林晚的编程练习', exact: true }).click()
  await expect(page.getByRole('tab', { name: '代码', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'main.py', exact: true }).click()
  await expect(page.locator('.monaco-editor').first()).toBeVisible()
  await expect(page.locator('.editor-toolbar code')).toContainText('main.py')
  await page.getByRole('tab', { name: '版本历史' }).click()
  await expect(page.getByRole('heading', { name: '完成成绩统计与空列表处理' })).toBeVisible()
  await page.getByRole('tab', { name: '陪读与规范' }).click()
  await expect(page.getByText('模型尚未配置', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: '发送', exact: true })).toBeDisabled()
  expect(errors).toEqual([])
})

test('教师复核按满分规则更新，保留复核记录', async ({ page }) => {
  await login(page, 'teacher')
  await page.getByRole('link', { name: /01 · 成绩统计与边界处理/ }).click()
  await expect(page.getByText('规范、格式和注释问题只提出改进建议，不扣分。')).toBeVisible()
  await page.getByRole('button', { name: '查看与复核' }).first().click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await page.getByRole('button', { name: '确认达标，记满分' }).click()
  await expect(page.getByRole('status')).toContainText('记录满分')
  await expect(page.getByRole('dialog').getByText(/教师或助教已确认功能正确且满足题目限制/).first()).toBeVisible()
  await page.getByRole('button', { name: '关闭', exact: true }).click()
  await expect(page.locator('tbody')).toContainText('100')
  const match = page.locator('.match-evidence').filter({ hasText: 'main.py' }).first()
  await expect(match).toBeVisible()
  await match.locator('summary').click()
  await expect(match.locator('pre')).toHaveCount(2)
  await expect(match.locator('pre').first()).not.toBeEmpty()
  await page.screenshot({ path: '../.data/screenshots/teacher-assignment.png', fullPage: true })
})

test('手机导航与校内作品阅读', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await login(page, 'student2')
  await page.getByRole('button', { name: '打开导航' }).click()
  await page.getByRole('link', { name: '校园成果', exact: true }).click()
  await expect(page.getByRole('heading', { name: '让好作品，遇见更多人。' })).toBeVisible()
  await page.getByRole('heading', { name: '校园学习工具箱' }).click()
  await expect(page.getByRole('heading', { name: '校园学习工具箱' })).toBeVisible()
  await expect(page.locator('.monaco-editor').first()).toBeVisible()
  await expect(page.getByRole('button', { name: '保存版本' })).toHaveCount(0)
  await page.screenshot({ path: '../.data/screenshots/mobile-project.png', fullPage: true })
})

test('规范助手预览提交说明后保存真实版本（测试 AI 响应）', async ({ page }) => {
  await page.route('**/api/v1/health', route => route.fulfill({ json: { gitea: { available: true, version: '28.1.0' }, ai: { available: true, mode: 'development', model: 'protocol-test', message: '测试响应' }, sso: { message: '尚未启用' } } }))
  let draftContent = ''
  await page.route('**/api/v1/ai/generate', async route => {
    const body = route.request().postDataJSON()
    expect(body.path).toBe('main.py')
    expect(body.blob_sha).toMatch(/^[a-f0-9]{40}$/)
    draftContent = body.content
    await route.fulfill({ json: { id: 99001, kind: 'generate', status: 'pending' } })
  })
  await page.route('**/api/v1/jobs/99001', route => route.fulfill({ json: { id: 99001, kind: 'generate', status: 'completed', result: { kind: 'commit', text: '补充成绩统计的边界说明', draft: true } } }))
  await login(page, 'student')
  const projects = await (await page.request.get('/api/v1/projects')).json()
  const project = projects.find((x: { repo: string }) => x.repo === 'score-summary')
  const endpoint = '/api/v1/projects/' + project.id
  const before = await (await page.request.get(endpoint + '/file?path=main.py')).json()
  const auth = await (await page.request.get('/api/v1/auth/me')).json()
  const branch = 'browser-preview-' + Date.now()
  const created = await page.request.post(endpoint + '/branches', { headers: { 'X-CSRF-Token': auth.csrf }, data: { name: branch, source: 'main' } })
  expect(created.ok()).toBeTruthy()
  try {
    await page.goto('/projects/' + project.id)
    await page.getByLabel('当前分支').selectOption(branch)
    await page.getByRole('button', { name: 'main.py', exact: true }).click()
    await expect(page.locator('.monaco-editor').first()).toBeVisible()
    await page.locator('.monaco-editor textarea.inputarea').first().focus()
    await page.keyboard.press('ControlOrMeta+A')
    await page.keyboard.insertText(before.text + '\n# 空列表返回 None，原始输入保持不变。\n')
    await page.getByRole('button', { name: '生成提交说明', exact: true }).click()
    await expect(page.getByRole('heading', { name: '提交说明草稿' })).toBeVisible()
    await page.getByRole('button', { name: '预览说明并保存版本' }).click()
    await expect(page.getByLabel('修改说明')).toHaveValue('补充成绩统计的边界说明')
    await page.getByRole('button', { name: '提交到仓库', exact: true }).click()
    await expect(page.getByRole('dialog')).toHaveCount(0)
    const saved = await (await page.request.get(endpoint + '/file?path=main.py&ref=' + branch)).json()
    expect(saved.text).toBe(draftContent)
    const main = await (await page.request.get(endpoint + '/file?path=main.py')).json()
    expect(main.sha).toBe(before.sha)
  } finally {
    const removed = await page.request.delete('http://127.0.0.1:3001/api/v1/repos/student/score-summary/branches/' + branch, { headers: { Authorization: 'Basic ' + Buffer.from('student:Luojia!Demo2026').toString('base64') } })
    expect(removed.ok()).toBeTruthy()
  }
})
