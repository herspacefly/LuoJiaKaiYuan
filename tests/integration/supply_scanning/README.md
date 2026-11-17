# T-D05 真实 C04 桥接

仅受信控制面人工/AI操作，显式`--allow-disposable-write`。复用现有C04一次性Gitea/PostgreSQL/TLS/OAuth fixture；D03生成器只写Git对象，不checkout或执行内容。只把固定LJ-PY-SQL-positive精确commit正常push到临时库的新ref `d05-candidate`，不用force、不动原main或维护平台。

调用D05受控容器并由C04 RuntimeProof从daemon观察领取的单作业容器及实际销毁，检查原生报告/lease/fence、结果持久化和当前/其他用户/撤权ACL。情报为D03合成数据，报告为block、gate_eligible=false；不把该结果当C08合并许可。

```sh
PYTHONPATH=services/integration/c03:services/integration/c04:services/integration:services/scanner \
  /path/to/c04-venv/bin/python tests/integration/supply_scanning/verify_c04.py \
  --d05-root /opt/luojia/d05-819bfcd --allow-disposable-write --report /private/path/c04-native.json
```

必须从已提交且含真实Git元数据的本任务源码副本运行；C04依赖使用其锁文件/原受验环境，D05三个纯Python归一化库仅从当前context内已校验的固定wheel载入。来源/输入/profile绑定不符合则拒绝，不改维护平台或B/C文件。具体命令/环境/清理与结果以T-D05本次证据为准，语法检查不等于真实运行。
