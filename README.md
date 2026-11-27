# 📡 JobRadar

> **개발자 채용공고 통합 수집·분석 플랫폼**
> 사람인 · 잡코리아 · 고용24 · 잡플래닛 · 점핏 · 인크루트에서
> `소프트웨어개발자` / `개발자` / `인공지능개발자` 로 검색되는 공고를 한 번에 모아
> **정규화 → 중복 제거 → SQLite 저장 → 통계/검색** 까지 처리합니다.

![python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![tests](https://img.shields.io/badge/tests-21%20passed-3fb950)
![db](https://img.shields.io/badge/db-SQLite-003B57?logo=sqlite&logoColor=white)
![license](https://img.shields.io/badge/license-MIT-blue)

## ✨ 주요 기능

| 기능 | 설명 |
|---|---|
| 멀티 사이트 수집 | 사이트별 어댑터(`collectors/`)로 6개 사이트를 동일 인터페이스로 수집 |
| 정규화 | `경력 3년↑`→`3`, `~11/30(월)`→날짜, 직무 분류, 기술 스택 추출 (`normalizer.py`) |
| 중복 병합 | 기업명+제목 SHA-1(`dedup_key`)로 사이트 간 같은 공고를 1건으로 병합 |
| 장애 격리 | 한 사이트가 403/구조 변경으로 실패해도 나머지는 계속 수집 |
| 분석 CLI | 사이트·직무·경력·기술 스택 통계, 7일 내 마감 공고, 조건 검색 |

## 🚀 빠른 시작

```powershell
pip install -r requirements.txt
python -m jobradar collect --limit 10          # 6개 사이트 × 3개 키워드 수집
python -m jobradar report                      # 통계 리포트
python -m jobradar search 인공지능 --max-career 3
python -m pytest -q                            # 단위/통합 테스트 21건
```

### 실행 결과 (2026-11-27 실수집)

```text
수집 완료  run_id=1
  원본 175건  → 신규 115건 / 중복 병합 60건
  [OK  ] saramin    소프트웨어개발자    10건
  ... (6개 사이트 × 3 키워드 = 18개 조합 전부 OK)
```

## 🏗 구조

```text
jobradar/
├─ jobradar/                # 애플리케이션 패키지 (모든 모듈에 상세 한글 주석)
│  ├─ models.py             # JobPosting · CollectResult (표준 모델, dedup_key)
│  ├─ normalizer.py         # 경력/마감일/직무/기술스택 정규화 (순수 함수)
│  ├─ collectors/           # base(추상) · saramin · jobkorea · incruit · jumpit · snapshot
│  ├─ db.py · pipeline.py   # SQLite 저장소 / 전체 흐름 오케스트레이션
│  ├─ analytics.py · cli.py # 분석 쿼리 / 명령줄
├─ sql/schema.sql           # DDL (테이블 9개)
├─ tests/                   # pytest (HTML/JSON fixture 기반)
├─ data/                    # collected_postings.json(수집 원본), snapshots/(고용24·잡플래닛)
└─ docs/                    # 제출 문서 (PPTX + PDF) · 이미지 · 빌드 스크립트
```

### 수집 방식

| 사이트 | 방식 | 비고 |
|---|---|---|
| 사람인 · 잡코리아 · 인크루트 | HTML 파싱 | 서버 렌더링 HTML |
| 점핏 | 공개 JSON API | 가장 안정적 |
| 고용24 | 스냅샷 | 목록이 JS/POST 동적 렌더링 → 공식 API 연동 예정 |
| 잡플래닛 | 스냅샷 | `requests` 는 403 봇 차단 → **차단을 우회하지 않고** 브라우저 화면 수집분 사용 |

> ⚠️ **수집 윤리**: 공개된 검색 결과 목록(메타데이터)만 읽고, 요청 간 1.5초 지연, 로그인·캡차·차단 우회는 하지 않습니다. 원문은 링크로만 제공하며 이용약관을 준수하세요.

## 📄 제출 문서 (`docs/`)

모든 문서는 **PPTX 와 PDF** 두 형식으로 제공합니다. (`docs/pptx/`, `docs/pdf/`)

| # | 문서 | 내용 |
|---|---|---|
| 01 | 기획서 초안 | 배경·추천 프로젝트 6종 비교·범위·기능·리스크 (제출 기한 2026-12-04) |
| 02 | 요구사항 분석서 | 개요·목차·이해관계자·사이트 분석·FR/NFR 도출·유스케이스 |
| 03 | 요구사항 명세서 | FR 16 / NFR 8, 검수 기준, 추적 매트릭스 |
| 04 | 개발 일정표 | WBS · 간트차트 · 마일스톤 · 주차 계획 |
| 05 | 포트폴리오 | 역할·문제 해결·코드 하이라이트·회고 |
| 06 | 데이터 정의서 | **ERD 이미지** · 테이블/컬럼/코드값 정의 |
| 07 | 발표자료 | 문제→해결→데모→결과 |
| 08 | 순서도 · 채용공고 | 순서도 3종 + 6개 사이트 × 3 키워드 수집 공고 목록 |

문서 재생성:

```powershell
python docs/build/diagrams.py        # ERD · 순서도 · 간트 · 차트 PNG
python docs/build/build_docs.py      # PPTX 8종
powershell -ExecutionPolicy Bypass -File docs/build/export_pdf.ps1   # PDF (PowerPoint 필요)
```

## 🗺 로드맵

- [ ] v0.2 고용24 공식 오픈 API · 북마크 CLI · 일일 스케줄러
- [ ] ResumeFit: 임베딩 기반 이력서–공고 AI 매칭

## License

MIT
