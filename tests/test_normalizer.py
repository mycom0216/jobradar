"""normalizer 단위 테스트 — 네트워크 없이 순수 함수만 검증한다."""
from datetime import date

import pytest

from jobradar.normalizer import (
    classify_job_family,
    clean_text,
    extract_tech_stack,
    normalize_company,
    parse_career_min,
    parse_deadline,
)


def test_clean_text_removes_tags_and_spaces():
    assert clean_text("S/W <span>개발자</span>   채용[과장]") == "S/W 개발자 채용[과장]"
    assert clean_text(None) == ""


@pytest.mark.parametrize(
    "text, expected",
    [
        ("경력 3년↑", 3),
        ("경력 3~10년", 3),  # 범위는 '최소' 연차
        ("신입/경력", 0),
        ("경력무관", 0),
        ("경력", None),  # 연차 정보 없음 → 판단 불가
        ("", None),
    ],
)
def test_parse_career_min(text, expected):
    assert parse_career_min(text) == expected


TODAY = date(2026, 11, 27)  # 테스트 기준일을 고정해 날짜 의존성 제거


@pytest.mark.parametrize(
    "text, expected",
    [
        ("~ 11/30(월)", date(2026, 11, 30)),
        ("~12.02 (수)", date(2026, 12, 2)),
        ("2026-12-26T23:59:59", date(2026, 12, 26)),
        ("~ 01/05(화)", date(2027, 1, 5)),  # 연도 롤오버: 11월에 보이는 1월 → 내년
        ("2099-12-31", None),  # 상시 채용 표기
        ("상시채용", None),
        ("~ 02/30", None),  # 존재하지 않는 날짜 → 예외 없이 None
    ],
)
def test_parse_deadline(text, expected):
    assert parse_deadline(text, today=TODAY) == expected


def test_classify_job_family_priority():
    # 'AI' 와 '백엔드' 가 함께 있으면 우선순위가 높은 AI/ML 로 분류
    assert classify_job_family("[TBWA] AI 백엔드개발자(경력)") == "AI/ML"
    assert classify_job_family("프론트엔드 개발자 (3~5년)") == "프론트엔드"
    assert classify_job_family("총무 담당자") == "기타 개발"


def test_extract_tech_stack_keeps_order_and_dedups():
    assert extract_tech_stack("Java 백엔드 개발자", "Spring, Docker, Java") == ["Java", "Spring", "Docker"]


def test_normalize_company_unifies_corporate_markers():
    assert normalize_company("(주)케이씨엠에스") == normalize_company("케이씨엠에스") == "케이씨엠에스"
    assert normalize_company("㈜ 빅텍") == "빅텍"
