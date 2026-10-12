"""平台工作台响应契约，由 OpenAPI 生成前端类型。Gitea 原生响应沿用官方协议。"""
from datetime import datetime
from typing import Any
from pydantic import BaseModel
from .schemas import Role
from .ai import Assessment, Finding


class UserOut(BaseModel):
    id: int
    username: str
    identity: str
    name: str
    email: str
    role: Role
    gitea_id: int
    active: bool
    created_at: datetime


class SessionOut(BaseModel):
    user: UserOut
    csrf: str


class CourseOut(BaseModel):
    id: int
    name: str
    code: str
    description: str
    owner_id: int
    created_at: datetime


class CourseView(CourseOut):
    my_role: str
    members: int


class ProjectView(BaseModel):
    id: int
    name: str
    repo: str
    gitea_owner: str
    owner_id: int
    course_id: int | None
    summary: str
    tags: list[str]
    published: bool
    created_at: datetime
    owner_name: str
    writable: bool
    is_owner: bool
    clone_url: str
    purpose: str = "open"
    category: str = "校园工具"
    forked_from_id: int | None = None


class AssignmentOut(BaseModel):
    id: int
    course_id: int
    title: str
    description: str
    constraints: str
    examples: str
    languages: list[str]
    deadline: datetime | None
    max_score: float
    team: bool
    template_project_id: int | None
    template_sha: str | None
    similarity_threshold: float
    created_at: datetime


class AssignmentView(AssignmentOut):
    course_name: str
    my_role: str


class AssignmentProgress(AssignmentView):
    submitted: int
    total: int
    submission_count: int
    my_status: str
    pending: int


class ReviewOut(BaseModel):
    id: int
    submission_id: int
    reviewer_id: int
    reviewer_name: str
    outcome: str
    score: float | None
    reason: str
    created_at: datetime


class StaticReport(BaseModel):
    files: int
    languages: list[str]
    issues: list[Finding]
    executed: bool
    note: str


class AssessmentOut(Assessment):
    executed: bool


class AnalysisOut(BaseModel):
    commit_sha: str
    static: StaticReport
    assessment: AssessmentOut | None
    ai_available: bool
    ai_message: str | None = None


class SubmissionView(BaseModel):
    id: int
    assignment_id: int
    project_id: int
    author_id: int
    author_name: str
    project_name: str
    commit_sha: str
    branch: str
    status: str
    score: float | None
    feedback: str
    ai_report: AnalysisOut | None
    submitted_at: datetime
    reviews: list[ReviewOut]
    can_publish: bool = False


class SubmissionCreated(SubmissionView):
    job_id: int


class StatsOut(BaseModel):
    courses: int
    projects: int
    submissions: int
    pending: int
    similar_pairs: int


class ChartValue(BaseModel):
    name: str
    value: int


class DashboardOut(BaseModel):
    courses: list[CourseView]
    assignments: list[AssignmentProgress]
    projects: list[ProjectView]
    stats: StatsOut
    grade_distribution: list[ChartValue]
    common_issues: list[ChartValue]


class JobOut(BaseModel):
    id: int
    kind: str
    actor_id: int
    payload: dict[str, Any]
    status: str
    result: dict[str, Any] | None
    error: str
    attempts: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class WorkspaceView(BaseModel):
    id: int
    assignment_id: int
    owner_id: int
    project_id: int
    legacy_project_id: int | None
    job_id: int | None
    created_at: datetime
    project: ProjectView
    status: str
    error: str
    progress: str


class CourseProgressOut(AssignmentOut):
    my_status: str
    score: float | None
    feedback: str
    submissions: int
    pending: int
