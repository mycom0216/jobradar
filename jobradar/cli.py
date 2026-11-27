"""
jobradar.cli
============

명령줄 인터페이스.

    python -m jobradar collect [--sites saramin jobkorea ...] [--limit 20]
    python -m jobradar report
    python -m jobradar search <단어> [--max-career 3]
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

from . import analytics, db
from .models import SITE_CODES
from .pipeline import run_pipeline


def _print_table(title: str, rows: list[tuple]) -> None:
    """(이름, 숫자) 튜플 목록을 막대 그래프 형태로 출력한다."""
    print(f"\n■ {title}")
    peak = max((r[1] for r in rows), default=1) or 1
    for name, n in rows:
        print(f"  {name:<14} {'█' * max(1, round(n / peak * 30)):<30} {n}")


def cmd_collect(args) -> int:
    conn = db.connect(args.db)
    summary = run_pipeline(conn, sites=args.sites, limit=args.limit, dump_json=Path(args.dump) if args.dump else None)
    print(f"\n수집 완료  run_id={summary.run_id}")
    print(f"  원본 {summary.found}건  → 신규 {summary.new}건 / 중복 병합 {summary.duplicates}건")
    for r in summary.results:
        mark = "OK  " if r.ok else "FAIL"
        print(f"  [{mark}] {r.source:<10} {r.keyword:<10} {len(r.postings):>3}건  {r.error or ''}")
    return 0 if not summary.failed_sites else 1  # 일부 실패 시 종료코드 1 (CI/스케줄러 감지용)


def cmd_report(args) -> int:
    conn = db.connect(args.db)
    _print_table("사이트별 발견 건수", analytics.count_by_site(conn))
    _print_table("키워드별 고유 공고 수", analytics.count_by_keyword(conn))
    _print_table("직무 분류", analytics.count_by_family(conn))
    _print_table("경력 분포", analytics.career_distribution(conn))
    _print_table("기술 스택 Top 10", analytics.top_tech(conn))
    print("\n■ 7일 내 마감 공고")
    for r in analytics.closing_soon(conn, date.today().isoformat()):
        print(f"  {r['deadline']}  {r['company']} — {r['title']}")
    return 0


def cmd_search(args) -> int:
    conn = db.connect(args.db)
    sql = """SELECT p.title, c.name AS company, p.career_text, p.deadline, p.source_url
             FROM job_posting p JOIN company c USING(company_id)
             WHERE (p.title LIKE ? OR c.name LIKE ?)"""
    params: list = [f"%{args.query}%"] * 2
    if args.max_career is not None:
        sql += " AND (p.career_min IS NULL OR p.career_min <= ?)"
        params.append(args.max_career)
    for r in conn.execute(sql + " ORDER BY p.deadline IS NULL, p.deadline", params):
        print(f"- {r['company']} | {r['title']} | {r['career_text'] or '-'} | ~{r['deadline'] or '상시'}\n  {r['source_url']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jobradar", description="개발자 채용공고 통합 수집·분석")
    parser.add_argument("--db", default=str(db.DEFAULT_DB), help="SQLite 파일 경로")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("collect", help="6개 사이트에서 공고 수집")
    p.add_argument("--sites", nargs="+", choices=SITE_CODES, help="수집할 사이트 (기본: 전체)")
    p.add_argument("--limit", type=int, default=20, help="사이트·키워드당 최대 건수")
    p.add_argument("--dump", help="원본 결과를 JSON 으로 저장할 경로")
    p.set_defaults(func=cmd_collect)

    sub.add_parser("report", help="통계 리포트").set_defaults(func=cmd_report)

    p = sub.add_parser("search", help="저장된 공고 검색")
    p.add_argument("query")
    p.add_argument("--max-career", type=int, help="최대 요구 경력(년) 이하만")
    p.set_defaults(func=cmd_search)

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
