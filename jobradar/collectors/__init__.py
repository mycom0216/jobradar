"""수집기 레지스트리.

새 사이트를 추가하려면
    1) ``BaseCollector`` 를 상속한 클래스를 만들고 (fetch / parse 구현)
    2) 아래 :func:`build_collectors` 딕셔너리에 한 줄만 추가하면 된다.
    → 파이프라인·DB·분석 코드는 수정할 필요가 없다 (개방-폐쇄 원칙, OCP).
"""
from .base import BaseCollector
from .incruit import IncruitCollector
from .jobkorea import JobKoreaCollector
from .jumpit import JumpitCollector
from .saramin import SaraminCollector
from .snapshot import SnapshotCollector


def build_collectors() -> dict[str, BaseCollector]:
    """사이트 코드 → 수집기 인스턴스 매핑을 만든다."""
    return {
        "saramin": SaraminCollector(),
        "jobkorea": JobKoreaCollector(),
        "incruit": IncruitCollector(),
        "jumpit": JumpitCollector(),
        "work24": SnapshotCollector("work24"),  # 동적 렌더링 → 스냅샷
        "jobplanet": SnapshotCollector("jobplanet"),  # 봇 차단(403) → 스냅샷
    }


__all__ = ["BaseCollector", "build_collectors"]
