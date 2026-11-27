"""보너스 1: LCS를 직접 구현한 텍스트 파일 줄 단위 비교."""

from pathlib import Path


def diff_lines(before: list[str], after: list[str]) -> list[tuple[str, str]]:
    """LCS 표로 공통(' ')/삭제('-')/추가('+') 줄을 구한다. O(nm) 시간/공간."""
    rows, columns = len(before), len(after)
    lengths = [[0] * (columns + 1) for _ in range(rows + 1)]
    for row in range(rows - 1, -1, -1):
        for column in range(columns - 1, -1, -1):
            if before[row] == after[column]:
                lengths[row][column] = lengths[row + 1][column + 1] + 1
            else:
                lengths[row][column] = max(lengths[row + 1][column], lengths[row][column + 1])

    result = []
    row = column = 0
    while row < rows and column < columns:
        if before[row] == after[column]:
            result.append((" ", before[row]))
            row += 1
            column += 1
        elif lengths[row + 1][column] >= lengths[row][column + 1]:
            result.append(("-", before[row]))
            row += 1
        else:
            result.append(("+", after[column]))
            column += 1
    while row < rows:
        result.append(("-", before[row]))
        row += 1
    while column < columns:
        result.append(("+", after[column]))
        column += 1
    return result


def compare_files(before_path: str, after_path: str) -> str:
    """UTF-8 파일을 비교한다. 파일을 변경하거나 저장하지 않는다."""
    before = Path(before_path).read_text(encoding="utf-8").splitlines()
    after = Path(after_path).read_text(encoding="utf-8").splitlines()
    lines = ["--- " + before_path, "+++ " + after_path]
    lines.extend(marker + " " + text for marker, text in diff_lines(before, after))
    return "\n".join(lines)
