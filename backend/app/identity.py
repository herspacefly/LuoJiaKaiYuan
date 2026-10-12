"""学校 SSO 的扩展契约。首版只有本地 Gitea 验证，不伪装为已接入。"""
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ExternalIdentity:
    provider: str
    subject: str
    name: str
    identity: str


class SchoolIdentityProvider(Protocol):
    def start_login(self, state: str, redirect_uri: str) -> str: ...
    async def resolve_callback(self, code: str, redirect_uri: str) -> ExternalIdentity: ...

