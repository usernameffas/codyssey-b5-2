"""실행: python main.py 또는 python main.py --batch examples/demo.txt"""

import argparse
import shlex
import sys

from benchmark import render_csv, run_benchmarks
from diff_tools import compare_files
from repository import GitError, MiniGit


def format_commits(commits: list) -> str:
    """해시/작성자/시간/메시지를 모두 확인할 수 있는 로그 형식."""
    if not commits:
        return "(no commits)"
    return "\n".join(
        f"commit {node.hash} ({node.author}, {node.timestamp.isoformat(timespec='microseconds')})\n"
        f"  parents: {', '.join(node.parents) if node.parents else '(root)'}\n  {node.message}"
        for node in commits
    )


HELP = """INIT <user_name>                 저장소와 main 생성
BRANCH <name> | SWITCH <name>      브랜치 생성 / 이동
COMMIT <message>                  현재 HEAD의 자식 커밋 생성
LOG [--sort-by=date|author]        기본: 모든 부모가 자식보다 먼저
PATH <hash1> <hash2>               부모 연결을 무방향으로 보는 최단 경로
ANCESTORS <hash>                  모든 조상 조회
SEARCH <keyword>                  소문자 토큰 역색인 검색
SEARCH --author=<name>            작성자 역색인 검색
DIFF <file1> <file2>               보너스: 줄 단위 LCS 비교
MERGE <branch_name>               보너스: 두 부모를 가진 병합 커밋
BENCHMARK [size ...]              보너스: 두 정렬 알고리즘 실행 시간
HELP | EXIT | QUIT
공백이 있는 인자는 큰따옴표로 감싸세요."""


class Shell:
    """파싱/실행/출력을 분리해 REPL과 배치에서 같은 동작을 제공한다."""

    def __init__(self, repository: MiniGit | None = None):
        self.repository = repository if repository is not None else MiniGit()
        self.running = True

    def execute(self, line: str) -> str:
        try:
            arguments = shlex.split(line, comments=True)
        except ValueError:
            return "Invalid args: unmatched quotation"
        if not arguments:
            return ""
        command = arguments[0].upper()
        args = arguments[1:]
        try:
            return self._dispatch(command, args)
        except (OSError, UnicodeError) as error:
            return "File error: " + str(error)
        except (GitError, ValueError) as error:
            return str(error)

    def _dispatch(self, command: str, args: list[str]) -> str:
        repo = self.repository
        counts = {"INIT": 1, "BRANCH": 1, "SWITCH": 1, "COMMIT": 1,
                  "PATH": 2, "ANCESTORS": 1, "SEARCH": 1, "DIFF": 2,
                  "MERGE": 1, "HELP": 0, "EXIT": 0, "QUIT": 0}
        if command in counts and len(args) != counts[command]:
            raise GitError("Invalid args")
        if command == "INIT":
            repo.init(args[0])
            return "Initialized repository.\nCurrent branch: main\nCurrent user: " + repo.current_user
        if command == "BRANCH":
            repo.branch(args[0])
            return "Created branch: " + args[0]
        if command == "SWITCH":
            repo.switch(args[0])
            return "Switched to branch: " + args[0]
        if command == "COMMIT":
            node = repo.commit(args[0])
            return f"[{repo.current_branch} {node.hash}] {node.message}"
        if command == "LOG":
            if not args:
                return format_commits(repo.log())
            if len(args) != 1 or args[0] not in ("--sort-by=date", "--sort-by=author"):
                raise GitError("Invalid args")
            return format_commits(repo.log(sort_by=args[0].split("=", 1)[1]))
        if command == "PATH":
            path = repo.path(args[0], args[1])
            return "No path" if path is None else "Path: " + " -> ".join(path)
        if command == "ANCESTORS":
            return format_commits(repo.ancestors(args[0]))
        if command == "SEARCH":
            if args[0].startswith("--author="):
                author = args[0].split("=", 1)[1]
                if not author:
                    raise GitError("Invalid args")
                nodes = repo.search(author=author)
            elif args[0].startswith("--"):
                raise GitError("Invalid args")
            else:
                nodes = repo.search(keyword=args[0])
            return f"Found {len(nodes)} commit(s):\n" + format_commits(nodes)
        if command == "DIFF":
            return compare_files(args[0], args[1])
        if command == "MERGE":
            node = repo.merge(args[0])
            return f"[{repo.current_branch} {node.hash}] {node.message}\nparents: " + ", ".join(node.parents)
        if command == "BENCHMARK":
            try:
                sizes = tuple(int(value) for value in args) if args else (100, 500, 1000, 2000)
            except ValueError as error:
                raise GitError("Invalid args") from error
            if any(size < 1 for size in sizes):
                raise GitError("Invalid args")
            return render_csv(run_benchmarks(sizes)).rstrip()
        if command == "HELP":
            return HELP
        if command in ("EXIT", "QUIT"):
            self.running = False
            return "Bye."
        return "Unknown command: " + command


def run_batch(path: str) -> None:
    """UTF-8 명령 파일을 한 세션에서 실행한다. 파일/실제 Git 이력 변경은 없다."""
    shell = Shell()
    with open(path, encoding="utf-8") as stream:
        for line in stream:
            result = shell.execute(line)
            if result:
                print(result)
            if not shell.running:
                break


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", help="UTF-8 명령 파일을 프롬프트 없이 실행")
    options = parser.parse_args()
    if options.batch:
        try:
            run_batch(options.batch)
        except (OSError, UnicodeError) as error:
            print("File error: " + str(error), file=sys.stderr)
            return 1
        return 0
    shell = Shell()
    print("Mini Git | HELP로 명령어 확인 | EXIT 또는 QUIT로 종료")
    while shell.running:
        try:
            line = input("mini-git> ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye.")
            break
        result = shell.execute(line)
        if result:
            print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
