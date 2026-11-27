"""커밋 DAG의 위상 정렬, 무방향 최단 경로, 조상 탐색."""

from algorithms import merge_sort


def topological_order(commits: dict) -> list[str]:
    """Kahn 알고리즘으로 모든 부모를 자식보다 먼저 반환한다. O(V + E)."""
    indegree = {commit_hash: len(node.parents) for commit_hash, node in commits.items()}
    children = {commit_hash: [] for commit_hash in commits}
    for commit_hash, node in commits.items():
        for parent in node.parents:
            if parent not in commits:
                raise ValueError("Missing parent: " + parent)
            children[parent].append(commit_hash)

    queue = [commit_hash for commit_hash in commits if indegree[commit_hash] == 0]
    result = []
    cursor = 0
    while cursor < len(queue):
        current = queue[cursor]
        cursor += 1
        result.append(current)
        for child in children[current]:
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)
    if len(result) != len(commits):
        raise ValueError("Commit graph contains a cycle")
    return result


def shortest_path(commits: dict, start: str, goal: str) -> list[str] | None:
    """부모 연결을 무방향 간선으로 해석하고 BFS로 최단 경로를 구한다.

    같은 길이의 후보에서는 hash->hash 문자열이 가장 작은 경로를 선택한다.
    이웃을 직접 구현한 병합 정렬로 방문하므로 BFS의 첫 발견이 정답이다.
    해시는 16진수 문자열이며 '-'가 들어가지 않는다. 구분자까지 비교하면
    한 해시가 다른 해시의 접두사인 경우에도 문자열 경로 순서를 유지한다.
    """
    if start not in commits:
        raise KeyError(start)
    if goal not in commits:
        raise KeyError(goal)
    neighbors = {commit_hash: [] for commit_hash in commits}
    for commit_hash, node in commits.items():
        for parent in node.parents:
            neighbors[commit_hash].append(parent)
            neighbors[parent].append(commit_hash)

    queue = [start]
    previous = {start: None}
    cursor = 0
    while cursor < len(queue):
        current = queue[cursor]
        cursor += 1
        if current == goal:
            path = []
            while current is not None:
                path.append(current)
                current = previous[current]
            path.reverse()
            return path
        for neighbor in merge_sort(neighbors[current], key=lambda value: value + "->"):
            if neighbor not in previous:
                previous[neighbor] = current
                queue.append(neighbor)
    return None


def ancestor_hashes(commits: dict, start: str) -> set[str]:
    """자기 자신을 제외한 모든 조상을 반복 DFS로 찾는다. O(V + E)."""
    if start not in commits:
        raise KeyError(start)
    visited = set()
    stack = list(commits[start].parents)
    while stack:
        current = stack.pop()
        if current not in visited:
            visited.add(current)
            stack.extend(commits[current].parents)
    return visited
