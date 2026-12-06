"""
jobradar.normalizer
===================

사이트마다 제각각인 문자열(경력 표기, 마감일 표기, 직무명 …)을
**하나의 통일된 규칙** 으로 바꿔 주는 순수 함수 모음.

설계 원칙
    * 모든 함수는 *부수효과가 없는 순수 함수* 이다 → 단위 테스트가 쉽다.
    * 파싱에 실패하면 예외를 던지지 않고 ``None`` / 빈 값을 돌려준다.
      (한 건의 이상한 공고 때문에 수집 전체가 중단되면 안 되기 때문)
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

# --------------------------------------------------------------------------- #
# 1. 기본 텍스트 정리
# --------------------------------------------------------------------------- #
_TAG_RE = re.compile(r"<[^>]+>")  # HTML 태그 제거용
_WS_RE = re.compile(r"\s+")  # 연속 공백 → 한 칸


def clean_text(text: Optional[str]) -> str:
    """HTML 태그와 중복 공백을 제거한 한 줄 문자열을 반환한다.

    >>> clean_text("S/W <span>개발자</span>   채용[과장]")
    'S/W 개발자 채용[과장]'
    """
    if not text:
        return ""
    return _WS_RE.sub(" ", _TAG_RE.sub("", text)).strip()


# --------------------------------------------------------------------------- #
# 2. 경력 파싱  ("경력 3년↑", "신입/경력", "경력무관", "3~5년" → 최소 연차)
# --------------------------------------------------------------------------- #
_CAREER_NUM_RE = re.compile(r"(\d+)\s*(?:~\s*\d+\s*)?년")


def parse_career_min(text: Optional[str]) -> Optional[int]:
    """경력 문구에서 *최소 요구 연차* 를 정수로 뽑는다.

    규칙
        1. ``"신입"``, ``"경력무관"`` 이 들어 있으면 → ``0``  (누구나 지원 가능)
        2. ``"N년"`` 또는 ``"N~M년"`` 이 있으면 → ``N``
        3. 그 외(예: ``"경력"`` 만 적힌 경우) → ``None`` (판단 불가)

    >>> parse_career_min("경력 3년↑")
    3
    >>> parse_career_min("신입/경력")
    0
    >>> parse_career_min("경력")  # 연차 정보 없음

    """
    if not text:
        return None
    if "신입" in text or "무관" in text:
        return 0
    m = _CAREER_NUM_RE.search(text)
    return int(m.group(1)) if m else None


# --------------------------------------------------------------------------- #
# 3. 마감일 파싱  ("~ 11/30(월)", "~12.02 (수)", "2026-12-26T23:59:59", "상시")
# --------------------------------------------------------------------------- #
_ISO_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
_MD_RE = re.compile(r"(\d{1,2})\s*[/.]\s*(\d{1,2})")


# 연도 없이 월·일만 들어온 경우에는 기준일을 바꿔 결과를 검사하면 연말 경계의 해석을 확인할 수 있습니다.
# 마감 날짜를 알 수 없는 값은 실제 날짜로 추정해 표시하는 것과 구분하세요.
def parse_deadline(text: Optional[str], today: Optional[date] = None) -> Optional[date]:
    """다양한 마감일 표기를 :class:`datetime.date` 로 변환한다.

    * ``YYYY-MM-DD`` 형태는 그대로 사용한다. (2099-12-31 은 '상시' 의미라 ``None``)
    * ``MM/DD`` / ``MM.DD`` 처럼 연도가 없으면 *오늘 기준 가장 가까운 미래* 의 연도를 붙인다.
      (12월에 "~01/05" 가 보이면 내년 1월 5일이라는 뜻)
    * "상시", "채용시" 등은 ``None``.

    Args:
        text:  원문 문자열.
        today: 테스트에서 기준일을 고정하기 위한 인자. 기본값은 ``date.today()``.
    """
    if not text or "상시" in text or "채용시" in text:
        return None
    today = today or date.today()

    m = _ISO_RE.search(text)
    if m:
        y, mo, d = map(int, m.groups())
        return None if y >= 2099 else _safe_date(y, mo, d)

    m = _MD_RE.search(text)
    if m:
        mo, d = map(int, m.groups())
        candidate = _safe_date(today.year, mo, d)
        # 이미 한참 지난 날짜(예: 11월에 01/05) → 내년으로 해석
        # 연도 없는 날짜가 기준일보다 180일 넘게 과거라면 연말·연초 전환으로 보고 다음 해를 시도한다. 작은 과거 차이까지 무조건 다음 해로 바꾸지는 않는다.
        if candidate and (today - candidate).days > 180:
            candidate = _safe_date(today.year + 1, mo, d)
        return candidate
    return None


def _safe_date(y: int, m: int, d: int) -> Optional[date]:
    """잘못된 날짜(2월 30일 등)가 들어와도 예외 대신 ``None`` 을 돌려준다."""
    try:
        return date(y, m, d)
    except ValueError:
        return None


# --------------------------------------------------------------------------- #
# 4. 직무 분류 + 기술 스택 추출 (키워드 사전 기반 룰 엔진)
# --------------------------------------------------------------------------- #
# 우선순위가 높은 규칙이 위쪽에 있다. (AI 공고에 "백엔드" 가 같이 있어도 AI 로 분류)
JOB_FAMILY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("AI/ML", ("인공지능", "머신러닝", "딥러닝", "mlops", "llm", "nlp", " ai ", "ai ", "ai/", "ai응용", "ai백엔드")),
    ("DevOps/인프라", ("devops", "데브옵스", "인프라", "클라우드", "sre", "azure", "aws")),
    ("프론트엔드", ("프론트엔드", "frontend", "front-end", "react", "vue", "퍼블리셔")),
    ("모바일", ("android", "ios", "모바일", "mobile app", "앱개발", "앱 개발")),
    ("QA/테스트", ("qa", "테스트엔지니어", "sqa", "품질")),
    ("데이터", ("데이터", "data engineer", "빅데이터", "etl")),
    ("임베디드/제어", ("임베디드", "펌웨어", "fpga", "plc", "설비", "자동화", "mfc", "qt")),
    ("백엔드", ("백엔드", "backend", "back-end", "java", "spring", "서버", "api", "웹 개발", "웹개발", "sm ", "시스템")),
]

# 기술 스택 사전: 표준 표기 → 공고 텍스트에서 찾을 패턴(소문자)
TECH_DICTIONARY: dict[str, tuple[str, ...]] = {
    "Python": ("python", "파이썬"),
    "Java": ("java ", "java)", "java,", "자바"),
    "Spring": ("spring", "스프링"),
    "JavaScript": ("javascript", "자바스크립트"),
    "TypeScript": ("typescript",),
    "React": ("react",),
    "Vue": ("vue",),
    "C#": ("c#", ".net"),
    "C/C++": ("c++", "c/c++"),
    "Kotlin": ("kotlin",),
    "Docker": ("docker",),
    "Kubernetes": ("kubernetes", "k8s"),
    "AWS": ("aws",),
    "PyTorch": ("pytorch",),
    "TensorFlow": ("tensorflow",),
    "SQL": ("sql", "oracle", "mysql", "postgres"),
}


def classify_job_family(title: str, tech_stack: Optional[list[str]] = None) -> str:
    """제목(+기술스택)에 포함된 키워드로 직무 분류를 결정한다.

    규칙 목록(:data:`JOB_FAMILY_RULES`)을 위에서부터 훑어 *처음 매칭되는* 분류를 반환한다.
    어떤 규칙에도 걸리지 않으면 ``"기타 개발"``.

    >>> classify_job_family("[퍼포먼스바이TBWA] AI 백엔드개발자(경력, 6년이상)")
    'AI/ML'
    >>> classify_job_family("프론트엔드 개발자 (3~5년)")
    '프론트엔드'
    """
    haystack = f" {title} {' '.join(tech_stack or [])} ".lower()
    for family, needles in JOB_FAMILY_RULES:
        if any(n in haystack for n in needles):
            return family
    return "기타 개발"


def extract_tech_stack(*texts: str) -> list[str]:
    """여러 텍스트(제목·직무태그 등)를 합쳐 기술 스택 표준명 목록을 추출한다.

    중복은 제거하고, 사전(:data:`TECH_DICTIONARY`) 순서를 유지한다.

    >>> extract_tech_stack("Java 백엔드 개발자", "Spring, Docker")
    ['Java', 'Spring', 'Docker']
    """
    haystack = " ".join(texts).lower() + " "
    return [name for name, needles in TECH_DICTIONARY.items() if any(n in haystack for n in needles)]


def normalize_company(name: str) -> str:
    """기업명 비교용 정규화 문자열 (법인 표기·공백 제거, 소문자).

    DB 의 ``company.normalized_name`` 에 저장되어, 사이트마다 표기가 다른
    같은 회사(``(주)케이씨엠에스`` vs ``케이씨엠에스``)를 하나로 묶는 데 쓰인다.
    """
    s = re.sub(r"\(주\)|㈜|주식회사|\(유\)|\(사\)", "", name or "")
    return re.sub(r"\s+", "", s).lower()
