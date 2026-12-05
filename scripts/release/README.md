# 发布校验与回滚

线上是多个组件合并运行的环境：Gitea 容器、发布审核 systemd 服务、AI 工作台、Office 和获奖服务。发布失败的典型原因不是代码错误，而是**校验用了错误的解释器**：2026-12-05 的 v1.0.0 发布用宿主的 `python3`（3.6.8）编译服务代码，遇到 Python 3.8+ 的海象运算符后误报语法错误，此时文件其实已经复制成功，但发布单元被标记为失败且没有回滚记录。

`verify_release.py` 用**真正运行服务的解释器**校验字节和语法，避免这类误判，并把“文件已替换、单元失败”的半完成状态暴露出来。

## 1. 生成清单

在发布包目录内，对每个要替换的文件计算 SHA-256：

```bash
python3 - <<'PY'
import hashlib, json, pathlib
files = [
    '/opt/luojia/sitewide-ai-XXXX/source/services/review/review/app.py',
    '/opt/luojia/sitewide-ai-XXXX/source/services/review/review/store.py',
]
print(json.dumps({'files': [
    {'path': p, 'sha256': hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()}
    for p in files]}, ensure_ascii=False, indent=2))
PY
```

把输出保存为 `release.json`，与发布包一起留存。

## 2. 备份、复制、校验

```bash
# 备份线上原件（文件名带时间戳，便于回滚）
install -m 600 /path/to/live/app.py /opt/luojia/backup/app.py.$(date +%Y%m%d%H%M)

# 复制候选文件
install -m 640 candidate/app.py /path/to/live/app.py

# 用服务解释器校验字节与语法，并探测健康端点
/opt/luojia/chat-release-*/python/bin/python3.12 scripts/release/verify_release.py \
  --manifest release.json \
  --python /opt/luojia/chat-release-*/python/bin/python3.12 \
  --probe https://121.199.46.119:18443/api/healthz
```

`--python` 必须是 systemd 单元 `ExecStart` 或容器入口实际使用的解释器，不能用宿主默认的 `python3`。

## 3. 重启并复查

```bash
# 审核服务：ExecStartPre 会执行 init-db，增量创建 review_effects
systemctl restart luojia-review.service
curl -fsS https://121.199.46.119:18443/review/healthz

# Gitea 模板与静态资源：模板在启动时加载，改 .tmpl 后需要重启容器
docker restart luojia-b02-a8a11e8d-gitea-1
curl -fsS https://121.199.46.119:18443/

# 首页快照：刷新一次，确认 topics/languages 字段
/usr/bin/python3 /usr/local/lib/luojia/landing_data.py /opt/luojia/.../public/assets/app/landing.json
```

失败时按备份反向复制并重启，最后执行 `systemctl reset-failed <unit>` 清掉旧的失败状态，避免“单元失败但服务已恢复”的误导记录。

## 4. 本次发布用到的检查

```bash
# 审核服务单元测试
cd services/review && PYTHONPATH=../integration:../integration/c03:../integration/chat:$PWD \
  python3 -m unittest discover -s tests -t .

# 发布校验脚本自身的测试
cd scripts/release && python3 -m unittest test_verify_release

# 首页快照、主题与模板
cd infra/platform && python3 -m unittest test_landing_data test_gitea_custom
```

## 5. 回滚

1. 用步骤 2 的备份覆盖回线上路径。
2. `systemctl restart` 对应单元或 `docker restart` 容器。
3. 重复步骤 2 的 `--probe` 探测。
4. 记录回滚时间、对象、失败原因；不要把已复制但未验证的版本写成“发布成功”。