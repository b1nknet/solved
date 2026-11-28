"""Update the solution index and solved.ac profile statistics in README.md."""

import json
import os
import re
import stat
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen
from xml.etree.ElementTree import ParseError, fromstring

if __package__:
    from .organize_problems import JUDGES_BY_PREFIX, parse_solution_stem
else:
    from organize_problems import JUDGES_BY_PREFIX, parse_solution_stem


ROOT = Path(__file__).resolve().parents[1]
SOLVED_URL = "https://solved.ac"
API_URL = f"{SOLVED_URL}/api/v4"
PROBLEM_SEARCH_MAX_TERMS = 8
PROBLEM_SEARCH_MAX_LENGTH = 100
TIER_ICON_DIR = "src/tiers"
TIER_ICON_CDN = "https://cdn.solved.ac/assets/tier"
LANGUAGE_ICON_DIR = "src/languages"
LANGUAGE_ICON_CDN = "https://cdn.jsdelivr.net/gh/devicons/devicon@v2.17.0/icons"
LANGUAGE_ICONS = {
    ".c": ("C", "c"),
    ".cc": ("C++", "cplusplus"),
    ".cpp": ("C++", "cplusplus"),
    ".cxx": ("C++", "cplusplus"),
    ".cs": ("C#", "csharp"),
    ".go": ("Go", "go"),
    ".java": ("Java", "java"),
    ".js": ("JavaScript", "javascript"),
    ".kt": ("Kotlin", "kotlin"),
    ".php": ("PHP", "php"),
    ".py": ("Python", "python"),
    ".rb": ("Ruby", "ruby"),
    ".rs": ("Rust", "rust"),
    ".swift": ("Swift", "swift"),
    ".ts": ("TypeScript", "typescript"),
}
KST = timezone(timedelta(hours=9))
TIERS = ("Bronze", "Silver", "Gold", "Platinum", "Diamond", "Ruby")
DIVISIONS = ("V", "IV", "III", "II", "I")
DOTENV_ENTRY = re.compile(
    r"""\s*(?:export\s+)?(API_CLIENT_ID|API_SECRET)\s*=\s*"""
    r"""(?:"([^"]*)"|'([^']*)'|([^#\s]*))\s*(?:#.*)?"""
)


def load_credentials(path):
    file_values = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            match = DOTENV_ENTRY.fullmatch(line)
            if match:
                name, *values = match.groups()
                file_values[name] = next(value for value in values if value is not None)

    credentials = {}
    for name in ("API_CLIENT_ID", "API_SECRET"):
        value = os.environ.get(name) or file_values.get(name, "")
        if not re.fullmatch(r"[!-~]+", value):
            raise ValueError(f".env 또는 환경 변수에 올바른 {name} 값을 설정해 주세요.")
        credentials[name] = value
    return credentials


class SolvedAc:
    def __init__(self, credentials):
        self.credentials = credentials

    def get(self, path, query=None, *, allow_missing=False):
        url = API_URL + path
        if query:
            url += "?" + urlencode(query)
        request = Request(
            url, headers={"Accept": "application/json", "User-Agent": "boj-readme-updater/1.0"}
        )
        request.add_unredirected_header("x-client-id", self.credentials["API_CLIENT_ID"])
        request.add_unredirected_header("x-client-secret", self.credentials["API_SECRET"])
        try:
            with urlopen(request, timeout=20) as response:
                return json.load(response)
        except HTTPError as error:
            with error:
                if error.code == 404 and allow_missing:
                    return None
                blocked = error.headers.get("cf-mitigated") == "challenge"
                if error.code == 403 and error.headers.get_content_type() == "application/json":
                    try:
                        payload = json.load(error)
                    except ValueError:
                        payload = None
                    blocked = blocked or (isinstance(payload, dict) and "cloudflare_error" in payload)
                if blocked:
                    raise RuntimeError("solved.ac API 요청이 Cloudflare에 차단되었습니다 (HTTP 403).") from None
                raise RuntimeError(f"solved.ac API {path} 요청 실패 (HTTP {error.code}).") from None
        except (URLError, TimeoutError):
            raise RuntimeError(f"solved.ac API {path}에 연결하지 못했습니다.") from None
        except (ValueError, UnicodeError):
            raise RuntimeError(f"solved.ac API {path}가 유효한 JSON을 반환하지 않았습니다.") from None

    def judges(self, required):
        available = self.get("/judges")["judges"]
        judges = {judge["id"]: judge for judge in available}
        if "boj" in required and "boj" not in judges:
            for judge in available:
                if urlsplit(judge["homepageUrl"]).hostname in ("acmicpc.net", "www.acmicpc.net"):
                    judges["boj"] = judge
                    break
        missing = required - judges.keys()
        if missing:
            names = ", ".join(judge_id.upper() for judge_id in sorted(missing))
            raise RuntimeError(f"solved.ac API에서 채점 사이트 정보를 찾지 못했습니다 ({names}).")
        return judges

    def problems(self, keys, judges):
        problems = {}
        for query, pending in problem_batches(keys, judges):
            page = 1
            while pending and len(query) <= PROBLEM_SEARCH_MAX_LENGTH:
                results = self.get("/problems", {"q": query, "page": page})
                for problem in results["problems"]:
                    for judge_problem_id in judge_problem_ids(problem):
                        key = pending.pop(judge_problem_id, None)
                        if key is not None:
                            problems[key] = problem
                if page * results["pageSize"] >= results["total"]:
                    break
                page += 1

            # BOJ numbers can also be solved.ac IDs, including before search catches up.
            for judge_problem_id, key in pending.items():
                judge_id, number = key
                if judge_id != "boj":
                    continue
                problem = self.get(f"/problems/{number}", allow_missing=True)
                if problem is not None and judge_problem_id in judge_problem_ids(problem):
                    problems[key] = problem
        return problems


def problem_query(number, judge):
    return f"id:{judge['prefix']}{number:0{judge['idDigits']}d}"


def problem_batches(keys, judges):
    batch = {}
    query = ""
    for key in keys:
        judge_id, number = key
        judge = judges[judge_id]
        term = problem_query(number, judge)
        combined_query = f"{query} | {term}" if batch else term
        if batch and (
            len(batch) == PROBLEM_SEARCH_MAX_TERMS
            or len(combined_query) > PROBLEM_SEARCH_MAX_LENGTH
        ):
            yield query, batch
            batch = {}
            combined_query = term
        query = combined_query
        batch[(judge["id"], str(number))] = key
    if batch:
        yield query, batch


def judge_problem_ids(problem):
    return (
        (entry["ojId"], entry["problemId"].lstrip("0"))
        for entry in problem["judgeIds"]
    )


def solution_files(root):
    folder = root / "problems"
    if not folder.is_dir():
        raise ValueError("problems/ 폴더를 찾지 못했습니다.")

    files = {}
    for path in sorted(folder.rglob("*")):
        problem = parse_solution_stem(path.stem)
        if problem is None or path.is_symlink() or not path.is_file():
            continue
        file_judge, number = problem
        directory = path.relative_to(folder).parts[0]
        judge_id = directory if directory in JUDGES_BY_PREFIX.values() else "boj"
        if file_judge is None or file_judge == judge_id:
            files.setdefault((judge_id, number), []).append(path.relative_to(root))
    return files


def difficulty_name(level):
    if not 1 <= level <= 30:
        return "레벨 없음" if level == 0 else str(level)
    tier, division = divmod(int(level) - 1, 5)
    return f"{TIERS[tier]} {DIVISIONS[division]}"


def markdown_text(value):
    value = escape(" ".join(value.split()), quote=False).replace("|", "&#124;")
    return re.sub(r"([\\\x60*_\[\]~$])", r"\\\1", value)


def local_icon(source, url):
    path = ROOT / source
    if path.is_file():
        return source

    request = Request(
        url, headers={"Accept": "image/svg+xml", "User-Agent": "boj-readme-updater/1.0"}
    )
    try:
        with urlopen(request, timeout=20) as response:
            content = response.read()
    except HTTPError as error:
        with error:
            raise RuntimeError(f"{source} 아이콘을 다운로드하지 못했습니다 (HTTP {error.code}).") from None
    except (URLError, TimeoutError):
        raise RuntimeError(f"{source} 아이콘 CDN에 연결하지 못했습니다.") from None

    try:
        is_svg = fromstring(content).tag == "{http://www.w3.org/2000/svg}svg"
    except ParseError:
        is_svg = False
    if not is_svg:
        raise RuntimeError(f"{source} 아이콘의 CDN 응답이 유효한 SVG가 아닙니다.")

    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, content)
    return source


def code_link(path):
    label = markdown_text(path.name)
    language = LANGUAGE_ICONS.get(path.suffix.lower())
    if language is not None:
        name, icon = language
        filename = f"{icon}-original.svg"
        source = local_icon(f"{LANGUAGE_ICON_DIR}/{filename}", f"{LANGUAGE_ICON_CDN}/{icon}/{filename}")
        description = escape(f"{name} ({path.name})")
        label = (
            f'<img src="{source}" alt="{description}" title="{description}" '
            'width="20" height="20">'
        )
    return f"[{label}]({quote(path.as_posix())})"


def problem_row(key, files, problem, judge):
    judge_id, number = key
    label = str(number) if judge_id == "boj" else f"{judge['prefix']}{number}"
    title, level = "조회 결과 없음", "—"
    if problem is None:
        query = urlencode({"q": problem_query(number, judge)})
        problem_url = f"{SOLVED_URL}/problems?{query}"
    else:
        problem_id = quote(f"{problem['problemId']}{problem['subId']}", safe="")
        problem_url = f"{SOLVED_URL}/p/{problem_id}"
        titles = problem["titles"]
        first_title = titles[0]["title"] if titles else str(number)
        default_title = next((item["title"] for item in titles if item["isOriginal"]), first_title)
        title = next((item["title"] for item in titles if item["language"] == "ko"), default_title)
        value = problem["level"]
        level = difficulty_name(value)
        if value in range(31):
            prefix = "u" if problem.get("givesNoRating") is True else "p"
            icon = f"{prefix}{int(value):02d}.svg"
            source = local_icon(f"{TIER_ICON_DIR}/{icon}", f"{TIER_ICON_CDN}/{icon}")
            level = f'<img src="{source}" alt="{level}" title="{level}" height="20">'

    links = " ".join(code_link(path) for path in files)
    return f"| [{label}]({problem_url}) | {markdown_text(title)} | {level} | {links} |"


def replace_section(readme, section, content):
    start = f"<!-- solvedac:{section}:start -->"
    end = f"<!-- solvedac:{section}:end -->"
    before, _, rest = readme.partition(start)
    _, _, after = rest.partition(end)
    if readme.count(start) != 1 or readme.count(end) != 1 or end not in rest:
        raise ValueError(f"README.md에서 {section} 갱신 영역을 찾지 못했습니다.")
    return f"{before}{start}\n\n{content}\n\n{end}{after}"


def write_atomic(path, content, *, encoding=None, permissions=0o644):
    temporary = None
    try:
        mode = "w" if encoding else "wb"
        with NamedTemporaryFile(mode, encoding=encoding, dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            output.write(content)
        temporary.chmod(permissions)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_readme(path, content):
    permissions = stat.S_IMODE(path.stat().st_mode)
    write_atomic(path, content, encoding="utf-8", permissions=permissions)


def main():
    readme_path = ROOT / "README.md"
    try:
        readme = readme_path.read_text(encoding="utf-8")
        profile_link = re.search(
            r'\[(?:solved\.ac|<img\b[^>]*\salt="solved\.ac"[^>]*>)\]'
            r"\(https://solved\.ac/(?:profile/)?([a-zA-Z0-9_.-]+)/?\)",
            readme,
        )
        if profile_link is None:
            raise ValueError("README.md에서 solved.ac 프로필 링크를 찾지 못했습니다.")
        files = solution_files(ROOT)
        api = SolvedAc(load_credentials(ROOT / ".env"))
        profile_path = f"/users/{quote(profile_link[1], safe='')}"
        with ThreadPoolExecutor(max_workers=1) as executor:
            profile_future = executor.submit(api.get, profile_path)
            rows = ["| 번호 | 제목 | 레벨 | 코드 |", "|:---:|:---:|:---:|:---:|"]
            if files:
                judges = api.judges({judge_id for judge_id, _ in files})
                keys = sorted(files)
                problems = api.problems(keys, judges)
                for key in keys:
                    judge_id, number = key
                    problem = problems.get(key)
                    if problem is None:
                        print(f"{judge_id.upper()} {number}: solved.ac에서 문제 정보를 찾지 못했습니다.", file=sys.stderr)
                    rows.append(problem_row(key, files[key], problem, judges[judge_id]))
            profile = profile_future.result()

        updated_at = datetime.now(KST).strftime("%y.%m.%d. %H:%M:%S")
        stats = (
            f"rate: **{profile['rating']:,}** | solved: **{profile['solvedCount']:,}**"
            f" | class: **{profile['class']}**\n\n"
            f"저장된 문제 수: **{len(files):,}**\n\n"
            f"업데이트: {updated_at} (KST)"
        )
        readme = replace_section(readme, "stats", stats)
        readme = replace_section(readme, "problems", "\n".join(rows))
        write_readme(readme_path, readme)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"README 갱신 실패: {error}", file=sys.stderr)
        return 1
    except (KeyError, TypeError):
        print("README 갱신 실패: solved.ac API 응답 형식이 예상과 다릅니다.", file=sys.stderr)
        return 1

    print(f"README.md를 갱신했습니다. 저장된 문제 {len(files)}개.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
