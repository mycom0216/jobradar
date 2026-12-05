"""
jobradar.analytics
==================

저장된 공고를 집계하는 **분석 쿼리 모음**. 결과는 모두 ``list[tuple]`` 로 돌려준다.
(CLI 출력, 문서용 통계, 향후 대시보드에서 그대로 재사용)
"""
from __future__ import annotations

import sqlite3


def count_by_site(conn: sqlite3.Connection) -> list[tuple[str, int]]:
    """사이트별 '발견 건수' (중복 포함). posting_hit 기준이라 사이트 간 겹침이 반영된다."""
    sql = """SELECT s.name, COUNT(*) FROM posting_hit h JOIN site s USING(site_id)
             GROUP BY s.site_id ORDER BY COUNT(*) DESC"""
    return [tuple(r) for r in conn.execute(sql)]


# 같은 공고가 같은 키워드의 여러 실행에 잡혀도 DISTINCT로 한 번만 센다. 발견 행을 세는 사이트별 통계와 숫자의 의미가 다르다.
def count_by_keyword(conn: sqlite3.Connection) -> list[tuple[str, int]]:
    """키워드별로 서로 다른 공고가 몇 건 발견됐는가."""
    sql = """SELECT k.keyword, COUNT(DISTINCT h.posting_id) FROM posting_hit h
             JOIN search_keyword k USING(keyword_id) GROUP BY k.keyword_id"""
    return [tuple(r) for r in conn.execute(sql)]


def count_by_family(conn: sqlite3.Connection) -> list[tuple[str, int]]:
    """직무 분류(AI/ML, 백엔드 …)별 공고 수."""
    sql = "SELECT job_family, COUNT(*) FROM job_posting GROUP BY job_family ORDER BY COUNT(*) DESC"
    return [tuple(r) for r in conn.execute(sql)]


def top_tech(conn: sqlite3.Connection, n: int = 10) -> list[tuple[str, int]]:
    """공고에 가장 많이 등장한 기술 스택 Top-N."""
    sql = """SELECT t.name, COUNT(*) FROM posting_tech pt JOIN tech_stack t USING(tech_id)
             GROUP BY t.tech_id ORDER BY COUNT(*) DESC, t.name LIMIT ?"""
    return [tuple(r) for r in conn.execute(sql, (n,))]


def career_distribution(conn: sqlite3.Connection) -> list[tuple[str, int]]:
    """경력 구간별 분포 (신입·무관 / 1~3년 / 4~7년 / 8년+ / 불명)."""
    sql = """SELECT CASE WHEN career_min IS NULL THEN '불명'
                         WHEN career_min = 0 THEN '신입·무관'
                         WHEN career_min <= 3 THEN '1~3년'
                         WHEN career_min <= 7 THEN '4~7년'
                         ELSE '8년+' END AS bucket, COUNT(*)
             FROM job_posting GROUP BY bucket ORDER BY COUNT(*) DESC"""
    return [tuple(r) for r in conn.execute(sql)]


def closing_soon(conn: sqlite3.Connection, today: str, days: int = 7) -> list[sqlite3.Row]:
    """마감이 임박한(today ~ today+days) 공고, 마감일 순."""
    # 양 끝 날짜를 포함한다. 마감일이 비어 있는 공고는 매칭되지 않으므로, 전체 유효 공고가 아니라 날짜가 확인된 임박 공고만 나타낸다.
    sql = """SELECT p.title, c.name AS company, p.deadline, p.source_url
             FROM job_posting p JOIN company c USING(company_id)
             WHERE p.deadline BETWEEN ? AND date(?, '+' || ? || ' day')
             ORDER BY p.deadline"""
    return list(conn.execute(sql, (today, today, days)))


def multi_site_postings(conn: sqlite3.Connection) -> list[tuple[str, int]]:
    """둘 이상의 사이트에서 동시에 발견된 공고 (= 중복 병합의 효과)."""
    sql = """SELECT p.title, COUNT(DISTINCT h.site_id) AS sites FROM job_posting p
             JOIN posting_hit h USING(posting_id) GROUP BY p.posting_id
             HAVING sites > 1 ORDER BY sites DESC"""
    return [tuple(r) for r in conn.execute(sql)]
