"""
jobradar.collectors.incruit
===========================

인크루트(incruit.com) 검색 결과 수집기.

HTML 구조 (2026-11 기준) — 공고 1건 = ``ul.c_row`` 1개
    ul.c_row[jobno=<공고ID>]
      └ li.c_col
          div.cell_first  a.cpname                    → 기업명
          div.cell_mid    div.cl_top a[href]          → 제목(검색어는 span.highlight 로 강조)
                          div.cl_md span × 4          → [근무지, 경력, 학력, 고용형태]
                          div.cl_btm span             → 직무 태그
          div.cell_last   div.cl_btm span:first-child → 마감일 ("~12.02 (수)")
"""
from __future__ import annotations

from bs4 import BeautifulSoup

from ..models import JobPosting
from ..normalizer import clean_text, extract_tech_stack, parse_career_min, parse_deadline
from .base import BaseCollector

SEARCH_URL = "https://search.incruit.com/list/search.asp"


class IncruitCollector(BaseCollector):
    site_code = "incruit"

    def fetch(self, keyword: str) -> str:
        # col=job : '채용정보' 탭만 검색 (기업/뉴스 탭 제외)
        return self._get(SEARCH_URL, col="job", kw=keyword).text

    def parse(self, raw: str, keyword: str) -> list[JobPosting]:
        soup = BeautifulSoup(raw, "html.parser")
        postings: list[JobPosting] = []

        for row in soup.select("ul.c_row"):
            link = row.select_one("div.cell_mid div.cl_top a[href]")
            if link is None:
                continue

            cond = [clean_text(s.get_text()) for s in row.select("div.cell_mid div.cl_md span")]
            cond += [""] * (4 - len(cond))
            tags = " ".join(clean_text(s.get_text()) for s in row.select("div.cell_mid div.cl_btm span"))
            title = clean_text(link.get_text())

            postings.append(
                JobPosting(
                    source=self.site_code,
                    keyword=keyword,
                    title=title,
                    company=clean_text(_first_text(row, "a.cpname")),
                    url=link["href"],
                    external_id=row.get("jobno", ""),
                    location=cond[0],
                    career_text=cond[1],
                    career_min=parse_career_min(cond[1]),
                    education=cond[2],
                    employment_type=cond[3],
                    tech_stack=extract_tech_stack(title, tags),
                    deadline=parse_deadline(_first_text(row, "div.cell_last div.cl_btm span")),
                )
            )
        return postings


def _first_text(root, selector: str) -> str:
    node = root.select_one(selector)
    return node.get_text(" ", strip=True) if node is not None else ""
