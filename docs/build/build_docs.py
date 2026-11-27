"""
docs/build/build_docs.py
========================

제출 문서 8종을 **PPTX 로 생성**한다.  (PDF 는 export_pdf.ps1 이 PowerPoint 로 변환)

    python docs/build/diagrams.py      # ① 이미지(ERD·순서도·간트·차트) 생성
    python docs/build/build_docs.py    # ② PPTX 8종 생성
    powershell docs/build/export_pdf.ps1   # ③ PDF 변환

문서 안의 코드 조각은 **실제 소스 파일에서 ast 로 추출**하므로 문서와 코드가 어긋나지 않는다.
통계 수치(건수 등)도 실제 DB/수집 결과 JSON 에서 읽어 온다.
"""
from __future__ import annotations

import ast
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from diagrams import ERD_TABLES, GANTT  # noqa: E402
from pptx_lib import Deck  # noqa: E402
from theme import C  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
IMG = ROOT / "docs" / "images"
OUT = ROOT / "docs" / "pptx"
META = ["JobRadar · 개발자 채용공고 통합 수집·분석 플랫폼", "작성일 2026-11-27  |  기획서 초안 제출 기한 2026-12-04", "github.com/mycom0216/jobradar"]


# --------------------------------------------------------------------------- #
# 데이터 로딩
# --------------------------------------------------------------------------- #
def src(rel_path: str, name: str) -> str:
    """소스 파일에서 함수/클래스/메서드(dotted name) 코드를 그대로 뽑는다."""
    text = (ROOT / rel_path).read_text(encoding="utf-8")
    tree, node = ast.parse(text), None
    scope = tree
    for part in name.split("."):
        node = next(n for n in ast.walk(scope) if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == part)
        scope = node
    start = (node.decorator_list[0].lineno if node.decorator_list else node.lineno) - 1
    seg = text.splitlines()[start : node.end_lineno]
    # 들여쓰기 제거(메서드 → 최상위처럼 보이게)
    indent = len(seg[0]) - len(seg[0].lstrip())
    return "\n".join(l[indent:] for l in seg)


postings = json.loads((ROOT / "data" / "collected_postings.json").read_text(encoding="utf-8"))
conn = sqlite3.connect(ROOT / "data" / "jobradar.db")
N_RAW = len(postings)
N_UNIQ = conn.execute("SELECT COUNT(*) FROM job_posting").fetchone()[0]
N_DUP = N_RAW - N_UNIQ
N_COMPANY = conn.execute("SELECT COUNT(*) FROM company").fetchone()[0]
N_MULTI = conn.execute("SELECT COUNT(*) FROM (SELECT posting_id FROM posting_hit GROUP BY posting_id HAVING COUNT(DISTINCT site_id)>1)").fetchone()[0]
SITES = [("saramin", "사람인"), ("jobkorea", "잡코리아"), ("work24", "고용24"), ("jobplanet", "잡플래닛"), ("jumpit", "점핏"), ("incruit", "인크루트")]
KEYWORDS = ["소프트웨어개발자", "개발자", "인공지능개발자"]
SITE_NAME = dict(SITES)
STAT = f"원본 {N_RAW}건 → 중복 병합 {N_DUP}건 → 고유 공고 {N_UNIQ}건 (기업 {N_COMPANY}곳)"


# =========================================================================== #
# 01. 기획서 (초안)
# =========================================================================== #
def build_planning() -> Path:
    d = Deck("01_기획서_초안.pptx")
    d.cover("JobRadar", "프로젝트 기획서 (초안)", "docs/01_planning", META)
    d.toc([("01", "프로젝트 개요"), ("02", "배경 및 문제 정의"), ("03", "추천 프로젝트 후보 비교"), ("04", "선정 프로젝트 & 이유"), ("05", "목표 및 범위"), ("06", "핵심 기능"),
           ("07", "시스템 구성(아키텍처)"), ("08", "기술 스택"), ("09", "데이터 수집 대상(6개 사이트)"), ("10", "기대 효과"), ("11", "리스크 및 대응"), ("12", "일정 요약 / 제출 계획")])
    d.bullets("01. 프로젝트 개요", [
        ("프로젝트명: JobRadar (잡레이더)", ["'채용공고를 한눈에 감지하는 레이더' — 흩어진 공고를 한 곳으로"]),
        ("한 줄 정의: 6개 채용 사이트의 개발자 공고를 자동 수집 · 정규화 · 중복 제거 · 분석하는 플랫폼", []),
        ("검색 키워드: 소프트웨어개발자 / 개발자 / 인공지능개발자", []),
        ("대상 사이트: 사람인 · 잡코리아 · 고용24 · 잡플래닛 · 점핏 · 인크루트", []),
        ("현재 상태: v0.1 프로토타입 구현 완료 (수집→저장→분석 CLI, 단위 테스트 21건 통과)", []),
    ], "docs/01_overview.md")
    d.cards("02. 배경 및 문제 정의", [
        ("문제 ① 정보 분산", "개발자 채용공고가 6개 이상의 사이트에 흩어져 있어\n같은 키워드로 매번 6번씩 검색해야 한다."),
        ("문제 ② 중복·표기 불일치", f"같은 공고가 여러 사이트에 동시에 올라온다.\n이번 수집에서 원본 {N_RAW}건 중 {N_DUP}건이 중복이었다."),
        ("문제 ③ 비교 어려움", "경력·마감일·근무지 표기가 사이트마다 달라\n'3년 이하 · 이번 주 마감' 같은 조건 검색이 불가능."),
    ], cols=3, path="docs/02_problem.md")
    d.table("03. 추천 프로젝트 후보 비교", ["#", "프로젝트", "한 줄 설명", "핵심 기술", "난이도", "포트폴리오 가치", "선정"], [
        ["1", "JobRadar", "채용공고 6개 사이트 통합 수집·분석", "크롤링·SQLite·정규화·테스트", "중", "상 (데이터 파이프라인 전체)", "◎ 선정·구현"],
        ["2", "ResumeFit", "이력서 ↔ 공고 AI 매칭 점수화", "임베딩·LLM·유사도", "상", "상 (AI 직군 어필)", "후속(JobRadar 연계)"],
        ["3", "CodeNote", "코딩테스트 오답노트 + 복습 스케줄러", "간격반복(SM-2)·SQLite", "하", "중", "후보"],
        ["4", "DevFolio", "GitHub 연동 포트폴리오 자동 생성", "GitHub API·템플릿", "중", "중", "후보"],
        ["5", "DocuRAG", "사내 문서 RAG 질의응답 챗봇", "벡터DB·LLM·RAG", "상", "상", "후보"],
        ["6", "SpendLens", "가계부 소비 패턴·이상거래 탐지", "pandas·통계·시각화", "하", "중", "후보"],
    ], [0.5, 1.6, 3.4, 2.7, 0.8, 2.1, 1.2], path="docs/03_candidates.md", size=11.5, per_slide=7, row_h=0.62,
        color_col={6: {"◎ 선정·구현": C.green, "후속(JobRadar 연계)": C.blue}})
    d.bullets("04. 선정 프로젝트 & 이유", [
        ("JobRadar 선정 이유", [
            "① 취업 준비라는 실제 문제를 해결 — 만든 사람이 가장 먼저 쓰는 서비스",
            "② 수집(Collector) → 정규화 → DB → 분석 → 문서까지 '데이터 파이프라인 전체'를 하나로 보여 줄 수 있음",
            "③ 사이트별 차단·동적 렌더링 등 현실적 기술 문제를 해결하며 문제해결 경험을 포트폴리오로 남김",
            "④ 후속 프로젝트(ResumeFit AI 매칭)의 데이터 기반이 되어 확장성이 큼",
        ]),
        ("추천 로드맵: JobRadar(1단계) → ResumeFit(2단계, AI 매칭) → DevFolio(3단계, 포트폴리오 자동화)", []),
    ], "docs/04_decision.md", size=17)
    d.bullets("05. 목표 및 범위", [
        ("목표 (SMART)", ["2026-12-31 까지 6개 사이트 × 3개 키워드 자동 수집 파이프라인 완성",
                         "수집 성공률 100%(사이트 1곳 장애 시에도 나머지 계속 수집)", f"현재 달성: {STAT}"]),
        ("범위 (In Scope)", ["공개된 검색 결과 목록(제목·기업·근무지·경력·마감일·링크)", "정규화 · 중복 제거 · SQLite 저장 · CLI 통계/검색"]),
        ("제외 (Out of Scope)", ["로그인이 필요한 정보, 개인정보, 지원서 자동 제출", "봇 차단·캡차 우회 (윤리·법적 이유로 금지)"]),
    ], "docs/05_scope.md", size=16)
    d.cards("06. 핵심 기능", [
        ("멀티 사이트 수집", "사이트별 어댑터(수집기)로\n6개 사이트를 동일 인터페이스로 수집"),
        ("정규화", "경력 '3년↑' → 3, 마감일 '~11/30' → 날짜,\n직무 분류·기술 스택 자동 추출"),
        ("중복 병합", "기업명+제목 SHA-1 해시(dedup_key)로\n사이트 간 중복 공고를 1건으로 병합"),
        ("장애 격리", "403/구조 변경 등으로 한 사이트가 실패해도\n나머지는 계속 수집, 실패 사유 기록"),
        ("분석 리포트", "직무·경력·기술 스택 Top-N,\n7일 내 마감 공고 조회"),
        ("CLI 검색", "키워드·최대 경력 조건으로\n저장된 공고를 즉시 검색"),
    ], cols=3, path="docs/06_features.md", body_size=12.5)
    d.image("07. 시스템 구성 — 수집 파이프라인", IMG / "flow_system.png", "수집 → 정규화 → 중복 판별 → 저장 → 통계 (순서도 ①)", "docs/images")
    d.cards("08. 기술 스택", [
        ("Language", "Python 3.10+\n(dataclass · type hint · argparse)"),
        ("수집", "requests · BeautifulSoup4\n공개 JSON API(점핏)"),
        ("저장", "SQLite 3 (외부 DB 불필요)\nUPSERT · 트랜잭션 · FK"),
        ("품질", "pytest 21 tests\nHTML fixture 기반 파서 테스트"),
        ("문서/시각화", "python-pptx · matplotlib\nERD·순서도 코드로 생성"),
        ("형상관리", "Git · GitHub (Public)\nMIT License"),
    ], cols=3, path="docs/08_stack.md")
    d.table("09. 데이터 수집 대상 (6개 사이트)", ["사이트", "수집 방식", "특징 / 이슈", "상태"], [
        ["사람인", "HTML 파싱 (SSR)", "서버 렌더링, CSS 클래스 명확", "자동 수집 ✔"],
        ["잡코리아", "HTML 파싱 (Next.js)", "Tailwind 클래스 → data 속성·텍스트 순서로 파싱", "자동 수집 ✔"],
        ["인크루트", "HTML 파싱", "ul.c_row 구조, 검색어 강조 태그 제거 필요", "자동 수집 ✔"],
        ["점핏", "공개 JSON API", "구조화된 기술 스택 제공, 가장 안정적", "자동 수집 ✔"],
        ["고용24", "스냅샷(브라우저)", "목록이 JS·POST 동적 렌더링 → 공식 API 연동 예정", "스냅샷 ✔"],
        ["잡플래닛", "스냅샷(브라우저)", "requests 403(봇 차단) → 우회 금지, 제휴/공식 API 검토", "스냅샷 ✔"],
    ], [1.6, 2.4, 6.0, 2.3], path="docs/09_sources.md", size=12.5, row_h=0.62)
    d.bullets("10. 기대 효과", [
        "검색 시간 단축: 6개 사이트 × 3개 키워드(18회 검색) → 명령 1회",
        f"중복 제거로 확인할 공고 수 감소: 이번 수집 {N_RAW}건 → {N_UNIQ}건 ({N_DUP / N_RAW:.0%} 감소)",
        "마감 임박·경력 조건 필터로 '지원 가능한 공고'만 빠르게 선별",
        "수집 데이터를 축적해 기술 스택·직무 트렌드 분석 가능 (AI/ML 직무 비중 등)",
        "포트폴리오: 설계 → 구현 → 테스트 → 문서화 전 과정을 증명하는 결과물",
    ], "docs/10_effect.md", size=18)
    d.table("11. 리스크 및 대응", ["리스크", "영향", "가능성", "대응 방안"], [
        ["사이트 화면 개편으로 파서 파손", "수집 실패", "높음", "fetch/parse 분리 + HTML fixture 테스트, 장애 격리로 타 사이트 영향 차단"],
        ["봇 차단(403/캡차)", "수집 불가", "중간", "우회 금지 원칙. 공식 API·제휴 검토, 스냅샷 수집기로 대체"],
        ["과도한 요청에 따른 서버 부하/IP 차단", "수집 중단", "낮음", "요청 간 1.5초 지연, 사이트·키워드당 소량 수집"],
        ["이용약관·저작권 문제", "법적 분쟁", "중간", "공개 목록 메타데이터만 수집, 원문 링크 제공, 상업적 이용 금지"],
        ["일정 지연", "제출 지연", "중간", "12/04 초안 우선 제출, 기능은 P1→P2→P3 우선순위로 단계 구현"],
    ], [3.4, 1.6, 1.2, 6.1], path="docs/11_risk.md", size=12, row_h=0.7)
    d.image("12. 일정 요약", IMG / "gantt.png", "12/04 기획서 초안 제출 → 12/31 최종 산출물 (상세는 04_개발일정표 참고)", "docs/images")
    return d.save(OUT)


# =========================================================================== #
# 요구사항 정의 (분석서·명세서가 공유)
# =========================================================================== #
FR = [  # (ID, 요구사항명, 설명, 우선순위, 구현 모듈, 검수 기준, 상태)
    ("FR-01", "검색 키워드 3종", "소프트웨어개발자/개발자/인공지능개발자 키워드로 각 사이트를 검색한다", "P1", "models.DEFAULT_KEYWORDS", "사이트당 3개 키워드가 모두 실행됨", "완료"),
    ("FR-02", "6개 사이트 수집", "사람인·잡코리아·고용24·잡플래닛·점핏·인크루트에서 공고 목록을 수집한다", "P1", "collectors/*", "6개 사이트 × 3키워드 = 18건 실행, 성공 기록", "완료"),
    ("FR-03", "표준 스키마 변환", "모든 공고를 JobPosting 모델 하나로 변환한다", "P1", "models.JobPosting", "수집기 반환 타입이 모두 JobPosting", "완료"),
    ("FR-04", "경력 파싱", "'경력 3년↑', '신입/경력' 등을 최소 연차(정수)로 변환한다", "P1", "normalizer.parse_career_min", "단위 테스트 6케이스 통과", "완료"),
    ("FR-05", "마감일 파싱", "'~11/30(월)', ISO 일시, '상시' 를 날짜/NULL 로 변환한다", "P1", "normalizer.parse_deadline", "연도 롤오버·잘못된 날짜 테스트 통과", "완료"),
    ("FR-06", "중복 공고 병합", "기업명+제목 해시로 사이트 간 같은 공고를 1건으로 병합한다", "P1", "JobPosting.dedup_key, db.save_posting", "동일 공고 2건 → job_posting 1행, hit 2행", "완료"),
    ("FR-07", "직무 분류", "AI/ML·백엔드·프론트엔드 등으로 자동 분류한다", "P2", "normalizer.classify_job_family", "우선순위 규칙 테스트 통과", "완료"),
    ("FR-08", "기술 스택 추출", "제목/태그에서 Python·Java 등 기술명을 추출한다", "P2", "normalizer.extract_tech_stack", "중복 제거·순서 유지 테스트 통과", "완료"),
    ("FR-09", "저장 및 발견 이력", "SQLite 에 저장하고 실행·사이트·키워드·순위 이력을 남긴다", "P1", "db.py, sql/schema.sql", "posting_hit 에 이력 저장", "완료"),
    ("FR-10", "수집 명령(CLI)", "collect 명령으로 전체/일부 사이트를 수집한다", "P1", "cli.cmd_collect", "건수·성공/실패 요약 출력", "완료"),
    ("FR-11", "통계 리포트", "사이트·키워드·직무·경력·기술 Top10 통계를 보여 준다", "P2", "analytics.py, cli.cmd_report", "5종 통계 출력", "완료"),
    ("FR-12", "공고 검색", "단어·최대 경력 조건으로 저장된 공고를 검색한다", "P2", "cli.cmd_search", "조건에 맞는 공고만 출력", "완료"),
    ("FR-13", "마감 임박 조회", "7일 내 마감 공고를 마감일 순으로 보여 준다", "P2", "analytics.closing_soon", "마감일 오름차순 출력", "완료"),
    ("FR-14", "원본 JSON 덤프", "수집 원본을 JSON 으로 내보낸다", "P3", "pipeline.run_pipeline(dump_json)", "data/collected_postings.json 생성", "완료"),
    ("FR-15", "관심 공고(북마크)", "공고를 저장하고 지원 상태·메모를 관리한다", "P3", "bookmark 테이블", "CRUD 명령 제공", "스키마만"),
    ("FR-16", "이력서 매칭(AI)", "이력서와 공고의 적합도를 점수화한다", "P3", "(후속) ResumeFit", "Top-N 추천", "계획"),
]
NFR = [
    ("NFR-01", "성능", "18개 조합(6사이트×3키워드) 수집이 3분 이내에 끝난다", "측정: 실행 시간"),
    ("NFR-02", "수집 매너", "요청 사이 1.5초 이상 지연, UA 명시", "코드: REQUEST_DELAY"),
    ("NFR-03", "장애 격리", "1개 사이트 실패가 전체를 중단시키지 않는다", "CollectResult.error"),
    ("NFR-04", "테스트 가능성", "파서는 네트워크 없이 HTML fixture 로 테스트 가능", "pytest 21건 통과"),
    ("NFR-05", "보안", "모든 SQL 은 파라미터 바인딩, 개인정보 미수집", "코드 리뷰"),
    ("NFR-06", "확장성", "새 사이트 추가 = 수집기 1파일 + 등록 1줄", "build_collectors()"),
    ("NFR-07", "준법·윤리", "차단 우회 금지, 공개 데이터만, 원문 링크 제공", "정책 문서"),
    ("NFR-08", "이식성", "Python 3.10+ · 외부 DB 없이 단일 파일(SQLite)", "requirements.txt"),
]


# =========================================================================== #
# 02. 요구사항분석서
# =========================================================================== #
def build_analysis() -> Path:
    d = Deck("02_요구사항분석서.pptx")
    d.cover("JobRadar", "요구사항 분석서", "docs/02_requirements_analysis", META)
    d.bullets("개요 (Overview)", [
        ("문서 목적", ["JobRadar 가 해결해야 할 문제와 사용자 요구를 분석하고, 명세서(03)의 기초 자료를 제공한다."]),
        ("분석 범위", ["6개 채용 사이트(사람인·잡코리아·고용24·잡플래닛·점핏·인크루트)의 검색 결과 수집·정규화·저장·분석"]),
        ("분석 방법", ["현행 사이트 실사(검색 결과 구조·접근 가능성 조사) → 이해관계자 정의 → 요구사항 도출 → 유스케이스 · 제약 정리"]),
        ("대상 독자", ["기획 검토자 · 개발자 · 테스터 · 포트폴리오 평가자"]),
        ("용어", ["공고=채용공고 1건 / 수집기=사이트별 어댑터 / dedup_key=중복 판별 해시 / 스냅샷=브라우저로 저장한 수집 결과"]),
    ], "docs/00_overview.md", size=16)
    d.toc([("01", "분석 배경과 목표"), ("02", "이해관계자 분석"), ("03", "현행 사이트 분석 (6개)"), ("04", "수집 결과 개요"), ("05", "요구사항 도출 — 기능"),
           ("06", "요구사항 도출 — 비기능"), ("07", "유스케이스 목록"), ("08", "유스케이스 상세"), ("09", "업무 흐름(순서도)"), ("10", "제약사항 · 가정 · 리스크"), ("11", "요구사항 우선순위"), ("12", "추적성 및 다음 단계")])
    d.bullets("01. 분석 배경과 목표", [
        ("As-Is", ["개발자 공고를 보려면 6개 사이트에서 각각 3개 키워드(18회)로 반복 검색", "사이트마다 경력·마감일 표기가 달라 조건 비교 불가", f"같은 공고 중복 노출 ({N_RAW}건 중 {N_DUP}건이 중복)"]),
        ("To-Be", ["명령 1회로 전체 수집 → 표준화 → 중복 제거 → 저장", "경력·마감 임박·직무·기술 스택 기준으로 즉시 필터/통계"]),
        ("분석 목표", ["수집 가능성 검증(사이트별 접근 방식 확정)", "검증 가능한 요구사항(FR 16 · NFR 8) 도출"]),
    ], "docs/01_background.md", size=16)
    d.table("02. 이해관계자 분석", ["이해관계자", "역할", "관심사 / 요구", "영향도"], [
        ["구직자(주 사용자)", "공고 검색·선별", "빠른 통합 검색, 중복 없음, 마감 임박 알림", "높음"],
        ["개발자(운영자)", "수집기 유지보수", "사이트 개편 시 쉬운 수정, 테스트 자동화", "높음"],
        ["채용 사이트 운영사", "데이터 제공처", "서버 부하 최소화, 약관 준수, 원문 트래픽 유입", "높음"],
        ["기획 검토자/평가자", "문서 심사", "요구사항 추적성, 설계의 타당성", "중간"],
    ], [2.6, 2.4, 5.6, 1.7], path="docs/02_stakeholders.md", size=13, row_h=0.65)
    d.table("03. 현행 사이트 분석 (2026-11-27 실사)", ["사이트", "검색 결과 접근", "HTTP 확인", "주요 필드", "수집 전략"], [
        ["사람인", "GET 검색 URL, SSR HTML", "200 · 약 2.2MB", "제목·기업·근무지·경력·학력·마감일·태그", "BeautifulSoup 파싱"],
        ["잡코리아", "GET 검색 URL, Next.js SSR", "200 · 약 0.4MB", "제목·기업·근무지·경력·직무태그", "data-sentry-component + 텍스트 순서"],
        ["인크루트", "GET 검색 URL, HTML", "200 · 약 67KB", "제목·기업·근무지·경력·학력·고용형태·마감일", "ul.c_row 파싱"],
        ["점핏", "공개 JSON API", "200 · JSON", "제목·기업·기술스택·경력 범위·마감일", "JSON 파싱"],
        ["고용24", "POST 폼(동적 목록)", "GET 은 빈 목록", "제목·기업·근무지·경력·학력·급여·마감일", "브라우저 스냅샷 → 공식 API 전환"],
        ["잡플래닛", "SPA, 봇 차단", "requests 403", "제목·기업·마감 D-day (원문=잡코리아)", "브라우저 스냅샷, 우회 금지"],
    ], [1.5, 2.8, 1.8, 3.6, 2.6], path="docs/03_site_analysis.md", size=11.5, row_h=0.72, per_slide=6)
    d.two_col_image("04. 수집 결과 개요", IMG / "chart_sites.png", IMG / "chart_family.png", STAT + f"  ·  2개 이상 사이트에서 동시에 발견된 공고 {N_MULTI}건")
    d.table("05. 요구사항 도출 — 기능 (FR)", ["ID", "요구사항", "설명", "우선순위"], [[a, b, c, p] for a, b, c, p, *_ in FR], [0.9, 2.4, 7.8, 1.2], path="docs/05_fr.md", size=11.5, per_slide=8, row_h=0.56,
            mono_cols=(0,), color_col={3: {"P1": C.red, "P2": C.yellow, "P3": C.muted}})
    d.table("06. 요구사항 도출 — 비기능 (NFR)", ["ID", "분류", "요구 내용"], [[a, b, c] for a, b, c, _ in NFR], [1.1, 1.8, 9.4], path="docs/06_nfr.md", size=13, row_h=0.55, mono_cols=(0,))
    d.table("07. 유스케이스 목록", ["UC", "유스케이스", "액터", "관련 FR"], [
        ["UC-01", "전체 사이트 수집 실행", "구직자/스케줄러", "FR-01~03, 09, 10"],
        ["UC-02", "특정 사이트만 수집", "구직자", "FR-02, 10"],
        ["UC-03", "통계 리포트 조회", "구직자", "FR-11"],
        ["UC-04", "조건 검색(키워드·경력)", "구직자", "FR-12"],
        ["UC-05", "마감 임박 공고 확인", "구직자", "FR-13"],
        ["UC-06", "수집 실패 사이트 확인·재시도", "운영자", "NFR-03, FR-10"],
        ["UC-07", "신규 사이트 수집기 추가", "개발자", "NFR-06"],
    ], [1.2, 5.0, 3.0, 3.1], path="docs/07_uc_list.md", size=13, row_h=0.58, mono_cols=(0,))
    d.table("08. 유스케이스 상세 — UC-01 전체 사이트 수집", ["항목", "내용"], [
        ["액터", "구직자 (CLI 사용), 스케줄러(향후)"],
        ["사전조건", "Python 환경, 인터넷 연결, data/snapshots/*.json 존재"],
        ["기본 흐름", "1) `python -m jobradar collect` 실행  2) 6개 사이트×3키워드 순회 수집  3) 정규화  4) 중복 판별  5) DB 저장  6) 요약 출력"],
        ["대체 흐름", "A) 사이트 응답 오류(403 등) → 오류 기록 후 다음 조합 진행   B) 파싱 0건 → 빈 결과로 기록"],
        ["사후조건", "job_posting / posting_hit / collect_run 갱신, 일부 실패 시 종료코드 1"],
        ["예외", "DB 쓰기 실패 → 트랜잭션 롤백 (반쯤 저장된 상태 방지)"],
    ], [2.2, 10.1], path="docs/08_uc01.md", size=13, row_h=0.72)
    d.image("09. 업무 흐름 — 순서도 ① 수집 파이프라인", IMG / "flow_system.png", None, "docs/images")
    d.table("10. 제약사항 · 가정 · 리스크", ["구분", "내용"], [
        ["제약", "공개된 검색 결과만 수집, 로그인·개인정보·캡차 우회 금지"],
        ["제약", "요청 간 최소 1.5초 지연, 사이트·키워드당 소량(기본 20건) 수집"],
        ["가정", "사이트 HTML 구조는 단기간(수 주) 유지 — 개편 시 수집기만 수정"],
        ["가정", "고용24·잡플래닛은 공식 API/제휴 전까지 스냅샷으로 대체"],
        ["리스크", "화면 개편으로 파서 파손 → fixture 테스트로 조기 발견"],
        ["리스크", "약관·저작권 이슈 → 메타데이터와 원문 링크만 보관"],
    ], [1.6, 10.7], path="docs/10_constraints.md", size=13, row_h=0.62, color_col={0: {"제약": C.red, "가정": C.blue, "리스크": C.yellow}})
    d.table("11. 요구사항 우선순위 (MoSCoW)", ["우선순위", "의미", "해당 요구사항"], [
        ["P1 (Must)", "없으면 서비스 불가", "FR-01~06, 09, 10"],
        ["P2 (Should)", "가치 높음, 일정 허용 시", "FR-07, 08, 11, 12, 13"],
        ["P3 (Could)", "후속 단계", "FR-14, 15, 16"],
    ], [2.2, 4.0, 6.1], path="docs/11_priority.md", size=14, row_h=0.7, color_col={0: {"P1 (Must)": C.red, "P2 (Should)": C.yellow, "P3 (Could)": C.muted}})
    d.bullets("12. 추적성 및 다음 단계", [
        "FR/NFR → 구현 모듈 → 테스트 케이스로 연결되는 추적 매트릭스는 03_요구사항명세서에 정리",
        "다음 단계: 명세서 확정 → 데이터정의서(ERD) → 개발일정표 → v0.2 고도화(공식 API 연동, 북마크 CLI)",
        "초안 제출: 2026-12-04 (기획서) / 분석서·명세서는 12/08 확정 예정",
    ], "docs/12_next.md", size=18)
    return d.save(OUT)


# =========================================================================== #
# 03. 요구사항명세서
# =========================================================================== #
def build_spec() -> Path:
    d = Deck("03_요구사항명세서.pptx")
    d.cover("JobRadar", "요구사항 명세서 (SRS)", "docs/03_requirements_spec", META)
    d.toc([("01", "문서 개요"), ("02", "기능 요구사항 명세"), ("03", "비기능 요구사항 명세"), ("04", "인터페이스 요구사항"), ("05", "데이터 요구사항"), ("06", "요구사항 추적 매트릭스"), ("07", "대표 요구사항 구현 코드")])
    d.bullets("01. 문서 개요", [
        "버전 0.1 (초안) · 2026-11-27 · 표기 규칙: FR-nn(기능) / NFR-nn(비기능)",
        "우선순위: P1 필수 · P2 권장 · P3 선택     |     상태: 완료 / 스키마만 / 계획",
        f"요약: 기능 {len(FR)}건 (완료 {sum(1 for f in FR if f[6] == '완료')}건) · 비기능 {len(NFR)}건",
    ], "docs/01_intro.md", size=18)
    d.table("02. 기능 요구사항 명세", ["ID", "요구사항명", "검수(수용) 기준", "우선", "상태"], [[a, b, f, p, st] for a, b, c, p, m, f, st in FR], [0.9, 2.5, 6.3, 0.9, 1.7],
            path="docs/02_fr_spec.md", size=11.5, per_slide=8, row_h=0.58, mono_cols=(0,),
            color_col={3: {"P1": C.red, "P2": C.yellow, "P3": C.muted}, 4: {"완료": C.green, "스키마만": C.yellow, "계획": C.muted}})
    d.table("03. 비기능 요구사항 명세", ["ID", "분류", "요구 내용", "검증 방법"], [list(n) for n in NFR], [1.1, 1.5, 6.5, 3.2], path="docs/03_nfr_spec.md", size=12, row_h=0.58, mono_cols=(0,))
    d.table("04. 인터페이스 요구사항", ["구분", "명세"], [
        ["CLI", "python -m jobradar collect [--sites …] [--limit N] [--dump PATH]"],
        ["CLI", "python -m jobradar report   /   python -m jobradar search <단어> [--max-career N]"],
        ["종료코드", "0 = 전체 성공 / 1 = 일부 사이트 실패 (스케줄러·CI 감지용)"],
        ["외부 입력", "각 채용 사이트 공개 검색 결과(HTML/JSON), data/snapshots/*.json"],
        ["외부 출력", "SQLite 파일(data/jobradar.db), data/collected_postings.json"],
    ], [1.8, 10.5], path="docs/04_interface.md", size=13, row_h=0.65, mono_cols=(1,))
    d.table("05. 데이터 요구사항", ["항목", "요구"], [
        ["공고 식별", "dedup_key(SHA-1)는 UNIQUE — 사이트가 달라도 동일 공고는 1행"],
        ["필수 필드", "title, company, source_url 은 NOT NULL, 나머지는 빈 문자열/NULL 허용"],
        ["경력", "career_min: 0=신입/무관, N=최소 연차, NULL=판단 불가"],
        ["마감일", "deadline: YYYY-MM-DD, NULL=상시/불명 (2099-12-31 표기는 상시로 변환)"],
        ["이력 보존", "같은 공고의 사이트·키워드·순위 발견 이력은 posting_hit 에 모두 보존"],
        ["상세", "컬럼 단위 정의는 06_데이터정의서 참고"],
    ], [2.2, 10.1], path="docs/05_data_req.md", size=13, row_h=0.62)
    d.table("06. 요구사항 추적 매트릭스 (FR → 구현 → 테스트)", ["ID", "구현 모듈", "테스트"], [
        ["FR-04", "normalizer.parse_career_min", "test_normalizer::test_parse_career_min (6)"],
        ["FR-05", "normalizer.parse_deadline", "test_normalizer::test_parse_deadline (7)"],
        ["FR-06", "JobPosting.dedup_key / db.save_posting", "test_parsers_and_db::test_same_posting_on_two_sites_is_merged"],
        ["FR-07", "normalizer.classify_job_family", "test_normalizer::test_classify_job_family_priority"],
        ["FR-08", "normalizer.extract_tech_stack", "test_normalizer::test_extract_tech_stack_*"],
        ["FR-02", "collectors/saramin·incruit·jumpit", "test_parsers_and_db::test_*_parser (3)"],
        ["NFR-03", "BaseCollector.collect", "6개 사이트 실수집 시 사이트별 OK/FAIL 출력으로 확인"],
    ], [1.1, 4.6, 6.6], path="docs/06_trace.md", size=12, row_h=0.6, mono_cols=(0, 1), per_slide=7)
    d.code("07-1. FR-06 중복 판별 키 구현", src("jobradar/models.py", "JobPosting.dedup_key"), caption="FR-06: 법인표기·공백·특수문자를 제거한 뒤 SHA-1 → 사이트가 달라도 같은 값", path="jobradar/models.py", size=12)
    d.code("07-2. FR-04 경력 파싱 구현", src("jobradar/normalizer.py", "parse_career_min"), caption="FR-04: 신입·무관=0, 'N년'=N, 정보 없음=None", path="jobradar/normalizer.py", size=12)
    return d.save(OUT)


# =========================================================================== #
# 04. 개발일정표
# =========================================================================== #
def build_schedule() -> Path:
    d = Deck("04_개발일정표.pptx")
    d.cover("JobRadar", "개발 일정표 (WBS · 간트 · 마일스톤)", "docs/04_schedule", META)
    d.image("간트차트 (2026-11-27 ~ 12-31)", IMG / "gantt.png", "빨간 점선 = 12/04 기획서 초안 제출 기한", "docs/images")
    wbs = [
        ["1.1", "아이디어 선정·후보 비교", "11/27", "12/01", "기획서 §03~04", "완료"],
        ["1.2", "기획서 초안 작성·제출", "12/01", "12/04", "01_기획서_초안", "초안 완료"],
        ["2.1", "현행 사이트 분석(6개)", "12/01", "12/05", "02_요구사항분석서", "초안 완료"],
        ["2.2", "요구사항 명세 확정", "12/05", "12/08", "03_요구사항명세서", "초안 완료"],
        ["3.1", "ERD · 데이터정의서", "12/04", "12/09", "06_데이터정의서, erd.png", "초안 완료"],
        ["3.2", "아키텍처·순서도 설계", "12/08", "12/11", "순서도 ①②③", "초안 완료"],
        ["4.1", "수집기 6종 개발", "12/07", "12/16", "collectors/*", "v0.1 완료"],
        ["5.1", "정규화·중복제거·DB", "12/10", "12/18", "normalizer, db, schema.sql", "v0.1 완료"],
        ["6.1", "CLI·분석 쿼리·리포트", "12/16", "12/22", "cli, analytics", "v0.1 완료"],
        ["7.1", "단위/통합 테스트", "12/18", "12/28", "tests/ (21건)", "21건 통과"],
        ["7.2", "고도화(공식 API·북마크 CLI)", "12/22", "12/28", "v0.2", "계획"],
        ["8.1", "포트폴리오·발표자료", "12/22", "12/31", "05, 07 문서", "초안 완료"],
    ]
    d.table("WBS (작업 분해 구조)", ["WBS", "작업", "시작", "종료", "산출물", "현황"], wbs, [0.8, 3.7, 1.0, 1.0, 3.8, 2.0], path="docs/wbs.md", size=11.5, per_slide=8, row_h=0.55, mono_cols=(0, 2, 3),
            color_col={5: {"완료": C.green, "초안 완료": C.green, "v0.1 완료": C.green, "21건 통과": C.green, "계획": C.muted}})
    d.table("마일스톤", ["마일스톤", "기한", "완료 기준(DoD)"], [
        ["M1 기획서 초안 제출", "2026-12-04", "01_기획서_초안.pptx/pdf 제출"],
        ["M2 설계 확정", "2026-12-11", "요구사항 명세 · ERD · 순서도 승인"],
        ["M3 구현 완료", "2026-12-22", "6개 사이트 수집 · 저장 · 리포트 동작"],
        ["M4 테스트 완료", "2026-12-28", "pytest 전부 통과, 18조합 실수집 성공"],
        ["M5 최종 산출물", "2026-12-31", "포트폴리오·발표자료·GitHub 정리"],
    ], [3.6, 2.0, 6.7], path="docs/milestones.md", size=13.5, row_h=0.65, mono_cols=(1,))
    d.table("주차별 계획", ["주차", "기간", "목표", "산출물"], [
        ["1주", "11/27 ~ 12/04", "기획·분석 착수, 기획서 초안 제출", "기획서 초안, 후보 비교"],
        ["2주", "12/05 ~ 12/11", "명세·ERD·순서도, 수집기 착수", "명세서, 데이터정의서"],
        ["3주", "12/12 ~ 12/18", "수집기 6종·정규화·DB 완성", "v0.1 코드"],
        ["4주", "12/19 ~ 12/25", "CLI·분석·테스트", "pytest, 리포트"],
        ["5주", "12/26 ~ 12/31", "고도화·문서·발표 정리", "포트폴리오, 발표자료"],
    ], [1.0, 2.6, 5.2, 3.5], path="docs/weekly.md", size=13.5, row_h=0.65)
    return d.save(OUT)


# =========================================================================== #
# 06. 데이터정의서
# =========================================================================== #
COL_DESC = {  # (테이블, 컬럼) → (NULL허용, 설명/예시)
    "collect_run": {"run_id": ("N", "수집 실행 ID (자동증가)"), "started_at": ("N", "시작 시각 ISO8601"), "finished_at": ("Y", "종료 시각 (실행 중이면 NULL)"),
                    "status": ("N", "running/success/partial/failed"), "total_found": ("N", "수집 원본 건수(중복 포함)"), "total_new": ("N", "신규 저장 건수")},
    "search_keyword": {"keyword_id": ("N", "키워드 ID"), "keyword": ("N", "검색어 예: 개발자"), "created_at": ("N", "등록 시각")},
    "site": {"site_id": ("N", "사이트 ID"), "code": ("N", "영문 코드 예: saramin"), "name": ("N", "표시명 예: 사람인"), "base_url": ("N", "사이트 주소"),
             "collect_method": ("N", "html / api / snapshot"), "is_active": ("N", "1=수집 대상, 0=중지")},
    "company": {"company_id": ("N", "기업 ID"), "name": ("N", "원문 표기 예: (주)케이씨엠에스"), "normalized_name": ("N", "비교용 정규화명 예: 케이씨엠에스")},
    "job_posting": {"posting_id": ("N", "공고 ID"), "site_id": ("N", "최초 발견 사이트"), "company_id": ("N", "기업 FK"), "external_id": ("N", "사이트 내부 공고 번호"),
                    "title": ("N", "공고 제목(태그 제거)"), "location": ("N", "근무지 예: 서울 강남구"), "career_text": ("N", "경력 원문 예: 경력 3년↑"),
                    "career_min": ("Y", "최소 연차 0=신입/무관, NULL=불명"), "education": ("N", "학력 조건"), "employment_type": ("N", "정규직/계약직…"),
                    "salary_text": ("N", "급여 원문(대부분 회사내규)"), "job_family": ("N", "AI/ML, 백엔드 등 분류"), "deadline": ("Y", "마감일 YYYY-MM-DD, 상시=NULL"),
                    "source_url": ("N", "공고 원문 URL"), "dedup_key": ("N", "중복 판별 SHA-1 (UNIQUE)"), "first_seen_at": ("N", "최초 발견 시각"),
                    "last_seen_at": ("N", "최근 발견 시각"), "is_active": ("N", "1=게시중, 0=마감/삭제")},
    "posting_hit": {"hit_id": ("N", "발견 이력 ID"), "run_id": ("N", "수집 실행 FK"), "posting_id": ("N", "공고 FK"), "site_id": ("N", "발견 사이트 FK"),
                    "keyword_id": ("N", "검색 키워드 FK"), "rank_no": ("N", "검색 결과 순위(1~)"), "url": ("N", "해당 사이트 URL")},
    "tech_stack": {"tech_id": ("N", "기술 ID"), "name": ("N", "표준 기술명 예: Python")},
    "posting_tech": {"posting_id": ("N", "공고 FK (복합 PK)"), "tech_id": ("N", "기술 FK (복합 PK)")},
    "bookmark": {"bookmark_id": ("N", "북마크 ID"), "posting_id": ("N", "공고 FK (UNIQUE)"), "memo": ("N", "사용자 메모"),
                 "status": ("N", "interested/applied/interview/rejected/offer"), "created_at": ("N", "저장 시각")},
}
TABLE_KR = {"collect_run": "수집 실행 이력", "search_keyword": "검색 키워드", "site": "채용 사이트", "company": "기업", "job_posting": "채용공고(본체)",
            "posting_hit": "공고 발견 이력(N:M)", "tech_stack": "기술 스택 사전", "posting_tech": "공고-기술 연결(N:M)", "bookmark": "관심 공고"}


def build_datadef() -> Path:
    d = Deck("06_데이터정의서.pptx")
    d.cover("JobRadar", "데이터 정의서 (ERD · 테이블 · 컬럼)", "docs/06_data_dictionary", META)
    d.bullets("개요", [
        ("DBMS: SQLite 3  ·  테이블 9개  ·  DDL 파일 sql/schema.sql", []),
        ("명명 규칙: 소문자 snake_case, PK=<테이블>_id, FK=참조 테이블 PK 명 그대로", []),
        ("무결성: PRAGMA foreign_keys=ON, UNIQUE(dedup_key / normalized_name …), CHECK(status/collect_method)", []),
        ("설계 핵심: 공고 본체(job_posting)와 '어디서 발견됐나'(posting_hit)를 분리 → 중복 병합 + 이력 보존", []),
    ], "docs/00_overview.md", size=17)
    d.image("ERD (Entity Relationship Diagram)", IMG / "erd.png", "1:N 관계 — site·company·collect_run·search_keyword → posting_hit/job_posting,  job_posting ↔ tech_stack(N:M, posting_tech)", "docs/images")
    d.table("테이블 목록", ["No", "테이블명", "한글명", "컬럼 수", "설명"], [
        [str(i + 1), n, TABLE_KR[n], str(len(t["cols"])), desc] for i, ((n, t), desc) in enumerate(zip(ERD_TABLES.items(), [
            "수집 1회 실행의 시작/종료/건수/상태", "소프트웨어개발자·개발자·인공지능개발자", "사람인 등 6개 사이트 기준정보", "발견 이력 — 실행×사이트×키워드×순위",
            "중복 제거 후 공고 1건=1행", "기업(정규화명으로 병합)", "관심 공고·지원 상태 메모", "공고-기술 연결 테이블", "기술 스택 표준명 사전"]))
    ], [0.6, 2.4, 2.6, 1.0, 5.7], path="docs/tables.md", size=12, row_h=0.55, per_slide=9, mono_cols=(1,))
    d.table("관계 정의 (Relationships)", ["부모 (1)", "자식 (N)", "FK 컬럼", "삭제 규칙/비고"], [
        ["site", "job_posting", "job_posting.site_id", "최초 발견 사이트"],
        ["site", "posting_hit", "posting_hit.site_id", "발견 사이트별 이력"],
        ["company", "job_posting", "job_posting.company_id", "정규화명으로 병합"],
        ["collect_run", "posting_hit", "posting_hit.run_id", "실행별 이력"],
        ["search_keyword", "posting_hit", "posting_hit.keyword_id", "키워드별 이력"],
        ["job_posting", "posting_hit", "posting_hit.posting_id", "한 공고가 여러 이력"],
        ["job_posting", "posting_tech", "posting_tech.posting_id", "ON DELETE CASCADE"],
        ["tech_stack", "posting_tech", "posting_tech.tech_id", "공고-기술 N:M"],
        ["job_posting", "bookmark (1:1)", "bookmark.posting_id UNIQUE", "ON DELETE CASCADE"],
    ], [2.3, 2.6, 4.0, 3.4], path="docs/relationships.md", size=12, row_h=0.52, per_slide=9, mono_cols=(0, 1, 2))
    for name, t in ERD_TABLES.items():
        rows = []
        for col, typ, key in t["cols"]:
            nul, desc = COL_DESC[name][col]
            rows.append([col, typ, key or "-", nul, desc])
        d.table(f"{name} — {TABLE_KR[name]}", ["컬럼명", "타입", "키", "NULL", "설명 / 예시"], rows, [2.5, 1.5, 1.1, 0.8, 6.4], path=f"sql/schema.sql#{name}",
                size=11.5, row_h=0.4 if len(rows) > 9 else 0.5, per_slide=10, mono_cols=(0, 1, 2), color_col={2: {"PK": C.yellow, "FK": C.blue, "UK": C.green, "PK,FK": C.yellow}})
    d.table("코드값 정의", ["컬럼", "값", "의미"], [
        ["site.collect_method", "html / api / snapshot", "HTML 파싱 / 공개 JSON API / 브라우저 스냅샷"],
        ["collect_run.status", "running / success / partial / failed", "실행중 / 전부 성공 / 일부 실패 / 전부 실패"],
        ["job_posting.job_family", "AI/ML · 백엔드 · 프론트엔드 · 모바일 · DevOps/인프라 · 데이터 · QA/테스트 · 임베디드/제어 · 기타 개발", "직무 분류(규칙 기반)"],
        ["job_posting.career_min", "0 / N / NULL", "신입·무관 / 최소 N년 / 판단 불가"],
        ["bookmark.status", "interested · applied · interview · rejected · offer", "관심 / 지원 / 면접 / 탈락 / 합격"],
    ], [3.2, 5.2, 3.9], path="docs/codes.md", size=12, row_h=0.7, mono_cols=(0,))
    ddl = (ROOT / "sql" / "schema.sql").read_text(encoding="utf-8")
    start = ddl.index("-- ⑤ job_posting")
    d.code("핵심 DDL — job_posting", ddl[start : ddl.index("-- ⑥")].strip(), lang="sql", path="sql/schema.sql", size=10.5, caption="dedup_key UNIQUE 가 '사이트가 달라도 같은 공고는 1행' 을 DB 차원에서 보장")
    d.table("데이터 현황 (실수집 기준)", ["테이블", "행 수"], [[n, str(conn.execute(f"SELECT COUNT(*) FROM {n}").fetchone()[0])] for n in ERD_TABLES], [5.0, 3.0], path="data/jobradar.db", size=13, row_h=0.45, per_slide=9, mono_cols=(0, 1))
    return d.save(OUT)


# =========================================================================== #
# 08. 순서도 + 채용공고 수집 결과
# =========================================================================== #
def build_flowchart() -> Path:
    d = Deck("08_순서도_채용공고.pptx")
    d.cover("JobRadar", "순서도 & 채용공고 수집 결과", "docs/08_flowchart_postings", META + [f"수집 결과: {STAT}"])
    d.toc([("01", "순서도 ① 수집 파이프라인"), ("02", "순서도 ② 수집기 장애 격리"), ("03", "순서도 ③ 중복 공고 판별"), ("04", "수집 요약 통계"), ("05", "사이트 × 키워드별 채용공고 목록 (18개 표)")])
    d.image("순서도 ① 수집 파이프라인", IMG / "flow_system.png", "초록=시작/종료 · 파랑=처리 · 노랑=판단 · 주황=DB · 빨강=오류 · 보라=입출력", "docs/images")
    d.image("순서도 ② 수집기 장애 격리", IMG / "flow_collect.png", "403·429 같은 차단 응답은 우회하지 않고 error 로 기록 → 다른 사이트는 계속 수집", "docs/images")
    d.image("순서도 ③ 중복 공고 판별", IMG / "flow_dedup.png", "같은 공고라도 사이트·키워드별 발견 이력(posting_hit)은 모두 보존", "docs/images")
    d.two_col_image("수집 요약 통계", IMG / "chart_sites.png", IMG / "chart_family.png", STAT + f"  ·  다중 사이트 동시 발견 공고 {N_MULTI}건")
    d.section("사이트 × 키워드별 채용공고", f"수집일 2026-11-27 · 6개 사이트 × 3개 키워드 · 원본 {N_RAW}건")
    for code, name in SITES:
        for kw in KEYWORDS:
            rows = [[p["company"], p["title"][:46], p["location"] or "-", p["career_text"] or "-", p["deadline"] or "-"] for p in postings if p["source"] == code and p["keyword"] == kw]
            d.table(f"{name} · '{kw}' 검색 결과 ({len(rows)}건)", ["기업", "공고 제목", "근무지", "경력", "마감"], rows, [2.6, 5.4, 1.7, 1.3, 1.3], path=f"data/collected_postings.json#{code}",
                    size=10, row_h=0.46, per_slide=10, note="※ 잡플래닛/고용24는 브라우저 수집 스냅샷 · 근무지·경력은 사이트 제공 항목에 한함")
    return d.save(OUT)


# =========================================================================== #
# 05. 포트폴리오
# =========================================================================== #
def build_portfolio() -> Path:
    d = Deck("05_포트폴리오.pptx")
    d.cover("JobRadar", "프로젝트 포트폴리오", "docs/05_portfolio", META)
    d.cards("Project Summary", [
        ("프로젝트", "JobRadar — 개발자 채용공고 통합 수집·분석 플랫폼"),
        ("기간 / 인원", "2026-11 ~ 12 · 1인\n(기획·분석·설계·개발·테스트·문서)"),
        ("한 줄 성과", f"6개 사이트 × 3키워드 자동 수집\n{N_RAW}건 → 중복 병합 → {N_UNIQ}건"),
        ("기술 스택", "Python · requests · BeautifulSoup\nSQLite · pytest · python-pptx"),
        ("품질", "단위/통합 테스트 21건 통과\n한글 주석·docstring 전 모듈 작성"),
        ("링크", "github.com/mycom0216/jobradar\n(Public, MIT)"),
    ], cols=3, path="docs/summary.md", body_size=13)
    d.bullets("My Role & Contribution", [
        ("기획", ["문제 정의, 후보 6종 비교 후 선정, 범위·리스크 정의"]),
        ("분석·설계", ["6개 사이트 구조 실사 → 수집 전략 확정, 요구사항 FR 16 / NFR 8, ERD(9 테이블) 설계"]),
        ("개발", ["Template Method 기반 수집기 6종, 정규화 엔진, 중복 병합, SQLite 저장소, CLI/분석"]),
        ("품질·문서", ["fixture 기반 테스트 21건, 순서도·ERD·간트를 코드로 생성, 문서 8종 PPTX/PDF 자동 생성"]),
    ], "docs/role.md", size=17)
    d.image("Architecture — 수집 파이프라인", IMG / "flow_system.png", None, "docs/images")
    d.cards("Problem Solving ① ~ ④", [
        ("① 봇 차단(403) — 잡플래닛", "requests 가 403. 차단 우회는 윤리·법적 문제 → 우회하지 않고 일반 브라우저 화면 수집분을 스냅샷 수집기로 연동, 공식 API 전환 계획 문서화"),
        ("② 동적 렌더링 — 고용24", "GET 결과가 빈 목록. 폼 구조를 분석해 실제 목록 POST 엔드포인트와 키워드 필드(srcKeyword)를 찾아 수집"),
        ("③ 의미 없는 CSS — 잡코리아", "Tailwind 유틸리티 클래스라 선택자 불가. data-sentry-component 속성 + 카드 텍스트 순서로 파싱"),
        ("④ 사이트 간 중복", f"같은 공고가 여러 곳에 노출. 법인표기·공백 제거 후 SHA-1 → {N_DUP}건 병합, 발견 이력은 posting_hit 으로 보존"),
    ], cols=2, path="docs/problem_solving.md", body_size=12.5)
    d.code("Code Highlight ① 장애 격리 수집 (Template Method)", src("jobradar/collectors/base.py", "BaseCollector.collect"), caption="예외를 호출자에게 던지지 않고 CollectResult.error 에 담아 → 6개 사이트 중 일부가 죽어도 나머지는 계속", path="collectors/base.py", size=12)
    d.code("Code Highlight ② 중복 병합 키", src("jobradar/models.py", "JobPosting.dedup_key"), caption="기업명+제목 정규화 → SHA-1. DB UNIQUE 제약과 결합해 '1공고 = 1행' 보장", path="models.py", size=12)
    d.code("Code Highlight ③ 마감일 파서", src("jobradar/normalizer.py", "parse_deadline"), caption="연도가 없는 '~01/05' 를 기준일 대비 가장 가까운 미래로 해석 (연말 롤오버 테스트 포함)", path="normalizer.py", size=10.5)
    d.two_col_image("Result — 수집 결과", IMG / "chart_sites.png", IMG / "chart_family.png", STAT + "  ·  AI/ML 직무가 가장 큰 비중 (인공지능개발자 키워드 효과)")
    d.code("Quality — 테스트 실행 결과", "$ python -m pytest -q\n.....................\n21 passed in 0.51s\n\n# 커버 범위\n#  normalizer : 경력/마감일/직무/스택/기업명 정규화\n#  parsers    : 사람인 · 인크루트 · 점핏 (HTML/JSON fixture)\n#  db         : 사이트 간 중복 공고 병합 (공고 1행, 이력 2행)", lang="shell", path="tests/", size=13)
    d.bullets("Retrospective & Next", [
        ("배운 점", ["수집 코드는 '깨지는 것이 정상' → 파서/수집 분리와 fixture 테스트가 유지보수의 핵심", "기술적으로 가능해도 '해도 되는가'(약관·차단 우회)를 설계 단계에서 판단해야 함"]),
        ("아쉬운 점", ["고용24·잡플래닛이 스냅샷 기반 — 공식 API/제휴 필요", "직무 분류가 규칙 기반이라 정확도 한계"]),
        ("Next", ["v0.2 공식 API 연동 · 북마크 CLI · 일일 스케줄러", "ResumeFit: 임베딩 기반 이력서-공고 매칭(AI)"]),
    ], "docs/retrospective.md", size=16)
    return d.save(OUT)


# =========================================================================== #
# 07. 발표자료
# =========================================================================== #
def build_presentation() -> Path:
    d = Deck("07_발표자료.pptx")
    d.cover("JobRadar", "개발자 채용공고, 한 번에 찾는 레이더", "docs/07_presentation", META)
    d.toc([("01", "문제 — 왜 만들었나"), ("02", "추천 프로젝트 & 선정"), ("03", "해결 방법"), ("04", "시스템 구조 · 순서도"), ("05", "데모 (CLI)"), ("06", "수집 결과"), ("07", "기술 이슈 해결"), ("08", "품질(테스트)"), ("09", "일정"), ("10", "향후 계획 · Q&A")])
    d.cards("01. 문제 — 왜 만들었나", [
        ("6개 사이트 × 3개 키워드", "= 18번의 검색\n매번 반복"), ("중복 공고", f"원본 {N_RAW}건 중 {N_DUP}건이 중복"), ("표기 제각각", "경력·마감일 형식이 달라\n조건 비교 불가")], cols=3, path="docs/01_problem.md", body_size=15)
    d.table("02. 추천 프로젝트 후보 → 선정", ["프로젝트", "설명", "선정"], [
        ["JobRadar", "채용공고 통합 수집·분석", "◎ 선정·구현"], ["ResumeFit", "이력서-공고 AI 매칭", "후속"], ["CodeNote", "코딩테스트 오답노트", "후보"],
        ["DevFolio", "GitHub 포트폴리오 자동화", "후보"], ["DocuRAG", "문서 RAG 챗봇", "후보"], ["SpendLens", "소비 패턴 분석", "후보"]],
        [2.6, 6.8, 2.9], path="docs/02_candidates.md", size=14, row_h=0.62, color_col={2: {"◎ 선정·구현": C.green, "후속": C.blue}})
    d.cards("03. 해결 방법", [
        ("수집", "사이트별 수집기(어댑터)\n동일 인터페이스"), ("정규화", "경력·마감일·직무·기술스택\n표준 값으로"), ("중복 병합", "dedup_key(SHA-1)\n1공고 = 1행"),
        ("저장·분석", "SQLite + 통계 쿼리\n마감 임박·경력 필터")], cols=4, path="docs/03_solution.md", body_size=14)
    d.image("04. 시스템 구조 — 순서도", IMG / "flow_system.png", None, "docs/images")
    d.code("05. 데모 — CLI", "$ python -m jobradar collect --limit 10\n\n수집 완료  run_id=1\n  원본 %d건  → 신규 %d건 / 중복 병합 %d건\n  [OK  ] saramin    소프트웨어개발자    10건\n  [OK  ] jobkorea   개발자             10건\n  [OK  ] work24     인공지능개발자      10건\n  ... (6개 사이트 × 3 키워드 = 18개 조합 전부 OK)\n\n$ python -m jobradar search 인공지능 --max-career 3\n$ python -m jobradar report" % (N_RAW, N_UNIQ, N_DUP), lang="shell", path="terminal", size=13)
    d.two_col_image("06. 수집 결과", IMG / "chart_sites.png", IMG / "chart_family.png", STAT)
    d.cards("07. 기술 이슈 해결", [
        ("403 봇 차단", "우회 금지 → 브라우저 스냅샷 + 공식 API 계획"), ("동적 렌더링", "POST 목록 엔드포인트 분석"),
        ("Tailwind 클래스", "data 속성 + 텍스트 순서 파싱"), ("사이트 간 중복", "정규화 후 SHA-1 해시")], cols=2, path="docs/07_issues.md", body_size=14)
    d.code("08. 품질 — 테스트", "$ python -m pytest -q\n.....................\n21 passed in 0.51s", lang="shell", path="tests/", size=16, caption="파서는 HTML fixture 로 네트워크 없이 검증 · 중복 병합은 DB 통합 테스트로 검증")
    d.image("09. 일정", IMG / "gantt.png", "12/04 기획서 초안 제출 · 12/31 최종 산출물", "docs/images")
    d.bullets("10. 향후 계획 · Q&A", ["v0.2: 고용24 공식 API · 북마크 CLI · 일일 스케줄러", "ResumeFit: 임베딩 기반 이력서-공고 AI 매칭", "배포: GitHub Actions 일일 수집 + 대시보드", "감사합니다 — Q & A"], "docs/10_next.md", size=20)
    return d.save(OUT)


if __name__ == "__main__":
    for fn in (build_planning, build_analysis, build_spec, build_schedule, build_portfolio, build_datadef, build_presentation, build_flowchart):
        print("built", fn().name)
