"""
jobradar.collectors.jumpit
==========================

점핏(jumpit.saramin.co.kr) 수집기.

점핏은 화면 HTML 이 아니라 **공개 JSON API** (``jumpit-api.saramin.co.kr``)로 목록을 받아온다.
→ HTML 파싱보다 훨씬 안정적이다. (화면이 개편돼도 JSON 스키마는 잘 안 바뀐다)

응답 예시 (result.positions[i])
    {"id": 55690523, "title": "S/W <span>개발자</span> 채용",
     "companyName": "건강누리", "techStacks": ["C", "Qt"],
     "minCareer": 6, "maxCareer": 12, "locations": ["서울 영등포구"],
     "closedAt": "2026-12-26T23:59:59", "alwaysOpen": false}
"""
from __future__ import annotations

import json

from ..models import JobPosting
from ..normalizer import clean_text, parse_deadline
from .base import BaseCollector

API_URL = "https://jumpit-api.saramin.co.kr/api/positions"
DETAIL_URL = "https://jumpit.saramin.co.kr/position/{id}"
GENERIC_TAGS = {"SW", "FW", "HW"}  # 기술 스택이 아닌 분류용 라벨


class JumpitCollector(BaseCollector):
    site_code = "jumpit"

    def fetch(self, keyword: str) -> str:
        # sort=rsp_rcmd : 추천순. page=1 : 첫 페이지(약 16건)
        return self._get(API_URL, keyword=keyword, page=1, sort="rsp_rcmd").text

    def parse(self, raw: str, keyword: str) -> list[JobPosting]:
        data = json.loads(raw)
        postings: list[JobPosting] = []

        for p in data.get("result", {}).get("positions", []):
            lo, hi = p.get("minCareer"), p.get("maxCareer")
            # 점핏은 경력을 숫자 2개(최소/최대)로 준다 → 사람이 읽는 문자열로도 같이 보관
            career_text = "신입" if lo == 0 and not hi else f"경력 {lo}~{hi}년"
            postings.append(
                JobPosting(
                    source=self.site_code,
                    keyword=keyword,
                    title=clean_text(p.get("title")),  # 검색어 강조용 <span> 제거
                    company=p.get("companyName", ""),
                    url=DETAIL_URL.format(id=p["id"]),
                    external_id=str(p["id"]),
                    location=", ".join(p.get("locations", [])),
                    career_text=career_text,
                    career_min=lo,
                    # 점핏은 스택을 구조화해 제공. 단, 'SW'·'FW' 같은 범주 라벨은 기술이 아니므로 제외
                    tech_stack=[t for t in p.get("techStacks", []) if t.upper() not in GENERIC_TAGS],
                    deadline=None if p.get("alwaysOpen") else parse_deadline(p.get("closedAt")),
                )
            )
        return postings
