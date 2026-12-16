"""기능 ID · 테스트 ID 검사의 공통 로직 (ID 규칙: CLAUDE.md 「이름 규칙」, 문제 2 · 3부터).

읽는 것
- 매핑 `notes/FEATURE_MAP.md`: 첫 칸이 「기능 ID」인 표의 행(기능 ID | 기능 | 코드 | 테스트(ID → 이름) | 검증 기준 번호).
  행이 어느 문제의 것인지는 위쪽의 `## 문제 N` 제목으로 안다.
- 테스트 파일 `<앱>/tests/test_*.py`: 각 테스트 함수 바로 위 주석에 적힌 ID.
어긋나는 곳을 문장 목록으로 돌려준다(빈 목록 = 어긋남 없음). 파일은 읽기만 한다.

테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 건너뛴다.
"""
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
MAP_PATH = APP / "notes" / "FEATURE_MAP.md"
APPS = ("catalog", "reservations")
DOMAINS = ("CATALOG", "PRICING", "PICKUP", "COMMON")
TYPES = ("FUNC", "REG", "INT", "PERF")
ID_FROM_PROBLEM = 2  # 이 번호 문제부터 테스트 주석 끝에 ID를 적는다(문제 1은 베이스라인에 고정돼 있어 ID가 없다)

FID = re.compile(r"F-([A-Z]+)-(\d{3})")
TID = re.compile(r"T-([A-Z]+)-(\d{3})-([A-Z]+)-(\d{3})")
ANY_ID = re.compile(r"(?<![\w-])[FT]-[A-Za-z]+-\d[\w-]*")  # 형식이 틀린 ID도 찾으려고 느슨하게 읽는다
DEF = re.compile(r"\s*def (test_\w+)\(")
ENTRY = re.compile(r"(T-\S+)\s*→\s*(test_\w+)")
SEPARATOR_CELL = set("-: ")


def parse_map(text):
    """매핑 글을 행 목록으로 읽는다. 행 = {problem, line, fid, name, code, tests, contract, bad}.
    tests = [(테스트 ID, 테스트 이름)] — 꼴이 틀린 항목은 (None, 원문)."""
    rows, problem, in_table = [], None, False
    for number, line in enumerate(text.splitlines(), 1):
        heading = re.match(r"##\s+문제\s*(\d+)", line)
        if heading:
            problem, in_table = int(heading.group(1)), False
            continue
        if not line.startswith("|"):
            in_table = False
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0] == "기능 ID":
            in_table = True
            continue
        if not in_table or set(cells[0]) <= SEPARATOR_CELL:
            continue
        padded = (cells + [""] * 5)[:5]
        tests = []
        for part in re.split(r"<br\s*/?>", padded[3]):
            part = part.strip()
            if not part or part in ("—", "-"):
                continue
            entry = ENTRY.fullmatch(part)
            tests.append((entry.group(1), entry.group(2)) if entry else (None, part))
        rows.append({
            "problem": problem, "line": number, "fid": padded[0].lstrip("★ ").strip(),
            "name": padded[1], "code": padded[2], "tests": tests, "contract": padded[4],
            "bad": len(cells) != 5,
        })
    return rows


def parse_test_lines(label, lines):
    """테스트 파일 한 개(label = 파일 경로)에서 테스트 함수마다 바로 위 주석의 ID를 읽는다."""
    found = []
    for index, line in enumerate(lines):
        match = DEF.match(line)
        if not match:
            continue
        above = index - 1
        while above >= 0 and lines[above].strip().startswith("@"):
            above -= 1
        comment = []
        while above >= 0 and lines[above].strip().startswith("#"):
            comment.insert(0, lines[above].strip())
            above -= 1
        found.append({
            "name": match.group(1), "file": label, "line": index + 1,
            "ids": ANY_ID.findall(" ".join(comment)),
        })
    return found


def load():
    """실제 파일에서 (행 목록, 테스트 목록)을 읽는다. ID 검사 파일(test_*_ids.py) 자신은 테스트 목록에서 뺀다."""
    rows = parse_map(MAP_PATH.read_text(encoding="utf-8")) if MAP_PATH.exists() else []
    tests = []
    for app in APPS:
        for file in sorted((APP / app / "tests").glob("test_*.py")):
            if file.stem.endswith("_ids"):
                continue
            tests += parse_test_lines(f"{app}/tests/{file.name}", file.read_text(encoding="utf-8").splitlines())
    return rows, tests


def _by_name(tests):
    index = {}
    for record in tests:
        index.setdefault(record["name"], []).append(record)
    return index


def _where(row):
    return f"notes/FEATURE_MAP.md:{row['line']} {row['fid'] or '(기능 ID 없음)'}"


def global_errors(rows, tests):
    """문제와 상관없이 늘 지킬 것: ID 형식 · 중복 · 매핑의 테스트 이름이 실제로 있는지 · 번호 연결 · 주석 ID의 형식과 중복."""
    errors, features, test_ids, by_name = [], {}, {}, _by_name(tests)
    for row in rows:
        where = _where(row)
        if row["bad"]:
            errors.append(f"{where}: 한 행은 칸이 5개다(기능 ID | 기능 | 코드 | 테스트 | 검증 기준 번호)")
        feature = FID.fullmatch(row["fid"])
        if not feature:
            errors.append(f"{where}: 기능 ID 형식이 F-{{DOMAIN}}-{{NNN}}(NNN은 세 자리 숫자)이 아니다")
        elif feature.group(1) not in DOMAINS:
            errors.append(f"{where}: DOMAIN {feature.group(1)}은 {' · '.join(DOMAINS)} 중 하나여야 한다")
        if row["fid"] in features:
            errors.append(f"{where}: 기능 ID가 {features[row['fid']]}와 겹친다")
        features.setdefault(row["fid"], where)
        numbers = re.findall(r"[A-Za-z]+\d*", row["contract"])  # R4 · RP2 · C1 처럼 숫자가 붙거나 OK · PRIO · ST 처럼 글자뿐인 번호
        for tid, name in row["tests"]:
            if tid is None:
                errors.append(f"{where}: 테스트 칸 「{name}」은 `T-… → 테스트 이름` 꼴이 아니다")
                continue
            test = TID.fullmatch(tid)
            if not test:
                errors.append(f"{where}: 테스트 ID {tid} 형식이 T-{{DOMAIN}}-{{NNN}}-{{TYPE}}-{{NNN}}이 아니다")
            else:
                if test.group(1) not in DOMAINS:
                    errors.append(f"{where}: 테스트 ID {tid}의 DOMAIN은 {' · '.join(DOMAINS)} 중 하나여야 한다")
                if test.group(3) not in TYPES:
                    errors.append(f"{where}: 테스트 ID {tid}의 TYPE은 {' · '.join(TYPES)} 중 하나여야 한다")
                if feature and (test.group(1), test.group(2)) != (feature.group(1), feature.group(2)):
                    errors.append(f"{where}: 테스트 ID {tid}의 DOMAIN · 앞 번호가 기능 ID {row['fid']}와 다르다")
            if tid in test_ids:
                errors.append(f"{where}: 테스트 ID {tid}가 {test_ids[tid]}와 겹친다")
            test_ids.setdefault(tid, where)
            if name not in by_name:
                errors.append(f"{where}: 테스트 {name}를 테스트 파일에서 찾지 못했다")
            if not numbers:
                errors.append(f"{where}: 테스트가 있는데 검증 기준 번호 칸이 비어 있다")
            elif not any(name.lower().startswith(f"test_{n.lower()}_") for n in numbers):
                errors.append(f"{where}: 테스트 이름 {name}이 검증 기준 번호({' · '.join(numbers)})로 시작하지 않는다")
    seen = {}
    for record in tests:
        for found in record["ids"]:
            if not (FID.fullmatch(found) or TID.fullmatch(found)):
                errors.append(f"{record['file']}:{record['line']} {record['name']}: 주석의 ID {found} 형식이 틀리다")
            elif found.startswith("T-"):
                here = f"{record['file']}:{record['line']}"
                if found in seen and seen[found] != (record["file"], record["name"]):
                    errors.append(f"{here} {record['name']}: 테스트 ID {found}가 {seen[found][1]}의 주석과 겹친다")
                seen.setdefault(found, (record["file"], record["name"]))
    return errors


def problem_errors(rows, tests, problem):
    """문제 N의 매핑 행과 test_N_*.py 주석이 어긋나는 곳: 주석 ID ≠ 매핑 ID · 주석에 ID가 없음 · 매핑에 없는 주석 ID."""
    errors, by_name = [], _by_name(tests)
    for row in rows:
        if row["problem"] != problem:
            continue
        for tid, name in row["tests"]:
            if tid is None or name not in by_name:
                continue  # 이 둘은 global_errors가 알린다
            record = by_name[name][0]
            where = f"{record['file']}:{record['line']} {name}"
            if record["ids"]:
                if set(record["ids"]) != {row["fid"], tid}:
                    errors.append(f"{where}: 주석의 ID {' · '.join(record['ids'])}가 매핑({row['fid']} · {tid})과 다르다")
            elif problem >= ID_FROM_PROBLEM:
                errors.append(f"{where}: 주석 끝에 ID가 없다(매핑은 {row['fid']} · {tid})")
    mapped = {row["fid"] for row in rows} | {tid for row in rows for tid, _ in row["tests"] if tid}
    for record in tests:
        belongs = re.match(r"test_(\d+)_", Path(record["file"]).name)
        if not belongs or int(belongs.group(1)) != problem:
            continue
        for found in record["ids"]:
            if found not in mapped:
                errors.append(f"{record['file']}:{record['line']} {record['name']}: 주석의 ID {found}가 매핑에 없다")
    return errors


def report(errors):
    """실패 메시지로 쓸 글: 어긋난 곳을 한 줄씩."""
    return "\n" + "\n".join(f"  - {error}" for error in errors) if errors else ""
