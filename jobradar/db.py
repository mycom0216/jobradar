"""
jobradar.db
===========

SQLite 저장소 계층 (Repository 패턴).

* SQL 은 이 파일 안에만 존재한다. 파이프라인/분석 코드는 SQL 을 직접 쓰지 않는다.
* 모든 SQL 은 ``?`` 파라미터 바인딩을 사용한다. (문자열 이어붙이기 금지 → SQL 인젝션 방지, NFR-05)
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from .models import JobPosting
from .normalizer import classify_job_family, normalize_company

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "sql" / "schema.sql"
DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "jobradar.db"


def connect(db_path: Path | str = DEFAULT_DB) -> sqlite3.Connection:
    """DB 연결을 만들고 스키마를 보장한다 (없으면 생성)."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # 결과를 row["title"] 처럼 컬럼명으로 접근
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """with 블록 전체를 하나의 트랜잭션으로 묶는다. 예외가 나면 롤백 → 반쯤 저장된 상태 방지."""
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


# --------------------------------------------------------------------------- #
# 수집 실행 이력
# --------------------------------------------------------------------------- #
def start_run(conn: sqlite3.Connection) -> int:
    cur = conn.execute("INSERT INTO collect_run(started_at) VALUES (?)", (datetime.now().isoformat(timespec="seconds"),))
    conn.commit()
    return cur.lastrowid


def finish_run(conn: sqlite3.Connection, run_id: int, status: str, found: int, new: int) -> None:
    conn.execute(
        "UPDATE collect_run SET finished_at=?, status=?, total_found=?, total_new=? WHERE run_id=?",
        (datetime.now().isoformat(timespec="seconds"), status, found, new, run_id),
    )
    conn.commit()


# --------------------------------------------------------------------------- #
# 공고 저장 (UPSERT)
# --------------------------------------------------------------------------- #
def save_posting(conn: sqlite3.Connection, run_id: int, p: JobPosting, rank_no: int) -> bool:
    """공고 1건을 저장한다.

    Returns:
        신규 공고면 ``True``, 이미 있던 공고(다른 사이트/키워드에서 재발견)면 ``False``.

    처리 순서
        1. 기업(company) UPSERT  → company_id
        2. dedup_key 로 기존 공고 조회
           - 있으면 last_seen_at 만 갱신 (중복 병합)
           - 없으면 INSERT
        3. posting_hit 에 '이번 실행에서 이 사이트·키워드로 발견됨' 기록
        4. 기술 스택 N:M 연결
    """
    now = datetime.now().isoformat(timespec="seconds")
    site_id = conn.execute("SELECT site_id FROM site WHERE code=?", (p.source,)).fetchone()["site_id"]
    keyword_id = conn.execute("SELECT keyword_id FROM search_keyword WHERE keyword=?", (p.keyword,)).fetchone()[
        "keyword_id"
    ]

    # 1) 기업 UPSERT ---------------------------------------------------------
    norm = normalize_company(p.company)
    conn.execute("INSERT OR IGNORE INTO company(name, normalized_name) VALUES (?, ?)", (p.company, norm))
    company_id = conn.execute("SELECT company_id FROM company WHERE normalized_name=?", (norm,)).fetchone()[
        "company_id"
    ]

    # 2) 중복 판별 -----------------------------------------------------------
    row = conn.execute("SELECT posting_id FROM job_posting WHERE dedup_key=?", (p.dedup_key,)).fetchone()
    is_new = row is None
    # 마스터 신규 여부는 기업과 제목의 중복 키로 판별한다. 재발견이면 최초 출처·내용을 덮지 않고 마지막 발견 시각과 활성 상태를 갱신한다.
    if is_new:
        family = p.job_family or classify_job_family(p.title, p.tech_stack)
        cur = conn.execute(
            """INSERT INTO job_posting
               (site_id, company_id, external_id, title, location, career_text, career_min, education,
                employment_type, salary_text, job_family, deadline, source_url, dedup_key,
                first_seen_at, last_seen_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                site_id, company_id, p.external_id, p.title, p.location, p.career_text, p.career_min,
                p.education, p.employment_type, p.salary_text, family,
                p.deadline.isoformat() if p.deadline else None,
                p.url, p.dedup_key, now, now,
            ),
        )
        posting_id = cur.lastrowid
    else:
        posting_id = row["posting_id"]
        conn.execute("UPDATE job_posting SET last_seen_at=?, is_active=1 WHERE posting_id=?", (now, posting_id))

    # 3) 발견 이력 -----------------------------------------------------------
    conn.execute(
        "INSERT OR IGNORE INTO posting_hit(run_id, posting_id, site_id, keyword_id, rank_no, url) VALUES (?,?,?,?,?,?)",
        (run_id, posting_id, site_id, keyword_id, rank_no, p.url),
    )

    # 4) 기술 스택 -----------------------------------------------------------
    # 기술 이름과 공고 사이를 연결 테이블로 분리한다. 같은 이름을 한 번만 만들고 여러 공고에서 재사용한다.
    for tech in p.tech_stack:
        conn.execute("INSERT OR IGNORE INTO tech_stack(name) VALUES (?)", (tech,))
        tech_id = conn.execute("SELECT tech_id FROM tech_stack WHERE name=?", (tech,)).fetchone()["tech_id"]
        conn.execute("INSERT OR IGNORE INTO posting_tech(posting_id, tech_id) VALUES (?,?)", (posting_id, tech_id))
    return is_new
