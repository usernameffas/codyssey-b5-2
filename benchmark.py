"""보너스 3: 병합/삽입 정렬의 실제 실행 시간 비교 및 CSV 출력."""

import argparse
import csv
import io
import random
import time

from algorithms import insertion_sort, merge_sort


def run_benchmarks(sizes=(100, 500, 1000, 2000), repeat=3, seed=20261025) -> list[dict]:
    """같은 입력을 두 알고리즘에 주고 반복 측정의 중앙값을 밀리초로 반환한다."""
    if repeat < 1 or not sizes or any(size < 1 for size in sizes):
        raise ValueError("sizes and repeat must be positive")
    generator = random.Random(seed)
    rows = []
    for size in sizes:
        source = [generator.randrange(max(size, 2)) for _ in range(size)]
        expected = None
        for name, algorithm in (("merge_sort", merge_sort), ("insertion_sort", insertion_sort)):
            durations = []
            for _ in range(repeat):
                started = time.perf_counter()
                result = algorithm(source)
                durations.append((time.perf_counter() - started) * 1000)
                if len(result) != size or any(result[i] > result[i + 1] for i in range(size - 1)):
                    raise AssertionError("Algorithm returned invalid order")
                if expected is None:
                    expected = result
                elif result != expected:
                    raise AssertionError("Algorithms disagree")
            ordered = merge_sort(durations)
            middle = len(ordered) // 2
            median = (ordered[middle] if len(ordered) % 2 else
                      (ordered[middle - 1] + ordered[middle]) / 2)
            rows.append({"size": size, "algorithm": name, "repeat": repeat,
                         "median_ms": round(median, 6), "seed": seed})
    return rows


def render_csv(rows: list[dict]) -> str:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=("size", "algorithm", "repeat", "median_ms", "seed"))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", type=int, nargs="+", default=[100, 500, 1000, 2000])
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20261025)
    parser.add_argument("--output", help="선택: CSV를 저장할 경로")
    options = parser.parse_args()
    try:
        output = render_csv(run_benchmarks(options.sizes, options.repeat, options.seed))
    except ValueError as error:
        parser.error(str(error))
    if options.output:
        with open(options.output, "w", encoding="utf-8", newline="") as stream:
            stream.write(output)
    print(output, end="")


if __name__ == "__main__":
    main()
