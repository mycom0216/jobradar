"""
jobradar.collectors.base
========================

모든 사이트 수집기의 **공통 부모 클래스(추상 클래스)**.

구조 (Template Method 패턴)
    ``collect()``  ← 외부에서 호출하는 단 하나의 진입점
        ├─ ``fetch()``  : 사이트에서 원문(HTML/JSON)을 받아온다   (자식이 구현)
        └─ ``parse()``  : 원문을 JobPosting 목록으로 변환한다      (자식이 구현)

fetch 와 parse 를 분리한 이유
    parse 는 네트워크 없이 *저장해 둔 HTML 문자열* 만으로 테스트할 수 있다.
    사이트 화면이 개편되어 파서가 깨지는 일이 잦으므로, 이 분리가 유지보수의 핵심이다.

수집 매너 (윤리·법적 고려)
    * 요청 사이 ``REQUEST_DELAY`` 초 이상 쉰다 (서버 부하 방지).
    * User-Agent 를 명시하고, 로그인/캡차/봇 차단(403)을 **우회하지 않는다**.
      차단되면 해당 사이트는 오류로 기록하고 다음 사이트로 넘어간다.
    * 공개된 검색 결과 목록만 읽고, 개인정보는 수집하지 않는다.
"""
from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod

import requests

from ..models import CollectResult, JobPosting

logger = logging.getLogger(__name__)

# 일반 브라우저와 동일한 UA. (UA 가 비어 있으면 일부 사이트가 요청을 거부한다)
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36 JobRadar/0.1 (study project)"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9",
}
REQUEST_TIMEOUT = 20  # 초. 응답이 없는 사이트에서 무한 대기하지 않도록 한다.
REQUEST_DELAY = 1.5  # 초. 연속 요청 간 최소 간격.


class BaseCollector(ABC):
    """사이트별 수집기가 상속해야 하는 추상 클래스."""

    #: 사이트 코드 (models.SITE_CODES 중 하나). 자식 클래스에서 반드시 지정.
    site_code: str = ""

    def __init__(self, session: requests.Session | None = None) -> None:
        # Session 을 재사용하면 TCP 연결/쿠키를 공유해 더 빠르고 서버 부담도 적다.
        self.session = session or requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)

    # ------------------------------------------------------------------ #
    # 자식 클래스가 구현해야 하는 부분
    # ------------------------------------------------------------------ #
    @abstractmethod
    def fetch(self, keyword: str) -> str:
        """검색 결과 원문(HTML 또는 JSON 문자열)을 가져온다."""

    @abstractmethod
    def parse(self, raw: str, keyword: str) -> list[JobPosting]:
        """원문을 :class:`JobPosting` 리스트로 변환한다. (네트워크 사용 금지)"""

    # ------------------------------------------------------------------ #
    # 공통 진입점
    # ------------------------------------------------------------------ #
    def collect(self, keyword: str, limit: int = 20) -> CollectResult:
        """키워드 1개에 대한 수집을 수행하고 결과를 :class:`CollectResult` 로 돌려준다.

        어떤 예외가 나도 호출자에게 전파하지 않고 ``error`` 에 담는다.
        → 6개 사이트 중 1개가 죽어도 나머지 5개는 계속 수집된다. (장애 격리)
        """
        try:
            raw = self.fetch(keyword)
            postings = self.parse(raw, keyword)[:limit]
            logger.info("[%s] '%s' → %d건", self.site_code, keyword, len(postings))
            return CollectResult(self.site_code, keyword, postings)
        except Exception as exc:  # noqa: BLE001  (의도적으로 넓게 잡는다)
            logger.warning("[%s] '%s' 수집 실패: %s", self.site_code, keyword, exc)
            return CollectResult(self.site_code, keyword, error=f"{type(exc).__name__}: {exc}")
        finally:
            time.sleep(REQUEST_DELAY)  # 성공/실패와 무관하게 항상 쉬어 준다

    # ------------------------------------------------------------------ #
    # 보조 메서드
    # ------------------------------------------------------------------ #
    def _get(self, url: str, **params) -> requests.Response:
        """GET 요청 + 상태코드 검사. 403/429 같은 차단 응답은 예외로 올린다."""
        resp = self.session.get(url, params=params or None, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()  # 4xx/5xx → requests.HTTPError
        return resp
