"""
jobradar.collectors.snapshot
============================

**스냅샷 수집기** — 미리 저장해 둔 JSON 파일에서 공고를 읽어 오는 수집기.

왜 필요한가?
    +-----------+----------------------------------------------------------------+
    | 사이트    | 직접 HTTP 수집이 어려운 이유                                   |
    +-----------+----------------------------------------------------------------+
    | 고용24    | 목록이 JS + POST 폼으로 동적 렌더링되어 단순 GET 으로는 비어 있음 |
    | 잡플래닛  | requests 요청에 **403(봇 차단)** — 차단을 우회하는 것은 금지     |
    +-----------+----------------------------------------------------------------+

    두 사이트는 일반 브라우저 세션(사용자 화면)에서 수집한 결과를
    ``data/snapshots/<site>.json`` 으로 저장하고, 이 클래스가 같은 인터페이스
    (:class:`BaseCollector`)로 읽어 준다. 덕분에 파이프라인 입장에서는
    "6개 사이트가 모두 동일한 수집기" 로 보인다.

향후 계획
    * 고용24: 공식 오픈 API(인증키 발급) 연동으로 교체
    * 잡플래닛: 제휴/공식 API 확보 시 교체 — 수집기만 갈아끼우면 나머지 코드는 무수정
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from ..models import JobPosting
from ..normalizer import clean_text, extract_tech_stack, parse_career_min, parse_deadline
from .base import BaseCollector

SNAPSHOT_DIR = Path(__file__).resolve().parents[2] / "data" / "snapshots"


class SnapshotCollector(BaseCollector):
    """JSON 스냅샷 파일 기반 수집기. 생성 시 사이트 코드를 지정한다."""

    def __init__(self, site_code: str, snapshot_dir: Path = SNAPSHOT_DIR) -> None:
        super().__init__()
        self.site_code = site_code  # 인스턴스별로 사이트 코드를 지정 (work24 / jobplanet)
        self.snapshot_dir = snapshot_dir

    def fetch(self, keyword: str) -> str:
        """네트워크 대신 파일을 읽는다. 파일이 없으면 FileNotFoundError → 장애 격리 처리."""
        return (self.snapshot_dir / f"{self.site_code}.json").read_text(encoding="utf-8")

    def parse(self, raw: str, keyword: str) -> list[JobPosting]:
        # 네트워크 수집을 하지 않는 어댑터도 JobPosting으로 출력한다. 상위 파이프라인이 파일과 실시간 원문의 차이를 알 필요가 없다.
        data = json.loads(raw)
        postings: list[JobPosting] = []
        for row in data["postings"]:
            if row["keyword"] != keyword:  # 스냅샷 한 파일에 3개 키워드가 섞여 있으므로 필터링
                continue
            title = clean_text(row["title"])
            deadline = row.get("deadline")
            postings.append(
                JobPosting(
                    source=self.site_code,
                    keyword=keyword,
                    title=title,
                    company=clean_text(row["company"]),
                    url=row["url"],
                    external_id=row.get("external_id", ""),
                    location=row.get("location", ""),
                    career_text=row.get("career_text", ""),
                    career_min=parse_career_min(row.get("career_text")),
                    education=row.get("education", ""),
                    salary_text=row.get("salary_text", ""),
                    tech_stack=extract_tech_stack(title),
                    deadline=date.fromisoformat(deadline) if deadline else parse_deadline(row.get("deadline_label")),
                )
            )
        return postings
