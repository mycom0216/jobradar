"""
jobradar.pipeline
=================

수집 → 정규화 → 중복 제거 → 저장 의 **전체 흐름(오케스트레이션)** 을 담당한다.
(docs 의 '순서도' 와 1:1 로 대응하는 코드)

    ┌────────────┐   ┌──────────────┐   ┌────────────┐   ┌─────────┐
    │ 6개 사이트  │ → │ 수집기.collect│ → │ 중복 판별   │ → │ SQLite  │
    │ × 3 키워드  │   │ (장애 격리)   │   │ dedup_key  │   │ UPSERT  │
    └────────────┘   └──────────────┘   └────────────┘   └─────────┘
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from . import db
from .collectors import build_collectors
from .models import DEFAULT_KEYWORDS, CollectResult

logger = logging.getLogger(__name__)


@dataclass
class RunSummary:
    """한 번의 파이프라인 실행 결과 요약 (CLI 출력 · 리포트에 사용)."""

    run_id: int = 0
    found: int = 0  # 수집된 원본 건수 (중복 포함)
    new: int = 0  # 신규 저장 건수
    results: list[CollectResult] = field(default_factory=list)

    @property
    def duplicates(self) -> int:
        """중복으로 병합된 건수 = 원본 - 신규."""
        return self.found - self.new

    @property
    def failed_sites(self) -> list[str]:
        return sorted({r.source for r in self.results if not r.ok})


def run_pipeline(
    conn,
    sites: Iterable[str] | None = None,
    keywords: Iterable[str] = DEFAULT_KEYWORDS,
    limit: int = 20,
    dump_json: Path | None = None,
) -> RunSummary:
    """파이프라인 1회 실행.

    Args:
        conn:      :func:`jobradar.db.connect` 가 돌려준 DB 연결.
        sites:     수집할 사이트 코드들. ``None`` 이면 6개 전부.
        keywords:  검색 키워드들.
        limit:     사이트·키워드 조합당 최대 수집 건수.
        dump_json: 지정하면 원본 수집 결과(중복 포함)를 JSON 파일로도 남긴다.
    """
    collectors = build_collectors()
    targets = list(sites) if sites else list(collectors)
    # 수집 결과보다 먼저 실행 ID를 얻는다. 저장 단계에서 이 ID로 공고별 발견 이력과 실행 상태가 연결된다.
    summary = RunSummary(run_id=db.start_run(conn))

    # ── 1. 수집: 사이트 × 키워드 이중 루프 ─────────────────────────────────
    for code in targets:
        for kw in keywords:
            result = collectors[code].collect(kw, limit=limit)  # 예외 없이 결과/오류를 돌려줌
            summary.results.append(result)

    # ── 2. 저장: 한 트랜잭션으로 묶어 '반쯤 저장' 상태를 방지 ──────────────
    # 느린 네트워크 수집을 끝낸 뒤 DB 트랜잭션을 시작한다. 공고와 발견·기술 연결이 일부만 저장되지 않게 묶되 요청 중에는 쓰기를 잡지 않는다.
    with db.transaction(conn):
        for result in summary.results:
            for rank, posting in enumerate(result.postings, start=1):
                summary.found += 1
                if db.save_posting(conn, summary.run_id, posting, rank):
                    summary.new += 1

    # ── 3. 상태 판정: 전부 성공=success / 일부 실패=partial / 전부 실패=failed ─
    failures = sum(1 for r in summary.results if not r.ok)
    status = "failed" if failures == len(summary.results) else "partial" if failures else "success"
    db.finish_run(conn, summary.run_id, status, summary.found, summary.new)

    # ── 4. (선택) 원본 결과 JSON 덤프 ──────────────────────────────────────
    if dump_json:
        dump_json.parent.mkdir(parents=True, exist_ok=True)
        payload = [p.to_dict() for r in summary.results for p in r.postings]
        dump_json.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return summary
