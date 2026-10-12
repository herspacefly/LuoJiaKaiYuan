import argparse
import json
import secrets
import base64
from sqlalchemy import select
from .config import ROOT
from .db import SessionLocal
from .models import User, Course, Enrollment, Assignment, Project, Submission
from .schemas import UserIn
from .api import create_user
from .gitea import git
from .jobs import enqueue


def account(db, username, name, identity, role, password):
    existing = db.scalar(select(User).where(User.username == username))
    if existing:
        return existing
    person = create_user(db, UserIn(username=username, name=name, identity=identity, role=role, password=password))
    db.commit()
    return person


def initialize_admin():
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.role == "admin")):
            print("平台管理员已存在。")
            return
        password = "Lj!" + secrets.token_urlsafe(16)
        person = account(db, "admin", "平台管理员", "ADMIN001", "admin", password)
        path = ROOT / ".data" / "admin-account.json"
        path.write_text(json.dumps({"username": person.username, "password": password}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"管理员初始凭据已保存到 {path}，请首次登录后修改密码。")


def seed():
    with SessionLocal() as db:
        teacher = account(db, "teacher", "刘老师", "T2026001", "teacher", "Luojia!Demo2026")
        ta = account(db, "assistant", "陈助教", "TA2026001", "ta", "Luojia!Demo2026")
        first = account(db, "student", "林晚", "202610001", "student", "Luojia!Demo2026")
        second = account(db, "student2", "张晨", "202610002", "student", "Luojia!Demo2026")
        course = db.scalar(select(Course).where(Course.code == "CS101"))
        if not course:
            course = Course(name="程序设计基础", code="CS101", description="从第一行代码到协作开发，在实践中学习 Python、C/C++ 与代码版本管理。", owner_id=teacher.id)
            db.add(course)
            db.flush()
        for person, role in [(teacher, "teacher"), (ta, "ta"), (first, "student"), (second, "student")]:
            if not db.scalar(select(Enrollment).where(Enrollment.course_id == course.id, Enrollment.user_id == person.id)):
                db.add(Enrollment(course_id=course.id, user_id=person.id, role=role))
        db.commit()
        assignment = db.scalar(select(Assignment).where(Assignment.course_id == course.id, Assignment.title == "01 · 成绩统计与边界处理"))
        if not assignment:
            assignment = Assignment(course_id=course.id, title="01 · 成绩统计与边界处理", description="实现 summarize(scores)，返回平均分、最高分和最低分。空列表返回 None。", constraints="使用 Python；不得使用第三方库；不修改输入列表；平均值保留两位小数。", examples="输入 [80, 90, 100]，输出 {'average': 90.0, 'highest': 100, 'lowest': 80}。", languages=["python"])
            db.add(assignment)
            db.flush()
            db.add(Assignment(course_id=course.id, title="02 · 小组校园工具", description="小组共同实现一个解决校园实际问题的命令行工具，使用分支与合并请求协作。", constraints="提交 README 和源代码；说明成员分工；不得将密钥写入仓库。", team=True))
            db.commit()
        source = "def summarize(scores):\n    if not scores:\n        return None\n    total = 0\n    highest = scores[0]\n    lowest = scores[0]\n    for score in scores:\n        total += score\n        if score > highest:\n            highest = score\n        if score < lowest:\n            lowest = score\n    return {\n        'average': round(total / len(scores), 2),\n        'highest': highest,\n        'lowest': lowest,\n    }\n"
        for person in (first, second):
            project = db.scalar(select(Project).where(Project.owner_id == person.id, Project.repo == "score-summary"))
            if not project:
                git.request("POST", "/user/repos", actor=person, json={"name": "score-summary", "private": True, "auto_init": True, "default_branch": "main"})
                project = Project(name=f"{person.name}的编程练习", repo="score-summary", gitea_owner=person.username,
                                  owner_id=person.id, course_id=course.id, purpose="coursework", summary="成绩统计与边界条件处理，学习版本控制的第一步。", tags=["Python", "课程作业"])
                db.add(project)
                db.commit()
                git.ensure_hook(project)
                text = source if person.id == first.id else source.replace("scores", "values").replace("score in", "number in").replace("+= score", "+= number").replace("if score", "if number").replace("= score\n", "= number\n")
                git.request("POST", git.repo_path(project) + "/contents/main.py", actor=person,
                            json={"content": base64.b64encode(text.encode()).decode(), "message": "完成成绩统计与空列表处理", "branch": "main", "author": {"name": person.name, "email": person.email}})
            git.ensure_hook(project)
            if not db.scalar(select(Submission).where(Submission.assignment_id == assignment.id, Submission.author_id == person.id)):
                sha = git.request("GET", git.repo_path(project) + "/branches/main")["commit"]["id"]
                submission = Submission(assignment_id=assignment.id, project_id=project.id, author_id=person.id, commit_sha=sha)
                db.add(submission)
                db.flush()
                enqueue(db, "review", person, {"submission_id": submission.id})
                db.commit()
        showcase = db.scalar(select(Project).where(Project.owner_id == first.id, Project.repo == "campus-toolkit"))
        if not showcase:
            git.request("POST", "/user/repos", actor=first, json={"name": "campus-toolkit", "private": True, "auto_init": True, "default_branch": "main"})
            showcase = Project(name="校园学习工具箱", repo="campus-toolkit", gitea_owner=first.username, owner_id=first.id,
                               summary="整理学习清单，将一周的课程任务转换成清晰的待办事项。", published=True, tags=["Python", "校园工具", "示例作品"])
            db.add(showcase)
            db.commit()
            git.ensure_hook(showcase)
            readme = git.file(showcase, "README.md")
            git.request("PUT", git.repo_path(showcase) + "/contents/README.md", actor=first, json={"sha": readme["sha"], "content": base64.b64encode("# 校园学习工具箱\n\n这是珞珈开源的示例作品。\n\n## 使用\n\n`python tasks.py` 输出学习任务清单。\n\n此项目用于展示课程成果沉淀与中文代码阅读。\n".encode()).decode(), "message": "完善项目说明", "branch": "main"})
            git.request("POST", git.repo_path(showcase) + "/contents/tasks.py", actor=first, json={"content": base64.b64encode("tasks = ['复习程序设计', '完成成绩统计作业', '阅读小组成员的合并请求']\nfor index, task in enumerate(tasks, 1):\n    print(f'{index}. {task}')\n".encode()).decode(), "message": "添加学习清单工具", "branch": "main"})
        enqueue(db, "integrity", teacher, {"assignment_id": assignment.id})
        db.commit()
        for project in db.scalars(select(Project)):
            git.request("PATCH", git.repo_path(project), json={"private": not (project.purpose == "open" and project.published)})
    from .coursework import migrate_workspaces
    migrate_workspaces()
    print("示例课程已初始化。teacher / assistant / student / student2 的演示密码均为 Luojia!Demo2026。")
    print("演示账号仅用于本地试用，正式使用请重置或不执行 seed。")


def export_openapi():
    from .main import app
    (ROOT / "frontend" / "openapi.json").write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    from .bootstrap import prepare_gitea, initialize_gitea_token
    commands = {"init-admin": initialize_admin, "seed": seed, "openapi": export_openapi,
                "gitea-config": prepare_gitea, "gitea-token": initialize_gitea_token}
    from .coursework import migrate_workspaces
    commands["migrate-workspaces"] = migrate_workspaces
    from .maintenance import backup, prepare_database
    commands.update({"backup": backup, "prepare-db": prepare_database})
    parser.add_argument("command", choices=commands)
    args = parser.parse_args()
    commands[args.command]()
