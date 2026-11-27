"""파서(HTML/JSON → JobPosting) 와 DB 저장(중복 병합) 통합 테스트.

실제 사이트 화면을 축약한 **고정 HTML 조각(fixture)** 을 사용하므로
네트워크가 없어도, 사이트가 개편돼도 이 테스트는 항상 같은 결과를 낸다.
"""
import json

from jobradar import db
from jobradar.collectors.incruit import IncruitCollector
from jobradar.collectors.jumpit import JumpitCollector
from jobradar.collectors.saramin import SaraminCollector
from jobradar.models import JobPosting

SARAMIN_HTML = """
<div class="item_recruit" value="555">
  <h2 class="job_tit"><a title="Python 백엔드 개발자" href="/zf_user/jobs/relay/view?rec_idx=555"></a></h2>
  <div class="area_corp"><strong class="corp_name"><a>(주)테스트</a></strong></div>
  <div class="job_condition"><span>서울 강남구</span><span>경력 3년↑</span><span>대졸↑</span><span>정규직</span></div>
  <div class="job_sector"><a>Python</a><a>Django</a></div>
  <div class="job_date"><span class="date">~ 12/05(토)</span></div>
</div>"""

INCRUIT_HTML = """
<ul class="c_row" jobno="777"><li class="c_col">
  <div class="cell_first"><div class="cl_top"><a class="cpname">인크회사</a></div></div>
  <div class="cell_mid"><div class="cl_top"><a href="https://job.incruit.com/x?job=777">웹 <span class="highlight">개발자</span></a></div>
    <div class="cl_md"><span>서울</span><span>신입</span><span>대졸</span><span>정규직</span></div>
    <div class="cl_btm"><span>Java</span></div></div>
  <div class="cell_last"><div class="cl_btm"><span>~12.02 (수)</span></div></div>
</li></ul>"""

JUMPIT_JSON = json.dumps({"result": {"positions": [{
    "id": 1, "title": "S/W <span>개발자</span>", "companyName": "점핏회사",
    "techStacks": ["Java", "SW"], "minCareer": 0, "maxCareer": 0,
    "locations": ["서울 강남구"], "closedAt": "2026-12-26T23:59:59", "alwaysOpen": False}]}})


def test_saramin_parser():
    p = SaraminCollector().parse(SARAMIN_HTML, "개발자")[0]
    assert (p.company, p.career_min, p.education, p.employment_type) == ("(주)테스트", 3, "대졸↑", "정규직")
    assert p.url.startswith("https://www.saramin.co.kr/")  # 상대경로 → 절대경로
    assert "Python" in p.tech_stack and p.deadline.month == 12


def test_incruit_parser_strips_highlight_tags():
    p = IncruitCollector().parse(INCRUIT_HTML, "개발자")[0]
    assert p.title == "웹 개발자" and p.career_min == 0 and p.external_id == "777"


def test_jumpit_parser_drops_generic_tags():
    p = JumpitCollector().parse(JUMPIT_JSON, "개발자")[0]
    assert p.title == "S/W 개발자" and p.tech_stack == ["Java"]  # 'SW' 라벨 제거


def test_same_posting_on_two_sites_is_merged(tmp_path):
    """같은 공고가 2개 사이트에서 발견되면 job_posting 은 1행, posting_hit 은 2행."""
    conn = db.connect(tmp_path / "t.db")
    run_id = db.start_run(conn)
    a = JobPosting("jobkorea", "개발자", "[A사] 백엔드 개발자", "(주)에이", "http://a/1")
    b = JobPosting("saramin", "개발자", "[A사] 백엔드  개발자", "에이 주식회사", "http://b/1")  # 표기만 다름
    assert a.dedup_key == b.dedup_key
    with db.transaction(conn):
        assert db.save_posting(conn, run_id, a, 1) is True  # 신규
        assert db.save_posting(conn, run_id, b, 3) is False  # 중복 병합
    assert conn.execute("SELECT COUNT(*) FROM job_posting").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM posting_hit").fetchone()[0] == 2
