from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator

Role = Literal["student", "teacher", "ta", "admin"]


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


class UserIn(BaseModel):
    username: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{1,79}$")
    identity: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=80)
    role: Role = "student"
    email: str = Field(default="", max_length=160)
    password: str = Field(min_length=8, max_length=200)


class PasswordIn(BaseModel):
    password: str = Field(min_length=8, max_length=200)


class CourseIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    code: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=10000)


class EnrollmentIn(BaseModel):
    user_id: int | None = None
    username: str | None = None
    role: Literal["student", "teacher", "ta"] = "student"


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    repo: str = Field(min_length=1, max_length=80)
    course_id: int | None = None
    summary: str = Field(default="", max_length=5000)
    tags: list[str] = Field(default_factory=list, max_length=10)


class MemberIn(BaseModel):
    user_id: int | None = None
    username: str | None = None
    permission: Literal["read", "write"] = "write"


class PublishIn(BaseModel):
    published: bool
    summary: str = Field(default="", max_length=5000)
    tags: list[str] = Field(default_factory=list, max_length=10)


class AssignmentIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=20000)
    constraints: str = Field(default="", max_length=10000)
    examples: str = Field(default="", max_length=10000)
    languages: list[Literal["python", "c", "cpp", "java", "javascript", "typescript"]] = Field(default_factory=lambda: ["python", "c", "cpp", "java", "javascript", "typescript"], min_length=1)
    deadline: datetime | None = None
    max_score: float = Field(default=100, gt=0, le=10000)
    team: bool = False
    template_project_id: int | None = None
    similarity_threshold: float = Field(default=0.8, ge=0, le=1)

    @field_validator("deadline")
    @classmethod
    def utc_deadline(cls, value):
        if value:
            if value.tzinfo is None:
                raise ValueError("截止时间必须带时区")
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class FileIn(BaseModel):
    path: str = Field(min_length=1, max_length=500)
    content: str = Field(max_length=500000)
    message: str = Field(min_length=1, max_length=1000)
    branch: str = Field(default="main", min_length=1, max_length=100)
    sha: str | None = None


class BranchIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    source: str = "main"


class PullIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=20000)
    head: str
    base: str = "main"


class IssueIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=20000)
    assignees: list[str] = Field(default_factory=list)


class StateIn(BaseModel):
    state: Literal["open", "closed"]


class SubmissionIn(BaseModel):
    project_id: int
    branch: str = "main"


class ReviewIn(BaseModel):
    outcome: Literal["approved", "revision_requested", "graded"]
    score: float | None = Field(default=None, ge=0)
    reason: str = Field(default="", max_length=10000)


class ChatIn(BaseModel):
    project_id: int
    path: str
    ref: str = "main"
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: int | None = None


class GenerateIn(BaseModel):
    project_id: int
    ref: str = "main"
    base: str | None = None
    kind: Literal["readme", "commit"]
    path: str | None = Field(default=None, max_length=500)
    content: str | None = Field(default=None, max_length=500000)
    blob_sha: str | None = None

    @model_validator(mode="after")
    def pending_file(self):
        if (self.path is None) != (self.content is None):
            raise ValueError("待提交代码需同时提供文件路径和内容")
        if self.path is not None and self.kind != "commit":
            raise ValueError("待提交代码仅用于生成提交说明")
        return self


class VerdictIn(BaseModel):
    left_id: int
    right_id: int
    verdict: Literal["pending", "cleared", "needs_review", "confirmed"]
    note: str = Field(default="", max_length=10000)

