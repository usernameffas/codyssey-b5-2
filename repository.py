"""Mini Git의 저장소, 브랜치, 커밋 및 보너스 merge 구현."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

from algorithms import merge_sort
from graph import ancestor_hashes, shortest_path, topological_order
from inverted_index import InvertedIndex


class GitError(ValueError):
    """CLI에 그대로 표시할 수 있는 입력/저장소 상태 오류."""


@dataclass(frozen=True)
class Commit:
    """부모가 이미 존재하는 불변 노드이므로 새 커밋이 순환을 만들 수 없다."""

    hash: str
    message: str
    author: str
    timestamp: datetime
    parents: tuple[str, ...]


class MiniGit:
    """한 세션의 메타데이터를 메모리에 저장한다. 외부 Git 실행은 없다."""

    def __init__(self, clock: Callable | None = None):
        self.commits: dict[str, Commit] = {}
        self.branches: dict[str, str | None] = {}
        self.current_branch: str | None = None
        self.current_user: str | None = None
        self.index = InvertedIndex()
        self._sequence = 0
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def _require_init(self) -> None:
        if self.current_branch is None:
            raise GitError("Repository not initialized. Use INIT <user_name>")

    def init(self, user_name: str) -> None:
        """최초 한 번 main과 사용자를 설정한다. 재호출로 이력을 지우지 않는다."""
        if not user_name.strip():
            raise GitError("Invalid args")
        if self.current_branch is not None:
            raise GitError("Repository already initialized")
        self.current_user = user_name
        self.current_branch = "main"
        self.branches["main"] = None

    @property
    def head(self) -> str | None:
        self._require_init()
        return self.branches[self.current_branch]

    def branch(self, name: str) -> None:
        """현재 커밋을 가리키는 새 브랜치. 첫 커밋 전 빈 브랜치도 허용한다."""
        self._require_init()
        if not name.strip():
            raise GitError("Invalid args")
        if name in self.branches:
            raise GitError("Branch already exists: " + name)
        self.branches[name] = self.head

    def switch(self, name: str) -> None:
        self._require_init()
        if name not in self.branches:
            raise GitError("Unknown branch: " + name)
        self.current_branch = name

    def _create_commit(self, message: str, parents: tuple[str, ...]) -> Commit:
        """단조 증가 ID를 사용해 내용/시간이 같아도 세션 내 유일성을 보장한다."""
        if not message.strip():
            raise GitError("Invalid args")
        for parent in parents:
            self.require_commit(parent)
        timestamp = self._clock()
        if not isinstance(timestamp, datetime):
            raise GitError("Clock must return a datetime")
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        self._sequence += 1
        commit_hash = format(self._sequence, "08x")
        commit = Commit(commit_hash, message, self.current_user, timestamp, parents)
        self.commits[commit_hash] = commit
        self.index.add(commit)
        self.branches[self.current_branch] = commit_hash
        return commit

    def commit(self, message: str) -> Commit:
        self._require_init()
        parent = self.head
        return self._create_commit(message, () if parent is None else (parent,))

    def merge(self, branch_name: str) -> Commit:
        """현재/대상 HEAD를 두 부모로 갖는 메타데이터 병합 커밋을 만든다."""
        self._require_init()
        if branch_name not in self.branches:
            raise GitError("Unknown branch: " + branch_name)
        current = self.head
        target = self.branches[branch_name]
        if current is None or target is None:
            raise GitError("Both branches need at least one commit")
        if current == target:
            raise GitError("Already up to date")
        return self._create_commit(
            "Merge branch '" + branch_name + "' into '" + self.current_branch + "'",
            (current, target),
        )

    def require_commit(self, commit_hash: str) -> Commit:
        if commit_hash not in self.commits:
            raise GitError("Unknown commit: " + commit_hash)
        return self.commits[commit_hash]

    def log(self, sort_by: str | None = None) -> list[Commit]:
        """기본 LOG는 전체 DAG의 부모 우선 순서, 옵션 LOG는 지정 키 오름차순."""
        self._require_init()
        if sort_by is None:
            return [self.commits[value] for value in topological_order(self.commits)]
        if sort_by not in ("date", "author"):
            raise GitError("Invalid args")
        key = (lambda node: node.timestamp) if sort_by == "date" else (lambda node: node.author)
        return merge_sort(self.commits.values(), key=key)

    def path(self, start: str, goal: str) -> list[str] | None:
        self._require_init()
        self.require_commit(start)
        self.require_commit(goal)
        return shortest_path(self.commits, start, goal)

    def ancestors(self, commit_hash: str) -> list[Commit]:
        """모든 조상을 중복 없이 반환한다. 출력도 부모 우선 순서로 맞춘다."""
        self._require_init()
        self.require_commit(commit_hash)
        selected = ancestor_hashes(self.commits, commit_hash)
        return [node for node in self.log() if node.hash in selected]

    def search(self, keyword: str | None = None, author: str | None = None) -> list[Commit]:
        self._require_init()
        hashes = (self.index.search_author(author) if author is not None
                  else self.index.search_keyword(keyword or ""))
        return [self.commits[value] for value in hashes]
