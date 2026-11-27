"""직접 구현한 안정 정렬 두 가지. 표준 정렬 API를 사용하지 않는다."""

from typing import Callable, Iterable, TypeVar

T = TypeVar("T")


def merge_sort(values: Iterable[T], key: Callable = lambda item: item) -> list[T]:
    """새 목록을 반환하는 안정 병합 정렬. 시간 O(n log n), 보조 공간 O(n)."""
    source = list(values)
    size = len(source)
    target = [None] * size
    width = 1
    while width < size:
        for start in range(0, size, width * 2):
            middle = min(start + width, size)
            end = min(start + width * 2, size)
            left, right = start, middle
            for destination in range(start, end):
                # 같은 키에서는 왼쪽을 먼저 선택해 원래 순서를 지킨다.
                if right == end or (
                    left < middle and key(source[left]) <= key(source[right])
                ):
                    target[destination] = source[left]
                    left += 1
                else:
                    target[destination] = source[right]
                    right += 1
        source, target = target, source
        width *= 2
    return source


def insertion_sort(values: Iterable[T], key: Callable = lambda item: item) -> list[T]:
    """새 목록을 반환하는 안정 삽입 정렬. 평균/최악 O(n²), 최선 O(n)."""
    result = list(values)
    for index in range(1, len(result)):
        value = result[index]
        value_key = key(value)
        previous = index - 1
        while previous >= 0 and key(result[previous]) > value_key:
            result[previous + 1] = result[previous]
            previous -= 1
        result[previous + 1] = value
    return result
