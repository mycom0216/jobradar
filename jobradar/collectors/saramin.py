"""
jobradar.collectors.saramin
===========================

사람인(saramin.co.kr) 검색 결과 수집기.

수집 방식: 서버 렌더링(SSR) HTML 을 ``requests`` 로 받아 BeautifulSoup 으로 파싱.

HTML 구조 (2026-11 기준)
    div.item_recruit[value=<공고ID>]
        h2.job_tit a[title=<제목>][href=<상세 URL>]
        div.area_corp  strong.corp_name a   → 기업명
        div.job_condition span              → [근무지, 경력, 학력, 고용형태]
        div.job_sector a                    → 직무/기술 태그
        div.job_date span.date              → "~ 11/30(월)"
"""
from __future__ import annotations

from bs4 import BeautifulSoup

from ..models import JobPosting
from ..normalizer import clean_text, extract_tech_stack, parse_career_min, parse_deadline
from .base import BaseCollector

BASE = "https://www.saramin.co.kr"


class SaraminCollector(BaseCollector):
    site_code = "saramin"

    def fetch(self, keyword: str) -> str:
        # recruitPageCount=20 : 한 페이지에 20건 (기본값 40 보다 가볍다)
        resp = self._get(
            f"{BASE}/zf_user/search/recruit",
            searchType="search",
            searchword=keyword,
            recruitPageCount=20,
        )
        return resp.text

    def parse(self, raw: str, keyword: str) -> list[JobPosting]:
        soup = BeautifulSoup(raw, "html.parser")
        postings: list[JobPosting] = []

        for item in soup.select("div.item_recruit"):
            link = item.select_one("h2.job_tit a")
            if link is None:  # 광고 배너 등 공고가 아닌 블록은 건너뛴다
                continue

            # 조건 칸은 [근무지, 경력, 학력, 고용형태] 순서. 칸 수가 모자랄 수 있어 패딩한다.
            cond = [clean_text(s.get_text()) for s in item.select("div.job_condition span")]
            cond += [""] * (4 - len(cond))
            sector_tags = [clean_text(a.get_text()) for a in item.select("div.job_sector a")]
            title = clean_text(link.get("title") or link.get_text())

            postings.append(
                JobPosting(
                    source=self.site_code,
                    keyword=keyword,
                    title=title,
                    company=clean_text(_text(item.select_one(".corp_name"))),
                    url=BASE + link["href"] if link["href"].startswith("/") else link["href"],
                    external_id=item.get("value", ""),
                    location=cond[0],
                    career_text=cond[1],
                    career_min=parse_career_min(cond[1]),
                    education=cond[2],
                    employment_type=cond[3],
                    tech_stack=extract_tech_stack(title, " ".join(sector_tags)),
                    deadline=parse_deadline(_text(item.select_one(".job_date .date"))),
                )
            )
        return postings


def _text(node) -> str:
    """BeautifulSoup 노드가 None 이어도 안전하게 텍스트를 꺼내는 헬퍼."""
    return node.get_text(" ", strip=True) if node is not None else ""
