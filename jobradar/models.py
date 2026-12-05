"""
jobradar.models
===============

시스템 전체에서 공통으로 사용하는 **도메인 모델(데이터 클래스)** 을 정의한다.

왜 dataclass 인가?
    - 수집기(Collector)마다 사이트 구조가 전혀 다르지만, 파이프라인 뒤쪽(정규화 → 중복 제거 →
      저장 → 분석)은 "동일한 모양의 데이터" 만 다루고 싶다.
    - 그래서 모든 수집기는 결과를 반드시 :class:`JobPosting` 으로 변환해서 반환한다.
      (어댑터 패턴: 사이트별 차이는 수집기 내부에서 흡수한다.)
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from typing import Optional

# 지원하는 채용 사이트 코드. DB 의 site.code 컬럼과 1:1 로 대응한다.
SITE_CODES = ("saramin", "jobkorea", "work24", "jobplanet", "jumpit", "incruit")

# 요구사항에 명시된 검색 키워드 3종 (FR-01).
DEFAULT_KEYWORDS = ("소프트웨어개발자", "개발자", "인공지능개발자")


@dataclass
class JobPosting:
    """채용공고 1건을 표현하는 표준 모델.

    Attributes:
        source:        수집 출처 사이트 코드 (예: ``"saramin"``). :data:`SITE_CODES` 중 하나.
        keyword:       이 공고를 찾아낸 검색 키워드 (예: ``"개발자"``).
        title:         공고 제목. HTML 태그/강조 표시는 제거된 순수 텍스트.
        company:       기업명. ``(주)``, ``㈜`` 같은 법인 표기는 원문 그대로 보존한다.
        url:           공고 상세 페이지 URL (사용자가 원문으로 이동할 때 사용).
        external_id:   사이트 내부 공고 ID. 같은 사이트 안에서의 고유 식별자.
        location:      근무지 (예: ``"서울 강남구"``). 알 수 없으면 빈 문자열.
        career_text:   경력 조건 원문 (예: ``"경력 3년↑"``, ``"신입"``).
        career_min:    경력 최소 연차. 신입/무관은 0, 판단 불가는 ``None``.
        education:     학력 조건 원문.
        employment_type: 고용 형태 (정규직/계약직 …).
        salary_text:   급여 원문. 대부분 "회사내규에 따름" 이므로 비어 있을 수 있다.
        tech_stack:    공고에서 추출한 기술 스택 목록 (예: ``["Java", "Spring"]``).
        deadline:      마감일. 상시 채용 / 알 수 없음은 ``None``.
        job_family:    직무 분류 (정규화 단계에서 채워짐: AI/백엔드/프론트엔드 …).
        collected_at:  수집 시각(ISO 8601).
    """

    source: str
    keyword: str
    title: str
    company: str
    url: str
    external_id: str = ""
    location: str = ""
    career_text: str = ""
    career_min: Optional[int] = None
    education: str = ""
    employment_type: str = ""
    salary_text: str = ""
    tech_stack: list[str] = field(default_factory=list)
    deadline: Optional[date] = None
    job_family: str = ""
    collected_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    # ------------------------------------------------------------------ #
    # 중복 판별용 키
    # ------------------------------------------------------------------ #
    @property
    def dedup_key(self) -> str:
        """사이트가 달라도 *같은 공고* 라면 같은 값이 나오는 해시 키.

        같은 공고가 잡코리아·잡플래닛(잡코리아 연동)·사람인에 동시에 올라오는 일이 흔하다.
        그래서 ``기업명 + 제목`` 을 소문자화하고, 공백·특수문자·법인표기를 제거한 뒤
        SHA-1 해시를 만든다. (FR-06 중복 공고 병합)
        """
        raw = f"{self.company}|{self.title}".lower()
        raw = re.sub(r"\(주\)|㈜|주식회사|\(유\)", "", raw)  # 법인 표기 제거
        raw = re.sub(r"[\s\W_]+", "", raw)  # 공백/특수문자 제거
        # 이 해시는 인증이나 암호화에 쓰이지 않는다. 기업·제목 기반 동일성 추정이라 제목이 같은 별도 채용을 합칠 가능성도 있다.
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict:
        """JSON 직렬화가 가능한 dict 로 변환한다 (date → ISO 문자열)."""
        d = asdict(self)
        d["deadline"] = self.deadline.isoformat() if self.deadline else None
        d["dedup_key"] = self.dedup_key
        return d


@dataclass
class CollectResult:
    """수집기 1회 실행(사이트 × 키워드)의 결과 요약.

    수집이 실패해도 파이프라인 전체가 멈추지 않도록, 예외 대신 ``error`` 필드에
    사유를 담아서 돌려준다. (NFR-03 장애 격리)
    """

    source: str
    keyword: str
    postings: list[JobPosting] = field(default_factory=list)
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None
