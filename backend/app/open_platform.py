"""Public-safe community APIs. Gitea remains canonical for Git, stars, forks, releases."""
import base64
from typing import Literal
from urllib.parse import quote, urlsplit
import yaml
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, or_, func, delete, update
from sqlalchemy.exc import IntegrityError
from .db import get_db, now
from .models import Project, ProjectMember, User, PublicProfile, Discussion, DiscussionReply, Workflow, Publication, Job, Conversation
from .auth import current_user, optional_user, project_access, serialize, record
from .gitea import git, validate_repo, validate_path
from .schemas import FileIn, ProjectIn, PullIn, IssueIn, BranchIn, PublishIn, MemberIn, StateIn
from .api import commit, add_project, write_file, add_branch, add_pull, merge_pull, add_issue, change_issue, add_project_member
from .config import settings

router = APIRouter(prefix="/api/v1/open")
Category = Literal["竞赛", "社团", "校园工具", "作业成果"]


class OpenProjectIn(ProjectIn):
    category: Category = "校园工具"


class OpenProjectOut(BaseModel):
    id: int
    name: str
    repo: str
    gitea_owner: str
    summary: str
    tags: list[str]
    category: str
    published: bool
    purpose: str
    forked_from_id: int | None
    owner_name: str
    writable: bool
    is_owner: bool
    clone_url: str
    created_at: str
    stars: int = 0
    forks: int = 0
    starred: bool = False
    ready: bool = True


class ProfileOut(BaseModel):
    username: str
    display_name: str
    bio: str
    projects: list[OpenProjectOut]


class ReplyOut(BaseModel):
    id: int
    discussion_id: int
    author: str
    body: str
    created_at: str
    updated_at: str
    editable: bool


class DiscussionOut(BaseModel):
    id: int
    project_id: int
    author: str
    category: str
    title: str
    body: str
    locked: bool
    answer_id: int | None
    created_at: str
    updated_at: str
    editable: bool
    replies: list[ReplyOut]


class ReleaseAssetOut(BaseModel):
    id: int
    name: str
    size: int
    url: str


class ReleaseOut(BaseModel):
    id: int
    name: str
    body: str
    tag_name: str
    draft: bool
    prerelease: bool
    created_at: str | None
    published_at: str | None
    target_commitish: str
    assets: list[ReleaseAssetOut]


class WorkflowOut(BaseModel):
    id: int
    project_id: int
    path: str
    name: str
    enabled: bool
    commit_sha: str
    updated_at: str


class WorkflowListOut(BaseModel):
    executor_available: Literal[False] = False
    message: str
    runs: list[dict] = []
    workflows: list[WorkflowOut]


class ProfileIn(BaseModel):
    display_name: str = Field(default="", max_length=80)
    bio: str = Field(default="", max_length=2000)


class DiscussionIn(BaseModel):
    category: Literal["交流", "问题", "想法", "公告"] = "交流"
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=20000)


class ReplyIn(BaseModel):
    body: str = Field(min_length=1, max_length=20000)


class ModerateIn(BaseModel):
    locked: bool | None = None
    answer_id: int | None = None


class ReleaseIn(BaseModel):
    tag_name: str = Field(min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]*$")
    name: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=20000)
    target_commitish: str = Field(default="main", max_length=100)
    draft: bool = True
    prerelease: bool = False


class ReleaseEditIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=20000)
    draft: bool
    prerelease: bool = False


class WorkflowIn(BaseModel):
    path: str = Field(pattern=r"^\.gitea/workflows/[^/]+\.ya?ml$", max_length=500)
    content: str = Field(min_length=1, max_length=100000)
    sha: str | None = None
    enabled: bool = False


class EnabledIn(BaseModel):
    enabled: bool


def open_access(db, user, project_id, *, write=False, owner=False):
    project = project_access(db, user, project_id, write=write, owner=owner)
    if project.purpose != "open":
        raise HTTPException(404, "课程工作区不属于开源平台")
    return project


def safe_git(data):
    if isinstance(data, list):
        return [safe_git(x) for x in data]
    if isinstance(data, dict):
        # Native Gitea account objects contain account emails/settings; only public handles are needed.
        if "login" in data and "id" in data:
            return {key: data[key] for key in ("login", "username", "avatar_url") if key in data}
        return {key: safe_git(value) for key, value in data.items()}
    return data


def view(db, user, project, *, native=False):
    profile = db.get(PublicProfile, project.owner_id)
    result = {key: value for key, value in serialize(project).items() if key not in ("owner_id", "course_id")}
    result.update(owner_name=(profile.display_name if profile and profile.display_name else project.gitea_owner),
        writable=False, is_owner=bool(user and (user.id == project.owner_id or user.role == "admin")),
        clone_url=f"{settings.gitea_url.rstrip('/')}/{project.gitea_owner}/{project.repo}.git")
    if user:
        try:
            project_access(db, user, project.id, write=True)
            result["writable"] = True
        except HTTPException:
            pass
    publication = db.scalar(select(Publication).where(Publication.project_id == project.id))
    result["ready"] = not publication or db.get(Job, publication.job_id).status == "completed"
    if native and result["ready"]:
        info = git.request("GET", git.repo_path(project))
        result.update(stars=info.get("stars_count", 0), forks=db.scalar(select(func.count()).select_from(Project).where(
            Project.forked_from_id == project.id, Project.published == True)))
        if user:
            try:
                git.request("GET", f"/user/starred/{project.gitea_owner}/{project.repo}", actor=user)
                result["starred"] = True
            except HTTPException as exc:
                if exc.status_code != 404:
                    raise
    return result


@router.get("/projects", response_model=list[OpenProjectOut])
def discover(q: str = "", category: str = "", sort: Literal["newest", "name", "stars"] = "newest",
             db=Depends(get_db), user=Depends(optional_user)):
    rows = db.scalars(select(Project).where(Project.purpose == "open", Project.published == True).order_by(Project.id.desc()))
    results = [view(db, user, x, native=sort == "stars") for x in rows
        if (not category or category == x.category) and q.lower() in (x.name + " " + x.repo + " " + x.summary + " " + " ".join(x.tags)).lower()]
    if sort == "name":
        results.sort(key=lambda x: x["name"])
    elif sort == "stars":
        results.sort(key=lambda x: x.get("stars", 0), reverse=True)
    return results


@router.get("/mine", response_model=list[OpenProjectOut])
def mine(db=Depends(get_db), user=Depends(current_user)):
    member_ids = select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)
    rows = db.scalars(select(Project).where(Project.purpose == "open", or_(Project.owner_id == user.id, Project.id.in_(member_ids))).order_by(Project.id.desc()))
    return [view(db, user, x) for x in rows]


@router.get("/stars", response_model=list[OpenProjectOut])
def stars(db=Depends(get_db), user=Depends(current_user)):
    keys = set()
    page = 1
    while True:
        entries = git.request("GET", "/user/starred", actor=user, params={"page": page, "limit": 100})
        keys.update((x["owner"]["login"], x["name"]) for x in entries)
        if len(entries) < 100:
            break
        page += 1
    result = []
    for project in db.scalars(select(Project).where(Project.purpose == "open")):
        if (project.gitea_owner, project.repo) in keys:
            try:
                open_access(db, user, project.id)
                result.append(view(db, user, project))
            except HTTPException:
                pass
    return result


@router.post("/projects", status_code=201, response_model=OpenProjectOut)
def create(data: OpenProjectIn, db=Depends(get_db), user=Depends(current_user)):
    if data.course_id is not None:
        raise HTTPException(400, "开源项目是独立仓库，作业请在课程页面完成")
    result = add_project(ProjectIn(**data.model_dump(exclude={"category"})), db, user)
    project = db.get(Project, result["id"])
    project.category = data.category
    commit(db)
    return view(db, user, project)


@router.get("/projects/{project_id}", response_model=OpenProjectOut)
def detail(project_id: int, db=Depends(get_db), user=Depends(optional_user)):
    return view(db, user, open_access(db, user, project_id), native=True)


@router.post("/projects/{project_id}/publish", response_model=OpenProjectOut)
def publish(project_id: int, data: PublishIn, db=Depends(get_db), user=Depends(current_user)):
    project = open_access(db, user, project_id, owner=True)
    publication = db.scalar(select(Publication).where(Publication.project_id == project_id))
    if publication and db.get(Job, publication.job_id).status != "completed":
        raise HTTPException(409, "快照发布任务尚未完成，请先在任务页处理")
    git.request("PATCH", git.repo_path(project), json={"private": not data.published, "description": data.summary})
    project.published, project.summary, project.tags = data.published, data.summary, data.tags
    record(db, user, "project.publish", project_id, {"published": data.published})
    commit(db)
    return view(db, user, project)


@router.put("/projects/{project_id}/star")
def star(project_id: int, db=Depends(get_db), user=Depends(current_user)):
    project = open_access(db, user, project_id)
    git.request("PUT", f"/user/starred/{project.gitea_owner}/{project.repo}", actor=user)
    return {"ok": True}


@router.delete("/projects/{project_id}/star")
def unstar(project_id: int, db=Depends(get_db), user=Depends(current_user)):
    project = open_access(db, user, project_id)
    git.request("DELETE", f"/user/starred/{project.gitea_owner}/{project.repo}", actor=user)
    return {"ok": True}


@router.post("/projects/{project_id}/fork", status_code=201, response_model=OpenProjectOut)
def fork(project_id: int, data: OpenProjectIn, db=Depends(get_db), user=Depends(current_user)):
    source = open_access(db, user, project_id)
    validate_repo(data.repo)
    if data.course_id is not None or db.scalar(select(Project).where(Project.gitea_owner == user.username, Project.repo == data.repo)):
        raise HTTPException(409, "目标仓库标识已存在或不是独立项目")
    # Native Gitea forks inherit visibility permanently. Use its official migration
    # API to preserve Git history in a private derivative, with upstream recorded here.
    remote = git.request("POST", "/repos/migrate", actor=user, timeout=120, json={
        "clone_addr": f"{settings.gitea_url.rstrip('/')}/{source.gitea_owner}/{source.repo}.git",
        "repo_name": data.repo, "repo_owner": user.username, "private": True, "service": "git",
        "description": data.summary, "mirror": False, "auth_username": "luojia-service", "auth_password": settings.token})
    project = Project(name=data.name, repo=remote["name"], gitea_owner=user.username, owner_id=user.id,
        summary=data.summary, tags=data.tags, category=data.category, purpose="open", published=False, forked_from_id=source.id)
    try:
        info = git.request("PATCH", git.repo_path(project), json={"private": True, "has_issues": True, "has_releases": True, "has_pull_requests": True})
        if info.get("private") is not True:
            raise HTTPException(502, "Git 服务未正确创建私有派生仓库，已取消派生")
        git.ensure_hook(project)
        db.add(project)
        record(db, user, "project.fork", source.id, {"repo": data.repo})
        commit(db)
    except Exception:
        db.rollback()
        git.request("DELETE", git.repo_path(project))
        raise
    return view(db, user, project)


@router.get("/profiles/{username}", response_model=ProfileOut)
def profile(username: str, db=Depends(get_db)):
    person = db.scalar(select(User).where(User.username == username, User.active == True))
    if not person:
        raise HTTPException(404, "公开主页不存在")
    public = db.get(PublicProfile, person.id)
    return {"username": person.username, "display_name": public.display_name if public and public.display_name else person.username,
        "bio": public.bio if public else "", "projects": [view(db, None, x) for x in db.scalars(select(Project).where(
            Project.owner_id == person.id, Project.purpose == "open", Project.published == True))]}


@router.put("/profile")
def save_profile(data: ProfileIn, db=Depends(get_db), user=Depends(current_user)):
    item = db.get(PublicProfile, user.id)
    if not item:
        item = PublicProfile(user_id=user.id)
        db.add(item)
    item.display_name, item.bio = data.display_name, data.bio
    commit(db)
    return {"username": user.username, **data.model_dump()}


@router.get("/projects/{project_id}/tree")
def tree(project_id: int, ref: str = "main", db=Depends(get_db), user=Depends(optional_user)):
    return git.tree(open_access(db, user, project_id), ref)


@router.get("/projects/{project_id}/file")
def file(project_id: int, path: str, ref: str = "main", db=Depends(get_db), user=Depends(optional_user)):
    data = git.file(open_access(db, user, project_id), path, ref)
    return {key: data[key] for key in ("name", "path", "sha", "text", "size") if key in data}


@router.get("/projects/{project_id}/archive")
def archive(project_id: int, ref: str = "main", db=Depends(get_db), user=Depends(optional_user)):
    project = open_access(db, user, project_id)
    sha = git.request("GET", git.repo_path(project) + "/git/commits/" + quote(ref, safe=""))["sha"]
    data = git.binary("GET", git.repo_path(project) + "/archive/" + sha + ".zip")
    return Response(data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{project.repo}-{sha[:8]}.zip"'})


def read_native(db, user, project_id, suffix, params=None):
    project = open_access(db, user, project_id)
    return safe_git(git.request("GET", git.repo_path(project) + suffix, params=params))


@router.get("/projects/{project_id}/branches")
def branches(project_id: int, db=Depends(get_db), user=Depends(optional_user)):
    return read_native(db, user, project_id, "/branches", {"limit": 100})


@router.get("/projects/{project_id}/commits")
def commits(project_id: int, ref: str = "main", db=Depends(get_db), user=Depends(optional_user)):
    return read_native(db, user, project_id, "/commits", {"sha": ref, "limit": 100})


@router.get("/projects/{project_id}/compare")
def compare(project_id: int, base: str, head: str, db=Depends(get_db), user=Depends(optional_user)):
    return read_native(db, user, project_id, "/compare/" + quote(base, safe="") + "..." + quote(head, safe=""))


@router.get("/projects/{project_id}/pulls")
def pulls(project_id: int, db=Depends(get_db), user=Depends(optional_user)):
    return read_native(db, user, project_id, "/pulls", {"state": "all", "limit": 100})


@router.get("/projects/{project_id}/issues")
def issues(project_id: int, db=Depends(get_db), user=Depends(optional_user)):
    return read_native(db, user, project_id, "/issues", {"state": "all", "type": "issues", "limit": 100})


@router.get("/projects/{project_id}/releases", response_model=list[ReleaseOut])
def releases(project_id: int, db=Depends(get_db), user=Depends(optional_user)):
    project = open_access(db, user, project_id)
    result = git.request("GET", git.repo_path(project) + "/releases", params={"limit": 100})
    owner = bool(user and (project.owner_id == user.id or user.role == "admin"))
    return [release_view(project, x) for x in result if owner or not x["draft"]]


def release_view(project, release):
    result = {key: release.get(key) for key in ("id", "name", "body", "tag_name", "draft", "prerelease", "created_at", "published_at", "target_commitish")}
    result["assets"] = [{"id": asset["id"], "name": asset["name"], "size": asset["size"],
        "url": f"/api/v1/open/projects/{project.id}/releases/{release['id']}/assets/{asset['id']}/download"} for asset in release.get("assets", [])]
    return result


@router.post("/projects/{project_id}/releases", status_code=201, response_model=ReleaseOut)
def create_release(project_id: int, data: ReleaseIn, db=Depends(get_db), user=Depends(current_user)):
    project = open_access(db, user, project_id, owner=True)
    sha = git.request("GET", git.repo_path(project) + "/git/commits/" + quote(data.target_commitish, safe=""))["sha"]
    # Existing tags must point to the requested version; never silently reuse a different tag.
    try:
        tag = git.request("GET", git.repo_path(project) + "/tags/" + quote(data.tag_name, safe=""))
        if tag["commit"]["sha"] != sha:
            raise HTTPException(409, "此版本标签已经绑定其他提交，请更换标签")
    except HTTPException as exc:
        if exc.status_code != 404:
            raise
    result = git.request("POST", git.repo_path(project) + "/releases", actor=user if user.role != "admin" else None,
        json={**data.model_dump(), "target_commitish": sha})
    return release_view(project, result)


@router.patch("/projects/{project_id}/releases/{release_id}", response_model=ReleaseOut)
def edit_release(project_id: int, release_id: int, data: ReleaseEditIn, db=Depends(get_db), user=Depends(current_user)):
    project = open_access(db, user, project_id, owner=True)
    result = git.request("PATCH", git.repo_path(project) + f"/releases/{release_id}", json=data.model_dump())
    return release_view(project, result)


def release_access(db, user, project_id, release_id):
    project = open_access(db, user, project_id)
    release = git.request("GET", git.repo_path(project) + f"/releases/{release_id}")
    if release["draft"] and not (user and (user.id == project.owner_id or user.role == "admin")):
        raise HTTPException(404, "版本草稿尚未发布")
    return project, release


@router.post("/projects/{project_id}/releases/{release_id}/assets")
async def upload_asset(project_id: int, release_id: int, file: UploadFile = File(...), db=Depends(get_db), user=Depends(current_user)):
    project = open_access(db, user, project_id, owner=True)
    data = await file.read(100 * 1024 * 1024 + 1)
    if len(data) > 100 * 1024 * 1024:
        raise HTTPException(413, "Release 附件上限为 100MB")
    name = (file.filename or "attachment").replace("\\", "/").split("/")[-1]
    result = git.binary("POST", git.repo_path(project) + f"/releases/{release_id}/assets",
        files={"attachment": (name, data, "application/octet-stream")}, params={"name": name})
    return {"id": result["id"], "name": result["name"], "size": result["size"]}


@router.get("/projects/{project_id}/releases/{release_id}/assets/{asset_id}/download")
def download_asset(project_id: int, release_id: int, asset_id: int, db=Depends(get_db), user=Depends(optional_user)):
    project, release = release_access(db, user, project_id, release_id)
    asset = next((x for x in release.get("assets", []) if x["id"] == asset_id), None)
    if not asset:
        raise HTTPException(404, "此版本没有该附件")
    url = urlsplit(asset["browser_download_url"])
    origin = urlsplit(settings.gitea_url)
    expected = f"/{project.gitea_owner}/{project.repo}/releases/download/{quote(release['tag_name'], safe='')}/{quote(asset['name'], safe='')}"
    if (url.scheme, url.netloc) != (origin.scheme, origin.netloc) or url.path != expected:
        raise HTTPException(502, "附件下载地址无效")
    data = git.download_attachment(url.path)
    return Response(data, media_type="application/octet-stream", headers={
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(asset["name"], safe="")})


def discussion_view(db, item, user=None):
    author = db.get(User, item.author_id)
    result = {key: value for key, value in serialize(item).items() if key != "author_id"}
    result["author"] = author.username
    project = db.get(Project, item.project_id)
    result["editable"] = bool(user and (user.id == item.author_id or user.id == project.owner_id or user.role == "admin"))
    result["replies"] = [{key: value for key, value in serialize(reply).items() if key != "author_id"} |
        {"author": db.get(User, reply.author_id).username, "editable": bool(user and (
            user.id == reply.author_id or user.id == project.owner_id or user.role == "admin"))}
        for reply in db.scalars(select(DiscussionReply).where(DiscussionReply.discussion_id == item.id).order_by(DiscussionReply.id))]
    return result


@router.get("/projects/{project_id}/discussions", response_model=list[DiscussionOut])
def discussions(project_id: int, db=Depends(get_db), user=Depends(optional_user)):
    open_access(db, user, project_id)
    return [discussion_view(db, x, user) for x in db.scalars(select(Discussion).where(Discussion.project_id == project_id).order_by(Discussion.id.desc()))]


@router.post("/projects/{project_id}/discussions", status_code=201, response_model=DiscussionOut)
def create_discussion(project_id: int, data: DiscussionIn, db=Depends(get_db), user=Depends(current_user)):
    open_access(db, user, project_id)
    item = Discussion(project_id=project_id, author_id=user.id, **data.model_dump())
    db.add(item)
    commit(db)
    return discussion_view(db, item, user)


def topic_access(db, user, project_id, discussion_id):
    project = open_access(db, user, project_id)
    item = db.get(Discussion, discussion_id)
    if not item or item.project_id != project_id:
        raise HTTPException(404, "讨论不存在")
    return project, item


def moderator(project, user):
    return user.id == project.owner_id or user.role == "admin"


@router.put("/projects/{project_id}/discussions/{discussion_id}", response_model=DiscussionOut)
def edit_discussion(project_id: int, discussion_id: int, data: DiscussionIn, db=Depends(get_db), user=Depends(current_user)):
    project, item = topic_access(db, user, project_id, discussion_id)
    if user.id != item.author_id and not moderator(project, user):
        raise HTTPException(403, "只能编辑本人内容")
    if item.locked and not moderator(project, user):
        raise HTTPException(409, "讨论已锁定")
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    if item.category != "问题":
        item.answer_id = None
    item.updated_at = now()
    commit(db)
    return discussion_view(db, item, user)


@router.post("/projects/{project_id}/discussions/{discussion_id}/replies", status_code=201, response_model=DiscussionOut)
def reply(project_id: int, discussion_id: int, data: ReplyIn, db=Depends(get_db), user=Depends(current_user)):
    _, item = topic_access(db, user, project_id, discussion_id)
    if item.locked:
        raise HTTPException(409, "讨论已锁定，不能回复")
    db.add(DiscussionReply(discussion_id=discussion_id, author_id=user.id, body=data.body))
    commit(db)
    return discussion_view(db, item, user)


@router.put("/projects/{project_id}/discussions/{discussion_id}/replies/{reply_id}", response_model=DiscussionOut)
def edit_reply(project_id: int, discussion_id: int, reply_id: int, data: ReplyIn, db=Depends(get_db), user=Depends(current_user)):
    project, item = topic_access(db, user, project_id, discussion_id)
    response = db.get(DiscussionReply, reply_id)
    if not response or response.discussion_id != item.id:
        raise HTTPException(404, "回复不存在")
    if response.author_id != user.id and not moderator(project, user):
        raise HTTPException(403, "只能编辑本人内容")
    if item.locked and not moderator(project, user):
        raise HTTPException(409, "讨论已锁定")
    response.body, response.updated_at = data.body, now()
    commit(db)
    return discussion_view(db, item, user)


@router.patch("/projects/{project_id}/discussions/{discussion_id}", response_model=DiscussionOut)
def moderate(project_id: int, discussion_id: int, data: ModerateIn, db=Depends(get_db), user=Depends(current_user)):
    project, item = topic_access(db, user, project_id, discussion_id)
    if "locked" in data.model_fields_set and not moderator(project, user):
        raise HTTPException(403, "仅负责人或管理员可锁定讨论")
    if "answer_id" in data.model_fields_set:
        if item.category != "问题":
            raise HTTPException(400, "仅问题分类可以标记答案")
        if user.id != item.author_id and not moderator(project, user):
            raise HTTPException(403, "仅提问者或管理者可标记答案")
        answer = db.get(DiscussionReply, data.answer_id) if data.answer_id else None
        if data.answer_id and (not answer or answer.discussion_id != item.id):
            raise HTTPException(400, "答案必须是当前主题的回复")
        item.answer_id = data.answer_id
    if data.locked is not None:
        item.locked = data.locked
    item.updated_at = now()
    commit(db)
    return discussion_view(db, item, user)


TEMPLATES = [{"name": "Python 语法检查", "path": ".gitea/workflows/python.yml", "content":
    "name: Python 语法检查\non: [push, pull_request]\njobs:\n  check:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - run: python -m compileall .\n"},
    {"name": "Node.js 构建", "path": ".gitea/workflows/node.yml", "content":
    "name: Node.js 构建\non: [push, pull_request]\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - run: npm ci\n      - run: npm run build\n"}]


def validate_yaml(content):
    try:
        # BaseLoader accepts only standard YAML values and preserves the 'on' key.
        value = yaml.load(content, Loader=yaml.BaseLoader)
    except yaml.YAMLError as exc:
        raise HTTPException(422, "YAML 语法错误：" + str(exc).split("\n")[0][:160]) from exc
    if not isinstance(value, dict) or not isinstance(value.get("jobs"), dict) or not value["jobs"] or "on" not in value:
        raise HTTPException(422, "工作流必须包含 on 触发条件和非空 jobs 对象")
    for job in value["jobs"].values():
        if not isinstance(job, dict) or not isinstance(job.get("steps"), list) or not job["steps"] or "runs-on" not in job:
            raise HTTPException(422, "每个任务必须包含 runs-on 和非空 steps 列表")
        if any(not isinstance(step, dict) or not ("run" in step or "uses" in step) for step in job["steps"]):
            raise HTTPException(422, "每个步骤必须包含 run 或 uses")
    return str(value.get("name", "工作流"))[:160]


@router.get("/workflow-templates")
def templates():
    return TEMPLATES


@router.post("/workflow-validate")
def validate_workflow(data: WorkflowIn, user=Depends(current_user)):
    validate_path(data.path)
    return {"valid": True, "name": validate_yaml(data.content), "executor_available": False}


@router.get("/projects/{project_id}/workflows", response_model=WorkflowListOut)
def workflows(project_id: int, db=Depends(get_db), user=Depends(optional_user)):
    project = open_access(db, user, project_id)
    head = git.request("GET", git.repo_path(project) + "/git/commits/main")["sha"]
    paths = {item["path"] for item in git.tree(project, head)
        if item["path"].startswith(".gitea/workflows/") and item["path"].count("/") == 2
        and item["path"].endswith((".yml", ".yaml"))}
    stored = list(db.scalars(select(Workflow).where(Workflow.project_id == project_id)))
    missing = paths - {item.path for item in stored}
    if len(paths) > 100:
        raise HTTPException(413, "单仓库流程管理上限为 100 个工作流文件")
    # Derived index: files imported by Fork/snapshot or pushed with Git appear
    # with disabled configuration. Never inherit an upstream enabled flag.
    if missing:
        for path in sorted(missing):
            db.add(Workflow(project_id=project_id, path=path, name=path.split("/")[-1], enabled=False, commit_sha=head))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()  # Another reader indexed the same immutable files.
        stored = list(db.scalars(select(Workflow).where(Workflow.project_id == project_id)))
    return {"executor_available": False, "message": "尚未接入执行器", "runs": [],
        "workflows": [serialize(x) for x in stored if x.path in paths]}


@router.put("/projects/{project_id}/workflows")
def save_workflow(project_id: int, data: WorkflowIn, db=Depends(get_db), user=Depends(current_user)):
    project = open_access(db, user, project_id, write=True)
    validate_path(data.path)
    name = validate_yaml(data.content)
    result = write_file(project_id, FileIn(path=data.path, content=data.content, message="更新工作流配置", sha=data.sha), db, user)
    item = db.scalar(select(Workflow).where(Workflow.project_id == project.id, Workflow.path == data.path))
    if not item:
        item = Workflow(project_id=project.id, path=data.path)
        db.add(item)
    item.name, item.enabled, item.commit_sha, item.updated_at = name, data.enabled, result["commit"]["sha"], now()
    commit(db)
    return {**serialize(item), "executor_available": False}


@router.patch("/projects/{project_id}/workflows/{workflow_id}", response_model=WorkflowOut)
def toggle_workflow(project_id: int, workflow_id: int, data: EnabledIn, db=Depends(get_db), user=Depends(current_user)):
    open_access(db, user, project_id, write=True)
    item = db.get(Workflow, workflow_id)
    if not item or item.project_id != project_id:
        raise HTTPException(404, "工作流不存在")
    item.enabled, item.updated_at = data.enabled, now()
    commit(db)
    return serialize(item)


@router.post("/projects/{project_id}/workflows/{workflow_id}/run")
def run_workflow(project_id: int, workflow_id: int, db=Depends(get_db), user=Depends(current_user)):
    open_access(db, user, project_id, write=True)
    raise HTTPException(503, "尚未接入执行器，当前仅支持工作流配置管理，不能执行流程")


@router.put("/projects/{project_id}/file")
def save_file(project_id: int, data: FileIn, db=Depends(get_db), user=Depends(current_user)):
    open_access(db, user, project_id, write=True)
    return write_file(project_id, data, db, user)


@router.post("/projects/{project_id}/branches")
def create_branch(project_id: int, data: BranchIn, db=Depends(get_db), user=Depends(current_user)):
    open_access(db, user, project_id, write=True)
    return add_branch(project_id, data, db, user)


@router.post("/projects/{project_id}/pulls")
def create_pull(project_id: int, data: PullIn, db=Depends(get_db), user=Depends(current_user)):
    open_access(db, user, project_id, write=True)
    return safe_git(add_pull(project_id, data, db, user))


@router.post("/projects/{project_id}/pulls/{number}/merge")
def merge(project_id: int, number: int, db=Depends(get_db), user=Depends(current_user)):
    open_access(db, user, project_id, owner=True)
    return merge_pull(project_id, number, db, user)


@router.post("/projects/{project_id}/issues")
def create_issue(project_id: int, data: IssueIn, db=Depends(get_db), user=Depends(current_user)):
    project = open_access(db, user, project_id)
    if not project.published:
        project_access(db, user, project_id, write=True)
    if data.assignees:
        project_access(db, user, project_id, write=True)
        return safe_git(add_issue(project_id, data, db, user))
    return safe_git(git.request("POST", git.repo_path(project) + "/issues", actor=user, json=data.model_dump()))


@router.patch("/projects/{project_id}/issues/{number}")
def edit_issue(project_id: int, number: int, data: StateIn, db=Depends(get_db), user=Depends(current_user)):
    open_access(db, user, project_id, write=True)
    return safe_git(change_issue(project_id, number, data, db, user))


@router.post("/projects/{project_id}/members")
def add_member(project_id: int, data: MemberIn, db=Depends(get_db), user=Depends(current_user)):
    open_access(db, user, project_id, owner=True)
    return add_project_member(project_id, data, db, user)


@router.get("/projects/{project_id}/raw")
def raw_file(project_id: int, path: str, ref: str = "main", db=Depends(get_db), user=Depends(optional_user)):
    project = open_access(db, user, project_id)
    validate_path(path)
    data = git.request("GET", git.repo_path(project) + "/contents/" + quote(path, safe="/"), params={"ref": ref})
    if isinstance(data, list):
        raise HTTPException(400, "请选择文件")
    if data.get("size", 0) > 10 * 1024 * 1024:
        raise HTTPException(413, "大文件请使用 Git clone 或项目代码归档下载")
    return Response(base64.b64decode(data.get("content", "")), media_type="application/octet-stream", headers={
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(path.split("/")[-1], safe="")})


@router.delete("/projects/{project_id}")
def delete_project(project_id: int, db=Depends(get_db), user=Depends(current_user)):
    project = open_access(db, user, project_id, owner=True)
    publication = db.scalar(select(Publication).where(Publication.project_id == project_id))
    if publication and db.get(Job, publication.job_id).status != "completed":
        raise HTTPException(409, "先处理进行中或失败的发布任务，再删除仓库")
    git.request("DELETE", git.repo_path(project))
    topics = select(Discussion.id).where(Discussion.project_id == project_id)
    db.execute(delete(DiscussionReply).where(DiscussionReply.discussion_id.in_(topics)))
    for model in (Discussion, Workflow, ProjectMember, Publication, Conversation):
        db.execute(delete(model).where(model.project_id == project_id))
    db.execute(update(Project).where(Project.forked_from_id == project_id).values(forked_from_id=None))
    record(db, user, "project.delete", project_id, {"repo": project.repo})
    db.delete(project)
    commit(db)
    return {"ok": True}


@router.get("/projects/{project_id}/members")
def members(project_id: int, db=Depends(get_db), user=Depends(current_user)):
    from .api import project_members
    open_access(db, user, project_id)
    return project_members(project_id, db, user)
