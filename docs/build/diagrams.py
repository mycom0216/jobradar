"""
docs/build/diagrams.py
======================

문서에 삽입할 **이미지 자산**(ERD · 순서도 · 간트차트 · 통계 차트)을 코드로 생성한다.

    python docs/build/diagrams.py

* 그림도 코드로 만들면 스키마/흐름이 바뀔 때 `다시 실행` 한 번으로 문서 이미지가 갱신된다.
* 모든 이미지는 GitHub 다크 테마 색상으로 통일한다. (docs/build/theme.py 참고)
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # 화면 없이 파일로만 그리는 백엔드
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle

sys.path.insert(0, str(Path(__file__).parent))
from theme import C  # noqa: E402  (경로 추가 후 import)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "images"
OUT.mkdir(parents=True, exist_ok=True)

# 한글 폰트 등록 (Windows 맑은 고딕). 없으면 matplotlib 기본 폰트로 대체된다.
for f in ("malgun.ttf", "malgunbd.ttf"):
    p = Path("C:/Windows/Fonts") / f
    if p.exists():
        font_manager.fontManager.addfont(str(p))
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False


def _canvas(w: float, h: float, xlim: tuple, ylim: tuple):
    """다크 배경의 빈 도화지(axes)를 만든다."""
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    fig.patch.set_facecolor(C.bg)
    ax.set_facecolor(C.bg)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    fig.subplots_adjust(0, 0, 1, 1)
    return fig, ax


# =========================================================================== #
# 1. ERD
# =========================================================================== #
# (컬럼명, 타입, 키 구분)  키 구분: PK / FK / UK / ""   — sql/schema.sql 과 동일하게 유지할 것
ERD_TABLES: dict[str, dict] = {
    "collect_run": dict(pos=(2, 66), cols=[("run_id", "INTEGER", "PK"), ("started_at", "TEXT", ""), ("finished_at", "TEXT", ""),
                                           ("status", "TEXT", ""), ("total_found", "INTEGER", ""), ("total_new", "INTEGER", "")]),
    "search_keyword": dict(pos=(2, 40), cols=[("keyword_id", "INTEGER", "PK"), ("keyword", "TEXT", "UK"), ("created_at", "TEXT", "")]),
    "site": dict(pos=(2, 26), cols=[("site_id", "INTEGER", "PK"), ("code", "TEXT", "UK"), ("name", "TEXT", ""),
                                    ("base_url", "TEXT", ""), ("collect_method", "TEXT", ""), ("is_active", "INTEGER", "")]),
    "posting_hit": dict(pos=(34, 66), cols=[("hit_id", "INTEGER", "PK"), ("run_id", "INTEGER", "FK"), ("posting_id", "INTEGER", "FK"),
                                            ("site_id", "INTEGER", "FK"), ("keyword_id", "INTEGER", "FK"), ("rank_no", "INTEGER", ""), ("url", "TEXT", "")]),
    "job_posting": dict(pos=(66, 66), cols=[("posting_id", "INTEGER", "PK"), ("site_id", "INTEGER", "FK"), ("company_id", "INTEGER", "FK"),
                                            ("external_id", "TEXT", ""), ("title", "TEXT", ""), ("location", "TEXT", ""),
                                            ("career_text", "TEXT", ""), ("career_min", "INTEGER", ""), ("education", "TEXT", ""),
                                            ("employment_type", "TEXT", ""), ("salary_text", "TEXT", ""), ("job_family", "TEXT", ""),
                                            ("deadline", "TEXT", ""), ("source_url", "TEXT", ""), ("dedup_key", "TEXT", "UK"),
                                            ("first_seen_at", "TEXT", ""), ("last_seen_at", "TEXT", ""), ("is_active", "INTEGER", "")]),
    "company": dict(pos=(96, 66), cols=[("company_id", "INTEGER", "PK"), ("name", "TEXT", ""), ("normalized_name", "TEXT", "UK")]),
    "bookmark": dict(pos=(96, 50), cols=[("bookmark_id", "INTEGER", "PK"), ("posting_id", "INTEGER", "FK"), ("memo", "TEXT", ""),
                                         ("status", "TEXT", ""), ("created_at", "TEXT", "")]),
    "posting_tech": dict(pos=(96, 30), cols=[("posting_id", "INTEGER", "PK,FK"), ("tech_id", "INTEGER", "PK,FK")]),
    "tech_stack": dict(pos=(96, 18), cols=[("tech_id", "INTEGER", "PK"), ("name", "TEXT", "UK")]),
}
BOX_W, HEAD_H, ROW_H = 26.0, 3.6, 2.6


def _box(name: str):
    """테이블 박스의 (left, top, width, height) 를 계산한다."""
    t = ERD_TABLES[name]
    x, y = t["pos"]
    return x, y, BOX_W, HEAD_H + ROW_H * len(t["cols"])


def _anchor(name: str, side: str, frac: float = 0.5):
    """박스 가장자리 위의 연결 좌표. side: l/r/t/b, frac: 0~1 위치."""
    x, y, w, h = _box(name)
    return {"l": (x, y - h * frac), "r": (x + w, y - h * frac), "t": (x + w * frac, y), "b": (x + w * frac, y - h)}[side]


def draw_erd() -> Path:
    fig, ax = _canvas(16, 9.2, (0, 124), (0, 70))
    ax.text(2, 69, "JobRadar · ERD  (SQLite · 9 tables)", color=C.text, fontsize=15, fontweight="bold", va="top")
    ax.text(124 - 2, 69, "PK 기본키  ·  FK 외래키  ·  UK 유일키", color=C.muted, fontsize=8.5, va="top", ha="right")

    key_color = {"PK": C.yellow, "FK": C.blue, "UK": C.green}
    for name, t in ERD_TABLES.items():
        x, y, w, h = _box(name)
        ax.add_patch(FancyBboxPatch((x, y - h), w, h, boxstyle="round,pad=0,rounding_size=0.8", fc=C.panel, ec=C.border, lw=1.2, zorder=2))
        ax.add_patch(FancyBboxPatch((x, y - HEAD_H), w, HEAD_H, boxstyle="round,pad=0,rounding_size=0.8", fc="#1f6feb", ec=C.border, lw=1.2, zorder=3))
        ax.text(x + 1.2, y - HEAD_H / 2, name, color="white", fontsize=9.5, fontweight="bold", va="center", zorder=4, family="Consolas")
        for i, (col, typ, key) in enumerate(t["cols"]):
            cy = y - HEAD_H - ROW_H * (i + 0.5)
            first_key = key.split(",")[0]
            if key:
                ax.text(x + 1.0, cy, key, color=key_color[first_key], fontsize=6.3, va="center", fontweight="bold", zorder=4, family="Consolas")
            ax.text(x + 5.4, cy, col, color=C.text, fontsize=7.4, va="center", zorder=4, family="Consolas")
            ax.text(x + w - 0.9, cy, typ, color=C.muted, fontsize=6.3, va="center", ha="right", zorder=4, family="Consolas")

    # 관계선: (부모, 자식, 경유 좌표들, 부모측 라벨 위치, 자식측 라벨 위치)
    rels = [
        ("company", "job_posting", [_anchor("company", "l", 0.12), _anchor("job_posting", "r", 0.05)], "1", "N"),
        ("collect_run", "posting_hit", [_anchor("collect_run", "r", 0.2), _anchor("posting_hit", "l", 0.12)], "1", "N"),
        ("job_posting", "posting_hit", [_anchor("job_posting", "l", 0.12), _anchor("posting_hit", "r", 0.12)], "1", "N"),
        ("job_posting", "bookmark", [_anchor("job_posting", "r", 0.30), _anchor("bookmark", "l", 0.30)], "1", "1"),
        ("job_posting", "posting_tech", [_anchor("job_posting", "r", 0.78), _anchor("posting_tech", "l", 0.30)], "1", "N"),
        ("tech_stack", "posting_tech", [_anchor("tech_stack", "t", 0.5), _anchor("posting_tech", "b", 0.5)], "1", "N"),
        ("site", "job_posting", [(_anchor("site", "b", 0.5)[0], 3.2), (79, 3.2), _anchor("job_posting", "b", 0.5)], "1", "N"),
        ("site", "posting_hit", [_anchor("site", "r", 0.5), (47, _anchor("site", "r", 0.5)[1]), _anchor("posting_hit", "b", 0.5)], "1", "N"),
        ("search_keyword", "posting_hit", [_anchor("search_keyword", "r", 0.5), (40, _anchor("search_keyword", "r", 0.5)[1]), (40, _anchor("posting_hit", "b", 0.2)[1])], "1", "N"),
    ]
    for _, _, pts, a, b in rels:
        xs, ys = zip(*pts)
        ax.plot(xs, ys, color=C.muted, lw=1.1, zorder=1)
        ax.text(pts[0][0] + (0.8 if pts[1][0] >= pts[0][0] else -0.8), pts[0][1] + 0.9, a, color=C.green, fontsize=8, fontweight="bold", zorder=5, ha="center")
        ax.text(pts[-1][0] + (0.8 if pts[-2][0] >= pts[-1][0] else -0.8), pts[-1][1] + (0.9 if pts[-1][0] != pts[-2][0] else -1.6), b, color=C.orange, fontsize=8, fontweight="bold", zorder=5, ha="center")

    p = OUT / "erd.png"
    fig.savefig(p, facecolor=C.bg)
    plt.close(fig)
    return p


# =========================================================================== #
# 2. 순서도 (플로우차트) 공통 엔진
# =========================================================================== #
def _flow(nodes: dict, edges: list, size: tuple, lim: tuple, title: str, out: str) -> Path:
    """노드/간선 정의로 순서도를 그린다.

    nodes: id → (cx, cy, w, h, kind, label)   kind = term | proc | dec | io | db
    edges: (from_id, from_side, to_id, to_side, label, [중간 경유점...])
    """
    fig, ax = _canvas(size[0], size[1], lim[0], lim[1])
    ax.text(lim[0][0] + 1.5, lim[1][1] - 1, title, color=C.text, fontsize=14, fontweight="bold", va="top")
    colors = {"term": C.green, "proc": C.blue, "dec": C.yellow, "io": C.purple, "db": C.orange, "err": C.red}

    def anchor(nid, side):
        cx, cy, w, h, *_ = nodes[nid]
        return {"l": (cx - w / 2, cy), "r": (cx + w / 2, cy), "t": (cx, cy + h / 2), "b": (cx, cy - h / 2)}[side]

    for nid, (cx, cy, w, h, kind, label) in nodes.items():
        col = colors[kind]
        if kind == "dec":
            ax.add_patch(Polygon([(cx, cy + h / 2), (cx + w / 2, cy), (cx, cy - h / 2), (cx - w / 2, cy)], fc=C.panel, ec=col, lw=1.8, zorder=2))
        else:
            style = "round,pad=0,rounding_size=%s" % (h / 2 if kind == "term" else 0.8)
            ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h, boxstyle=style, fc=C.panel, ec=col, lw=1.8, zorder=2))
        ax.text(cx, cy, label, color=C.text, fontsize=8.6, ha="center", va="center", zorder=3, linespacing=1.35)

    for f, fs, t, ts, label, *via in edges:
        pts = [anchor(f, fs)] + (via[0] if via else []) + [anchor(t, ts)]
        xs, ys = zip(*pts)
        ax.plot(xs[:-1] + (xs[-1],), ys[:-1] + (ys[-1],), color=C.muted, lw=1.3, zorder=1)
        # 마지막 선분에 화살촉
        ax.annotate("", xy=pts[-1], xytext=pts[-2], arrowprops=dict(arrowstyle="-|>", color=C.muted, lw=1.3, shrinkA=0, shrinkB=0), zorder=1)
        if label:
            mx, my = (pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2
            ax.text(mx + 1.0, my + 1.0, label, color=C.yellow, fontsize=8, fontweight="bold", zorder=4)

    p = OUT / out
    fig.savefig(p, facecolor=C.bg)
    plt.close(fig)
    return p


def draw_flow_system() -> Path:
    """① 전체 수집 파이프라인 순서도."""
    N = {
        "S": (8, 52, 11, 5.5, "term", "시작\n(CLI collect)"),
        "CFG": (26, 52, 16, 6.5, "io", "설정 로드\n6개 사이트 × 3개 키워드"),
        "COL": (46, 52, 17, 6.5, "proc", "수집기.collect()\n(사이트, 키워드)"),
        "D1": (68, 52, 17, 9, "dec", "응답·파싱\n성공?"),
        "NORM": (90, 52, 16, 6.5, "proc", "정규화\n경력·마감일·직무·스택"),
        "ERR": (68, 62, 22, 5, "err", "error 기록 · 해당 조합 건너뜀"),
        "D2": (90, 38, 17, 9, "dec", "dedup_key\n이미 존재?"),
        "UPD": (72, 38, 16, 6.5, "proc", "last_seen_at 갱신\n(중복 병합)"),
        "INS": (90, 26, 18, 6.5, "db", "INSERT job_posting\n+ 기업·기술스택 연결"),
        "HIT": (90, 14, 18, 6.5, "db", "posting_hit 기록\n(실행·사이트·키워드·순위)"),
        "MORE": (66, 14, 17, 9, "dec", "남은 조합\n있음?"),
        "STAT": (66, 3.5, 16, 5.5, "proc", "실행 상태 판정\nsuccess/partial/failed"),
        "RPT": (40, 3.5, 16, 5.5, "io", "통계 리포트 출력"),
        "E": (14, 3.5, 10, 5.5, "term", "종료"),
    }
    E = [
        ("S", "r", "CFG", "l", ""), ("CFG", "r", "COL", "l", ""), ("COL", "r", "D1", "l", ""),
        ("D1", "r", "NORM", "l", "예"),
        ("D1", "t", "ERR", "b", "아니오"),
        ("ERR", "l", "COL", "t", "", [(46, 62)]),  # 오류 후 다음 조합으로 합류
        ("NORM", "b", "D2", "t", ""),
        ("D2", "l", "UPD", "r", "예"),
        ("D2", "b", "INS", "t", "아니오"),
        ("INS", "b", "HIT", "t", ""),
        ("UPD", "b", "HIT", "t", "", [(72, 20), (90, 20)]),
        ("HIT", "l", "MORE", "r", ""),
        ("MORE", "l", "COL", "b", "예", [(46, 14)]),
        ("MORE", "b", "STAT", "t", "아니오"),
        ("STAT", "l", "RPT", "r", ""), ("RPT", "l", "E", "r", ""),
    ]
    return _flow(N, E, (16, 9.6), ((0, 102), (-2, 68)), "순서도 ① 채용공고 수집 파이프라인  (pipeline.run_pipeline)", "flow_system.png")


def draw_flow_collect() -> Path:
    """② 수집기 1회 호출(collect)의 장애 격리 흐름."""
    N = {
        "S": (8, 28, 11, 6, "term", "collect()\n호출"),
        "F": (28, 28, 15, 6.5, "proc", "fetch(keyword)\nHTTP GET / 파일 읽기"),
        "D": (50, 28, 17, 10, "dec", "상태코드\n200 OK?"),
        "P": (72, 28, 15, 6.5, "proc", "parse(raw)\n→ JobPosting[]"),
        "L": (92, 28, 13, 6.5, "proc", "limit 만큼\n자르기"),
        "X": (50, 10, 24, 6.5, "err", "except Exception\n→ CollectResult(error=사유)"),
        "R": (72, 10, 20, 6.5, "term", "CollectResult\n(postings / error)"),
        "W": (92, 10, 13, 6.5, "proc", "finally:\nsleep(1.5s)"),
    }
    E = [("S", "r", "F", "l", ""), ("F", "r", "D", "l", ""), ("D", "r", "P", "l", "예"), ("P", "r", "L", "l", ""),
         ("D", "b", "X", "t", "403·429·5xx\n(차단 우회 금지)"),
         ("F", "b", "X", "l", "예외", [(28, 10)]),
         ("L", "b", "W", "t", ""), ("X", "r", "R", "l", ""), ("W", "l", "R", "r", "")]
    return _flow(N, E, (16, 6.2), ((0, 102), (0, 40)), "순서도 ② 수집기 장애 격리  (BaseCollector.collect)", "flow_collect.png")


def draw_flow_dedup() -> Path:
    """③ 중복 공고 판별 · 병합 흐름."""
    N = {
        "S": (8, 28, 11, 6, "term", "공고 1건\n수신"),
        "A": (27, 28, 16, 6.5, "proc", "기업명 + 제목\n소문자화"),
        "B": (47, 28, 18, 6.5, "proc", "법인표기·공백·\n특수문자 제거"),
        "C": (67, 28, 15, 6.5, "proc", "SHA-1 해시\n= dedup_key"),
        "D": (88, 28, 17, 10, "dec", "DB에\n같은 키?"),
        "U": (88, 10, 22, 6.5, "proc", "UPDATE last_seen_at\n(신규 아님)"),
        "I": (60, 10, 22, 6.5, "db", "INSERT job_posting\n(신규)"),
        "H": (30, 10, 24, 6.5, "db", "posting_hit INSERT\n(사이트·키워드·순위)"),
    }
    E = [("S", "r", "A", "l", ""), ("A", "r", "B", "l", ""), ("B", "r", "C", "l", ""), ("C", "r", "D", "l", ""),
         ("D", "r", "U", "r", "예", [(100, 28), (100, 10)]),  # 이미 있음 → 갱신만 (오른쪽으로 우회)
         ("D", "b", "I", "t", "아니오", [(88, 20), (60, 20)]),  # 없음 → 신규 INSERT
         ("U", "b", "H", "b", "", [(88, 4), (30, 4)]),  # 갱신 후에도 발견 이력(posting_hit)은 남긴다
         ("I", "l", "H", "r", "")]
    return _flow(N, E, (16, 5.8), ((0, 104), (0, 40)), "순서도 ③ 중복 공고 판별·병합  (JobPosting.dedup_key + db.save_posting)", "flow_dedup.png")


# =========================================================================== #
# 3. 간트차트
# =========================================================================== #
GANTT = [  # (작업, 시작, 끝, 색)   날짜는 2026-11-27 ~ 2026-12-31
    ("1. 기획 · 아이디어 선정", "2026-11-27", "2026-12-01", C.green),
    ("   기획서 초안 작성·제출 (12/04)", "2026-12-01", "2026-12-04", C.green),
    ("2. 요구사항 분석 · 명세", "2026-12-01", "2026-12-08", C.blue),
    ("3. 데이터 · 아키텍처 설계 (ERD)", "2026-12-04", "2026-12-11", C.blue),
    ("4. 수집기 개발 (6개 사이트)", "2026-12-07", "2026-12-16", C.purple),
    ("5. 정규화 · 중복제거 · DB", "2026-12-10", "2026-12-18", C.purple),
    ("6. CLI · 분석 쿼리 · 리포트", "2026-12-16", "2026-12-22", C.purple),
    ("7. 테스트 · 버그 수정", "2026-12-18", "2026-12-28", C.orange),
    ("8. 포트폴리오 · 발표자료", "2026-12-22", "2026-12-31", C.yellow),
]


def draw_gantt() -> Path:
    from datetime import date

    d = lambda s: date.fromisoformat(s).toordinal()  # noqa: E731
    start = d("2026-11-27")
    fig, ax = plt.subplots(figsize=(16, 6.2), dpi=200)
    fig.patch.set_facecolor(C.bg)
    ax.set_facecolor(C.bg)
    for i, (name, a, b, col) in enumerate(GANTT):
        y = len(GANTT) - i
        ax.barh(y, d(b) - d(a) + 1, left=d(a) - start, height=0.55, color=col, ec=C.border, zorder=3)
        ax.text(d(a) - start + 0.2, y, f"{a[5:]} ~ {b[5:]}", color="#0d1117", fontsize=7.5, va="center", fontweight="bold", zorder=4)
    ax.set_yticks([len(GANTT) - i for i in range(len(GANTT))])
    ax.set_yticklabels([g[0] for g in GANTT], color=C.text, fontsize=9)
    days = d("2026-12-31") - start + 1
    ax.set_xlim(0, days)
    ax.set_xticks(range(0, days, 3))
    ax.set_xticklabels([date.fromordinal(start + i).strftime("%m/%d") for i in range(0, days, 3)], color=C.muted, fontsize=8)
    ax.grid(axis="x", color=C.border, lw=0.6, zorder=0)
    ax.axvline(d("2026-12-04") - start + 0.5, color=C.red, lw=1.6, ls="--", zorder=5)  # 기획서 초안 마감
    ax.text(d("2026-12-04") - start + 0.8, len(GANTT) + 0.55, "12/04 기획서 초안 제출", color=C.red, fontsize=8.5, fontweight="bold")
    for s in ax.spines.values():
        s.set_color(C.border)
    ax.tick_params(colors=C.muted, length=0)
    fig.subplots_adjust(left=0.24, right=0.98, top=0.92, bottom=0.08)
    ax.set_title("개발 일정 간트차트  (2026-11-27 ~ 2026-12-31)", color=C.text, fontsize=13, fontweight="bold", loc="left")
    p = OUT / "gantt.png"
    fig.savefig(p, facecolor=C.bg)
    plt.close(fig)
    return p


# =========================================================================== #
# 4. 수집 결과 통계 차트 (실제 DB 에서 읽어서 그린다)
# =========================================================================== #
def draw_stats() -> list[Path]:
    db = ROOT / "data" / "jobradar.db"
    conn = sqlite3.connect(db)
    sites = conn.execute("SELECT s.name, COUNT(*) FROM posting_hit h JOIN site s USING(site_id) GROUP BY s.site_id ORDER BY 2 DESC").fetchall()
    fam = conn.execute("SELECT job_family, COUNT(*) FROM job_posting GROUP BY 1 ORDER BY 2 DESC").fetchall()
    paths = []

    fig, ax = plt.subplots(figsize=(7.4, 4.2), dpi=200)
    fig.patch.set_facecolor(C.bg)
    ax.set_facecolor(C.bg)
    names, vals = zip(*sites)
    bars = ax.barh(names[::-1], vals[::-1], color=C.blue, ec=C.border)
    for b, v in zip(bars, vals[::-1]):
        ax.text(v + 0.5, b.get_y() + b.get_height() / 2, str(v), color=C.text, va="center", fontsize=10, fontweight="bold")
    ax.set_title("사이트별 수집 건수 (원본, 중복 포함)", color=C.text, fontsize=11, loc="left")
    ax.tick_params(colors=C.text)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks([])
    fig.tight_layout()
    paths.append(OUT / "chart_sites.png")
    fig.savefig(paths[-1], facecolor=C.bg)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.4, 4.2), dpi=200)
    fig.patch.set_facecolor(C.bg)
    palette = [C.blue, C.green, C.purple, C.orange, C.yellow, C.red, "#79c0ff", "#56d364", "#d2a8ff"]
    names, vals = zip(*fam)
    ax.pie(vals, labels=[f"{n} {v}" for n, v in zip(names, vals)], colors=palette[: len(vals)], startangle=90, counterclock=False,
           wedgeprops=dict(width=0.42, edgecolor=C.bg), textprops=dict(color=C.text, fontsize=8.5))
    ax.set_title("직무 분류 비율 (중복 제거 후)", color=C.text, fontsize=11, loc="left")
    fig.tight_layout()
    paths.append(OUT / "chart_family.png")
    fig.savefig(paths[-1], facecolor=C.bg)
    plt.close(fig)
    return paths


if __name__ == "__main__":
    made = [draw_erd(), draw_flow_system(), draw_flow_collect(), draw_flow_dedup(), draw_gantt(), *draw_stats()]
    for m in made:
        print("saved", m.relative_to(ROOT))
