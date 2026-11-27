# 코디세이 Mini Git — 필수 + 보너스 3개

미션: **파일이 언제 어떻게 바뀌었는지 기록하는 작은 프로그램 만들기**

공유된 `미션 - AI 도구 학습(1).PDF` 7쪽의 요구사항을 기준으로 구현했다.
저장소·브랜치·커밋 메타데이터를 메모리에서 관리하고, 그래프 탐색·역색인·직접 구현한 정렬을 CLI에서 실행한다.

## 바로 실행

Python **3.10 이상**. 외부 패키지를 설치할 필요가 없다.
압축을 푼 뒤 `codyssey_mini_git` 폴더에서 실행한다.

```bash
python main.py
```

윈도에서 `python` 명령이 연결되어 있지 않으면 `py -3 main.py`를 사용한다.

전체 필수 기능과 보너스 3개를 한 번에 실행하는 예제:

```bash
python main.py --batch examples/demo.txt
```

테스트:

```bash
python -m unittest discover -s tests -v
```

## 직접 입력해 보기

```text
init "Alice Example"
commit "Initial commit"
branch feature
switch feature
commit "Add login feature"
switch main
commit "Add payment feature"
log
path 00000002 00000003
search "LOGIN"
search --author="Alice Example"
merge feature
ancestors 00000004
path 00000001 00000004
diff examples/before.txt examples/after.txt
benchmark 100 500 1000 2000
quit
```

새로 실행한 세션에서 위 순서를 지키면 커밋 해시는 `00000001`부터 증가한다.
명령어의 대소문자는 자유이고, 공백이 있는 사용자명·메시지·경로는 따옴표로 감싼다.

## 구현 범위

| 구분 | 요구사항 | 구현 위치 |
|---|---|---|
| 필수 | INIT, main 생성, 현재 사용자/HEAD 설정 | `repository.py`, `main.py` |
| 필수 | BRANCH, SWITCH, COMMIT | `repository.py` |
| 필수 | hash/message/author/timestamp/parents 필드 | `Commit` 불변 데이터 클래스 |
| 필수 | 세션 내 유일한 커밋 해시, 해시 기반 조회 | 증가 카운터, `commits` 해시맵 |
| 필수 | 부모가 먼저 나오는 전체 커밋 LOG | `graph.py` Kahn 위상 정렬 |
| 필수 | 날짜/작성자 기준 정렬 | `algorithms.py` 병합 정렬 |
| 필수 | 부모 연결을 무방향으로 보는 최단 PATH | `graph.py` BFS |
| 필수 | 같은 길이 경로 중 경로 문자열 사전순 선택 | 이웃의 직접 병합 정렬 + BFS |
| 필수 | ANCESTORS 모든 조상, 중복 제거 | `graph.py` 반복 DFS |
| 필수 | 키워드/작성자 역색인 SEARCH | `inverted_index.py` |
| 필수 | REPL, 공백 포함 인자, 입력 오류, exit/quit | `main.py` |
| 보너스 1 | DIFF: 추가/삭제/공통 줄 구분 | `diff_tools.py` 직접 구현한 LCS |
| 보너스 2 | MERGE: 두 부모를 가진 병합 커밋 | `repository.py` |
| 보너스 3 | 두 정렬의 입력 크기별 실제 성능 비교 | `benchmark.py`, `performance.csv`, `PERFORMANCE.md` |

## 명령어 동작 기준

- `LOG`는 모든 브랜치의 전체 커밋을 부모 우선 순서로 보여 준다. `LOG --sort-by=date`와 `LOG --sort-by=author`는 지정 기준의 오름차순 정렬이다. 동률에서는 생성 순서를 유지한다.
- `SEARCH login`은 메시지를 공백으로 나눠 소문자로 바꾼 토큰 `login`을 검색한다. `log` 같은 부분 문자열이나 문장부호를 제거한 변형은 자동으로 매칭하지 않는다. 여러 단어를 따옴표로 입력하면 모든 토큰을 포함한 커밋을 찾는다.
- `SEARCH --author="Alice Example"`는 작성자 이름 전체를 정확히 비교한다.
- `PATH`는 연결을 양방향으로 탐색한다. 경로가 없으면 `No path`, 해시가 없으면 `Unknown commit: <hash>`를 출력한다.
- `MERGE feature`는 현재 HEAD와 feature의 HEAD를 부모로 가진 새 커밋을 현재 브랜치에 추가한다. 대상 브랜치의 HEAD는 유지한다. 두 HEAD가 같거나 어느 브랜치에 커밋이 없으면 오류를 표시한다.
- `INIT` 재호출은 기존 이력을 유지하면서 `Repository already initialized`를 표시한다.
- 커밋 hash는 16진수 증가 번호다. 문서에서 허용한 카운터 방식을 사용해 동일 메시지/동일 시각에도 중복을 만들지 않는다.
- 시간은 시간대가 있는 ISO 8601 형식으로 출력한다. 기본 시계는 UTC다.

## 보너스 실행

```text
mini-git> diff examples/before.txt examples/after.txt
--- examples/before.txt
+++ examples/after.txt
  코디세이 학습
  웹 기초 완료
- 자료구조 시작
+ Mini Git 구현
+ 필수와 보너스 함께 확인
```

성능 비교 결과를 CSV로 다시 생성하려면:

```bash
python benchmark.py --sizes 100 500 1000 2000 --repeat 5 --seed 20261025 --output performance.csv
```

두 정렬에 같은 난수 입력을 주고 5회 측정의 중앙값을 비교한다. 난수 시드는 고정되고 측정 시간은 실행 환경에 따라 달라진다.

## 구조

| 파일 | 역할 |
|---|---|
| `main.py` | 시작점, 파서, REPL, 출력 |
| `repository.py` | 저장소 상태, 브랜치, 커밋, 병합 |
| `graph.py` | 위상 정렬, BFS, DFS |
| `inverted_index.py` | 검색 인덱스 |
| `algorithms.py` | 병합/삽입 정렬 |
| `diff_tools.py` | 줄 단위 LCS 비교 |
| `benchmark.py` | 정렬 성능 측정 |
| `tests/test_mini_git.py` | 41개 자동 테스트 |
| `LEARNING.md` | 코드 흐름과 평가 설명 연습 |
| `QA_REPORT.md` | 실행 검증 결과 |
| `SOURCE_REQUIREMENTS.md` | 공유한 문제 원문과의 대응 |

## 범위와 복잡도

실제 파일 버전을 커밋에 저장하는 기능, 네트워크 통신, 세션의 파일 저장은 과제 범위에 포함되지 않는다. `DIFF`는 지정한 두 UTF-8 텍스트 파일을 읽어서 비교한다. 줄바꿈 형식과 파일 끝 줄바꿈의 유무는 비교 대상에서 제외한다. LCS 비교는 두 파일 줄 수가 n, m일 때 O(nm) 시간/공간이 필요하다.

검색은 인덱스에서 후보를 가져와 해당 커밋만 조회한다. 단일 키워드/작성자 검색은 평균 O(1) 인덱스 조회 + O(r) 결과 처리다. 기본 LOG와 조상 탐색은 O(V+E), PATH는 O(V+E)에 이웃 정렬 비용이 더해진다.

표준 정렬 API와 그래프 전용 라이브러리를 사용하지 않았다. 코드는 Python 3.12.14에서 실행 검증했고, Python 3.10 이상 문법/표준 라이브러리로 구성했다. 코디세이 플랫폼 제출·평가 상태는 이 파일의 검증 범위와 별도다.
