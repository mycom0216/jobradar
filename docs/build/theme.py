"""
docs/build/theme.py
===================

문서(이미지 · PPTX)가 공유하는 **디자인 토큰**. 색상은 GitHub Dark 팔레트를 따른다.
한 곳에서만 정의하므로 테마를 바꾸고 싶으면 이 파일만 수정하면 된다.
"""


class C:
    bg = "#0d1117"      # 슬라이드/이미지 배경
    panel = "#161b22"   # 카드·코드 패널
    panel2 = "#1c2230"  # 표 줄무늬
    border = "#30363d"  # 테두리
    text = "#e6edf3"    # 본문 글자
    muted = "#8b949e"   # 보조 글자
    blue = "#58a6ff"
    green = "#3fb950"
    yellow = "#d29922"
    orange = "#f0883e"
    red = "#f85149"
    purple = "#bc8cff"


def rgb(hex_color: str) -> tuple[int, int, int]:
    """'#58a6ff' → (88, 166, 255)  (python-pptx RGBColor 변환용)"""
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
