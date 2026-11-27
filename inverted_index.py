"""키워드/작성자별 posting list로 전체 커밋 순회 없이 검색한다."""


class InvertedIndex:
    """공백으로 나눈 소문자 토큰과 원래 작성자명을 인덱싱한다."""

    def __init__(self):
        self.keywords: dict[str, list[str]] = {}
        self.authors: dict[str, list[str]] = {}

    def add(self, commit) -> None:
        """한 커밋에서 같은 토큰이 반복되어도 한 번만 기록한다."""
        seen = set()
        for token in commit.message.lower().split():
            if token not in seen:
                self.keywords.setdefault(token, []).append(commit.hash)
                seen.add(token)
        self.authors.setdefault(commit.author, []).append(commit.hash)

    def search_keyword(self, query: str) -> list[str]:
        """단일 토큰 검색; 여러 토큰을 주면 posting list의 AND 교집합."""
        tokens = query.lower().split()
        if not tokens:
            return []
        candidates = list(self.keywords.get(tokens[0], ()))
        for token in tokens[1:]:
            allowed = set(self.keywords.get(token, ()))
            candidates = [value for value in candidates if value in allowed]
        return candidates

    def search_author(self, author: str) -> list[str]:
        """작성자 이름은 대소문자와 공백을 포함해 정확히 일치시킨다."""
        return list(self.authors.get(author, ()))
