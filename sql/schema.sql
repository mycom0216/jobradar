-- ============================================================================
--  JobRadar 데이터베이스 스키마 (SQLite 3)
--  - 데이터정의서(docs/)의 ERD 와 1:1 로 대응한다.
--  - 모든 테이블은 'IF NOT EXISTS' 라서 여러 번 실행해도 안전하다(멱등성).
-- ============================================================================
PRAGMA foreign_keys = ON;   -- SQLite 는 기본값이 OFF 이므로 FK 제약을 켜 준다.

-- ① site : 수집 대상 채용 사이트 (사람인, 잡코리아 …)  ─ 기준정보 6행
CREATE TABLE IF NOT EXISTS site (
    site_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    code           TEXT    NOT NULL UNIQUE,            -- 'saramin' 등 영문 코드
    name           TEXT    NOT NULL,                   -- 화면 표시명 '사람인'
    base_url       TEXT    NOT NULL,
    collect_method TEXT    NOT NULL                    -- 'html' | 'api' | 'snapshot'
                   CHECK (collect_method IN ('html','api','snapshot')),
    is_active      INTEGER NOT NULL DEFAULT 1          -- 1=수집 대상, 0=일시 중지
);

-- ② search_keyword : 검색 키워드 (소프트웨어개발자 / 개발자 / 인공지능개발자)
CREATE TABLE IF NOT EXISTS search_keyword (
    keyword_id INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword    TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ③ company : 기업 (사이트마다 표기가 달라도 normalized_name 으로 하나로 묶는다)
CREATE TABLE IF NOT EXISTS company (
    company_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,                     -- 원문 표기 '(주)케이씨엠에스'
    normalized_name TEXT NOT NULL UNIQUE               -- 비교용 '케이씨엠에스'
);

-- ④ collect_run : 수집 1회 실행 이력 (언제, 몇 건, 성공/실패)
CREATE TABLE IF NOT EXISTS collect_run (
    run_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    status      TEXT NOT NULL DEFAULT 'running'
                CHECK (status IN ('running','success','partial','failed')),
    total_found INTEGER NOT NULL DEFAULT 0,            -- 수집된 원본 건수(중복 포함)
    total_new   INTEGER NOT NULL DEFAULT 0             -- 신규 저장 건수
);

-- ⑤ job_posting : 채용공고 본체 (중복 제거 후 '공고 1건 = 1행')
CREATE TABLE IF NOT EXISTS job_posting (
    posting_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    site_id         INTEGER NOT NULL REFERENCES site(site_id),       -- 최초 발견 사이트
    company_id      INTEGER NOT NULL REFERENCES company(company_id),
    external_id     TEXT    NOT NULL DEFAULT '',                     -- 사이트 내부 공고 ID
    title           TEXT    NOT NULL,
    location        TEXT    NOT NULL DEFAULT '',
    career_text     TEXT    NOT NULL DEFAULT '',                     -- '경력 3년↑' 원문
    career_min      INTEGER,                                         -- 최소 연차(0=신입/무관, NULL=불명)
    education       TEXT    NOT NULL DEFAULT '',
    employment_type TEXT    NOT NULL DEFAULT '',
    salary_text     TEXT    NOT NULL DEFAULT '',
    job_family      TEXT    NOT NULL DEFAULT '',                     -- 'AI/ML', '백엔드' …
    deadline        TEXT,                                            -- 'YYYY-MM-DD', NULL=상시/불명
    source_url      TEXT    NOT NULL,
    dedup_key       TEXT    NOT NULL UNIQUE,                         -- 중복 판별 해시(SHA-1)
    first_seen_at   TEXT    NOT NULL,
    last_seen_at    TEXT    NOT NULL,
    is_active       INTEGER NOT NULL DEFAULT 1                       -- 마감/삭제되면 0
);
CREATE INDEX IF NOT EXISTS ix_posting_deadline ON job_posting(deadline);
CREATE INDEX IF NOT EXISTS ix_posting_family   ON job_posting(job_family);
CREATE INDEX IF NOT EXISTS ix_posting_company  ON job_posting(company_id);

-- ⑥ posting_hit : '어느 실행에서 / 어느 키워드로 / 몇 번째에 / 어떤 사이트에서' 발견됐는가
--    (같은 공고가 여러 사이트·키워드에서 중복 발견되는 정보를 잃지 않기 위한 N:M 연결 테이블)
CREATE TABLE IF NOT EXISTS posting_hit (
    hit_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id     INTEGER NOT NULL REFERENCES collect_run(run_id),
    posting_id INTEGER NOT NULL REFERENCES job_posting(posting_id),
    site_id    INTEGER NOT NULL REFERENCES site(site_id),
    keyword_id INTEGER NOT NULL REFERENCES search_keyword(keyword_id),
    rank_no    INTEGER NOT NULL,                                     -- 검색 결과 내 순위(1부터)
    url        TEXT    NOT NULL,                                     -- 해당 사이트에서의 URL
    UNIQUE (run_id, posting_id, site_id, keyword_id)
);

-- ⑦ tech_stack : 기술 스택 사전  /  ⑧ posting_tech : 공고 ↔ 기술 (N:M)
CREATE TABLE IF NOT EXISTS tech_stack (
    tech_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS posting_tech (
    posting_id INTEGER NOT NULL REFERENCES job_posting(posting_id) ON DELETE CASCADE,
    tech_id    INTEGER NOT NULL REFERENCES tech_stack(tech_id),
    PRIMARY KEY (posting_id, tech_id)                                -- 복합 PK 로 중복 방지
);

-- ⑨ bookmark : 사용자가 '관심 공고' 로 저장한 목록 + 메모
CREATE TABLE IF NOT EXISTS bookmark (
    bookmark_id INTEGER PRIMARY KEY AUTOINCREMENT,
    posting_id  INTEGER NOT NULL UNIQUE REFERENCES job_posting(posting_id) ON DELETE CASCADE,
    memo        TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'interested'
                CHECK (status IN ('interested','applied','interview','rejected','offer')),
    created_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ── 기준정보 초기 데이터 (INSERT OR IGNORE → 재실행해도 중복 없음) ────────────
INSERT OR IGNORE INTO site(code,name,base_url,collect_method) VALUES
 ('saramin',  '사람인',   'https://www.saramin.co.kr',  'html'),
 ('jobkorea', '잡코리아', 'https://www.jobkorea.co.kr', 'html'),
 ('work24',   '고용24',   'https://www.work24.go.kr',   'snapshot'),
 ('jobplanet','잡플래닛', 'https://www.jobplanet.co.kr','snapshot'),
 ('jumpit',   '점핏',     'https://jumpit.saramin.co.kr','api'),
 ('incruit',  '인크루트', 'https://www.incruit.com',    'html');
INSERT OR IGNORE INTO search_keyword(keyword) VALUES ('소프트웨어개발자'),('개발자'),('인공지능개발자');
