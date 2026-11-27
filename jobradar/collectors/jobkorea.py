"""
jobradar.collectors.jobkorea
============================

잡코리아(jobkorea.co.kr) 검색 결과 수집기.

잡코리아는 Next.js + Tailwind 로 만들어져 CSS 클래스명이 의미를 갖지 않는다
(``flex w-full gap-5 p-7`` 같은 유틸리티 클래스).
그래서 클래스 대신 **컴포넌트 식별 속성** ``data-sentry-component="CardJob"`` 과
**카드 안 텍스트의 순서** 를 이용해 파싱한다.

카드 텍스트 순서(stripped_strings)
    [배지…, "스크랩", 제목, 기업명, 근무지, 직무태그, …, 경력/지원방식 …]
"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..models import JobPosting
from ..normalizer import clean_text, extract_tech_stack, parse_career_min
from .base import BaseCollector

BASE = "https://www.jobkorea.co.kr"
_ID_RE = re.compile(r"/Recruit/GI_Read/(\d+)")
_CAREER_TOKEN_RE = re.compile(r"(신입·경력|신입|경력무관|경력\s*\d+년[↑~]?\d*)")


class JobKoreaCollector(BaseCollector):
    site_code = "jobkorea"

    def fetch(self, keyword: str) -> str:
        return self._get(f"{BASE}/Search/", stext=keyword).text

    def parse(self, raw: str, keyword: str) -> list[JobPosting]:
        soup = BeautifulSoup(raw, "html.parser")
        postings: list[JobPosting] = []

        for card in soup.select('[data-sentry-component="CardJob"]'):
            a = card.find("a", href=_ID_RE)  # 공고 상세로 가는 링크
            strings = list(card.stripped_strings)
            if a is None or "스크랩" not in strings:
                continue

            # "스크랩" 버튼 바로 뒤에 [제목, 기업명, 근무지, 직무태그] 가 이어진다.
            i = strings.index("스크랩")
            title, company, location, sectors = (strings[i + 1 : i + 5] + [""] * 4)[:4]

            # 카드 전체 텍스트에서 경력 토큰("신입", "경력3년↑" …)을 정규식으로 찾는다.
            m = _CAREER_TOKEN_RE.search(" ".join(strings))
            career_text = m.group(1) if m else ""

            postings.append(
                JobPosting(
                    source=self.site_code,
                    keyword=keyword,
                    title=clean_text(title),
                    company=clean_text(company),
                    url=a["href"].split("?")[0],  # 추적용 쿼리스트링(traceId 등) 제거
                    external_id=_ID_RE.search(a["href"]).group(1),
                    location=clean_text(location),
                    career_text=career_text,
                    career_min=parse_career_min(career_text),
                    tech_stack=extract_tech_stack(title, sectors),
                )
            )
        return postings
