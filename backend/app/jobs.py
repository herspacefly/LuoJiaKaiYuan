import asyncio
from itertools import combinations
from sqlalchemy import select, update
from fastapi import HTTPException
from .db import SessionLocal, now
from .models import Job, Submission, Assignment, Project, User, IntegrityReport, ProjectMember, Workspace
from .gitea import git
from .analysis import static_review, compare_sources, source_fingerprints
from .auth import project_access, submission_access, course_staff
from .config import settings
from . import ai


def enqueue(db, kind, actor, payload):
    if kind in ("workspace_init", "publish_snapshot"):
        import secrets
        payload = {**payload, "reservation": secrets.token_hex(16)}
    job = Job(kind=kind, actor_id=actor.id, payload=payload)
    db.add(job)
    db.flush()
    return job


def latest_submissions(db, assignment):
    rows = db.scalars(select(Submission).where(Submission.assignment_id == assignment.id).order_by(Submission.id.desc())).all()
    selected = {}
    for row in rows:
        key = db.get(Project, row.project_id).owner_id if assignment.team else row.author_id
        selected.setdefault(key, row)
    return list(selected.values())


async def process(job_id):
    with SessionLocal() as db:
        job = db.get(Job, job_id)
        actor = db.get(User, job.actor_id)
        if not actor or not actor.active:
            raise HTTPException(403, "任务发起者已停用")
        payload = job.payload
        if job.kind in ("workspace_init", "workspace_import", "publish_snapshot"):
            from .snapshots import ensure_repository, initialize_snapshot, copy_tree, same_tree
            project = project_access(db, actor, payload["project_id"], owner=True)
            source = db.get(Project, payload.get("source_id")) if payload.get("source_id") else None
            if job.kind == "publish_snapshot":
                submission = submission_access(db, actor, payload["submission_id"])
                assignment = db.get(Assignment, submission.assignment_id)
                if (assignment.team and source.owner_id != actor.id) or (not assignment.team and submission.author_id != actor.id):
                    raise HTTPException(403, "发布权限已改变")
                if submission.commit_sha != payload["sha"]:
                    raise HTTPException(409, "发布任务的提交版本不一致")
            def progress(message):
                job.result = {"progress": message, "project_id": project.id}
                db.commit()
            progress("正在准备私有 Git 仓库")
            if job.kind == "workspace_import":
                project_access(db, actor, source.id)
                branch = f"import-{job.id}"
                try:
                    sha = git.request("GET", git.repo_path(project) + "/branches/" + branch)["commit"]["id"]
                    if not same_tree(source, payload["sha"], project, sha):
                        raise HTTPException(409, "导入分支已经修改，任务不会覆盖该分支")
                except HTTPException as exc:
                    if exc.status_code != 404:
                        raise
                    sha = await asyncio.to_thread(copy_tree, source, payload["sha"], project, actor, branch)
                return {"project_id": project.id, "commit_sha": sha, "branch": branch, "progress": "已导入独立历史分支"}
            marker = None if payload.get("remote_created") else "luojia-reservation:" + payload["reservation"]
            await asyncio.to_thread(ensure_repository, project, actor, empty=bool(source), marker=marker)
            job.payload = {**payload, "remote_created": True}
            db.commit()
            if source:
                progress("正在复制固定版本的完整文件树")
                sha = await asyncio.to_thread(initialize_snapshot, source, payload["sha"], project, actor)
            else:
                await asyncio.to_thread(ensure_repository, project, actor, empty=False)
                sha = git.request("GET", git.repo_path(project) + "/branches/main")["commit"]["id"]
            if job.kind == "workspace_init":
                for member in db.scalars(select(ProjectMember).where(ProjectMember.project_id == project.id)):
                    person = db.get(User, member.user_id)
                    git.request("PUT", git.repo_path(project) + "/collaborators/" + person.username,
                                json={"permission": member.permission})
            else:
                progress("正在开放独立开源仓库")
                git.request("PATCH", git.repo_path(project), json={"private": False})
                project.published = True
                db.commit()
            return {"project_id": project.id, "commit_sha": sha, "progress": "发布完成" if project.published else "工作区已就绪"}
        if job.kind == "review":
            submission = submission_access(db, actor, payload["submission_id"])
            assignment = db.get(Assignment, submission.assignment_id)
            project = db.get(Project, submission.project_id)
            files = await asyncio.to_thread(git.sources, project, submission.commit_sha)
            result = {"commit_sha": submission.commit_sha, "static": static_review(files), "assessment": None,
                      "ai_available": not bool(settings.ai_error)}
            if settings.ai_error:
                result["ai_message"] = settings.ai_error
            else:
                result["assessment"] = await ai.assess(assignment, files)
            submission.ai_report = result
            db.commit()
            return result
        if job.kind == "integrity":
            assignment = db.get(Assignment, payload["assignment_id"])
            course_staff(db, actor, assignment.course_id)
            rows = latest_submissions(db, assignment)
            files = {}
            for row in rows:
                project = db.get(Project, row.project_id)
                files[row.id] = await asyncio.to_thread(git.sources, project, row.commit_sha)
            excluded = None
            if assignment.template_project_id and assignment.template_sha:
                template = db.get(Project, assignment.template_project_id)
                baseline = await asyncio.to_thread(git.sources, template, assignment.template_sha)
                excluded = source_fingerprints(baseline)
            pairs = []
            def history(row):
                query = select(Submission).where(Submission.assignment_id == assignment.id)
                if assignment.team:
                    group_projects = select(Project.id).where(Project.owner_id == db.get(Project, row.project_id).owner_id)
                    query = query.where(Submission.project_id.in_(group_projects))
                else:
                    query = query.where(Submission.author_id == row.author_id)
                return [{"id": version.id, "commit_sha": version.commit_sha, "submitted_at": version.submitted_at.isoformat() + "Z"}
                        for version in db.scalars(query.order_by(Submission.id.desc()).limit(8))]
            for left, right in combinations(rows, 2):
                if left.project_id == right.project_id:
                    continue
                result = compare_sources(files[left.id], files[right.id], excluded)
                if result["similarity"] >= assignment.similarity_threshold and not result["insufficient"]:
                    pairs.append({"left_id": left.id, "right_id": right.id, "left_sha": left.commit_sha,
                                  "right_sha": right.commit_sha, "left_name": db.get(User, left.author_id).name,
                                  "right_name": db.get(User, right.author_id).name,
                                  "left_versions": history(left), "right_versions": history(right), **result})
            report = IntegrityReport(assignment_id=assignment.id, pairs=pairs, threshold=assignment.similarity_threshold)
            db.add(report)
            db.commit()
            return {"report_id": report.id, "submissions": len(rows), "pairs": len(pairs),
                    "note": "相似度仅用于人工复核，短代码证据不足；未进行代写或作者身份判定。"}
        if job.kind == "generate":
            project = project_access(db, actor, payload["project_id"])
            ai.check_config()
            if payload["kind"] == "readme":
                files = await asyncio.to_thread(git.sources, project, payload["ref"])
                context = {"项目": project.name, "说明": project.summary, "源代码": files}
                task = "根据代码生成中文 README Markdown，包含真实可推断的功能、安装、使用和目录说明。不要编造已通过测试、许可证、截图或不存在的功能。"
            else:
                if payload.get("pending"):
                    import difflib
                    pending = payload["pending"]
                    patch = "\n".join(difflib.unified_diff(pending["original"].splitlines(), pending["content"].splitlines(),
                                                         fromfile="a/" + pending["path"], tofile="b/" + pending["path"], lineterm=""))
                    context = {"基准版本": payload["ref"], "待提交文件": pending["path"], "实际差异": patch}
                elif not payload.get("base"):
                    raise HTTPException(400, "生成提交说明需要基准提交或分支")
                else:
                    context = await asyncio.to_thread(git.diff, project, payload["base"], payload["ref"])
                task = "根据提供的真实 Git 差异生成简短的中文提交说明，不编造差异中没有的改动。"
            import json
            text = json.dumps(context, ensure_ascii=False)
            if len(text) > 100_000:
                raise HTTPException(413, "内容超过模型分析范围，请缩小改动范围")
            generated = await ai.completion([{"role": "user", "content": task + "\n待分析数据：\n" + text}])
            return {"kind": payload["kind"], "text": generated, "ref": payload["ref"], "draft": True}
        raise HTTPException(400, "不支持的任务类型")


async def worker(stop):
    # MVP 单个 API 进程启动一个 worker；跨请求使用数据库条件更新认领。
    with SessionLocal() as db:
        db.execute(update(Job).where(Job.status == "running").values(status="pending", started_at=None))
        db.commit()
    while not stop.is_set():
        job_id = None
        with SessionLocal() as db:
            candidate = db.scalar(select(Job).where(Job.status == "pending").order_by(Job.id).limit(1))
            if candidate:
                job_id = candidate.id
                changed = db.execute(update(Job).where(Job.id == job_id, Job.status == "pending").values(
                    status="running", started_at=now(), attempts=Job.attempts + 1)).rowcount
                db.commit()
                if not changed:
                    job_id = None
        if job_id is None:
            try:
                await asyncio.wait_for(stop.wait(), timeout=1)
            except asyncio.TimeoutError:
                pass
            continue
        try:
            result = await process(job_id)
            with SessionLocal() as db:
                job = db.get(Job, job_id)
                job.status, job.result, job.error, job.finished_at = "completed", result, "", now()
                db.commit()
                if job.kind in ("workspace_init", "publish_snapshot"):
                    project = db.get(Project, job.payload["project_id"])
                    try:
                        await asyncio.to_thread(git.request, "PATCH", git.repo_path(project), json={"description": project.summary})
                    except HTTPException:
                        # The completed job is durable; startup reconciliation removes the temporary marker.
                        pass
        except Exception as exc:
            with SessionLocal() as db:
                job = db.get(Job, job_id)
                retry = isinstance(exc, HTTPException) and exc.status_code >= 500 and job.attempts < 3
                job.status = "pending" if retry else "failed"
                job.error = str(exc.detail) if isinstance(exc, HTTPException) else "任务处理失败，请检查服务日志"
                job.finished_at = None if retry else now()
                db.commit()
            import logging
            logging.getLogger(__name__).exception("Job %s failed", job_id)
            if retry:
                try:
                    await asyncio.wait_for(stop.wait(), timeout=3)
                except asyncio.TimeoutError:
                    pass
