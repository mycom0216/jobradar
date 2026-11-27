"""
docs/build/pptx_lib.py
======================

python-pptx 위에 얹은 **'개발자 터미널 감성' 슬라이드 빌더**.

    deck = Deck("01_기획서_초안.pptx")
    deck.cover("JobRadar", "기획서 초안", tag="docs/01_planning")
    deck.bullets("프로젝트 개요", ["항목 1", "항목 2"])
    deck.code("핵심 코드", source_text, lang="python")
    deck.save(out_dir)

디자인 규칙
    * 16:9 (13.333 x 7.5 in), GitHub Dark 팔레트 (theme.C)
    * 상단: macOS 창 모양 점 3개 + 가상의 파일 경로 / 하단: 쪽번호
    * 제목 앞에 마크다운 `##` 를 초록색 고정폭 글꼴로 붙여 '코드 에디터' 느낌을 준다.
"""
from __future__ import annotations

import re
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

from theme import C, rgb

SANS = "Malgun Gothic"  # 본문(한글) 글꼴
MONO = "Consolas"  # 코드/태그 글꼴
W, H = 13.333, 7.5


def _color(hex_color: str) -> RGBColor:
    return RGBColor(*rgb(hex_color))


# --------------------------------------------------------------------------- #
# 아주 단순한 구문 강조기 (Python / SQL / 쉘 공통)
# --------------------------------------------------------------------------- #
_KEYWORDS = (
    "def class return import from as if elif else for in while try except finally with raise yield lambda "
    "not and or is None True False self pass break continue "
    "SELECT FROM WHERE JOIN ON GROUP BY ORDER LIMIT INSERT INTO VALUES UPDATE SET CREATE TABLE INDEX "
    "PRIMARY KEY REFERENCES NOT NULL DEFAULT UNIQUE CHECK IF EXISTS AUTOINCREMENT INTEGER TEXT PRAGMA OR IGNORE"
).split()
_TOKEN_RE = re.compile(
    r"(?P<comment>#.*|--.*)|(?P<string>\"\"\".*?\"\"\"|'[^'\n]*'|\"[^\"\n]*\")|(?P<number>\b\d+\b)|(?P<word>[A-Za-z_]\w*)",
    re.S,
)


def _highlight(line: str):
    """한 줄을 (텍스트, 색상) 조각들로 쪼갠다."""
    out, pos = [], 0
    for m in _TOKEN_RE.finditer(line):
        if m.start() > pos:
            out.append((line[pos : m.start()], C.text))
        kind, tok = m.lastgroup, m.group()
        if kind == "comment":
            col = C.muted
        elif kind == "string":
            col = "#a5d6ff"
        elif kind == "number":
            col = C.orange
        else:
            col = C.red if tok in _KEYWORDS else (C.purple if tok[:1].isupper() and tok.isidentifier() and not tok.isupper() else C.text)
        out.append((tok, col))
        pos = m.end()
    if pos < len(line):
        out.append((line[pos:], C.text))
    return out


class Deck:
    """슬라이드 묶음 1개(= PPTX 파일 1개)."""

    def __init__(self, filename: str, project: str = "JobRadar") -> None:
        self.filename = filename
        self.project = project
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(W), Inches(H)
        self.blank = self.prs.slide_layouts[6]  # 완전 빈 레이아웃

    # ------------------------------------------------------------------ #
    # 저수준 도형 헬퍼
    # ------------------------------------------------------------------ #
    def _new_slide(self):
        s = self.prs.slides.add_slide(self.blank)
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = _color(C.bg)
        return s

    def _rect(self, s, x, y, w, h, fill=C.panel, line=C.border, rounded=True, lw=1.0):
        shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        if rounded:
            shp.adjustments[0] = 0.04
        shp.fill.solid()
        shp.fill.fore_color.rgb = _color(fill)
        if line:
            shp.line.color.rgb = _color(line)
            shp.line.width = Pt(lw)
        else:
            shp.line.fill.background()
        shp.shadow.inherit = False
        return shp

    def _text(self, s, x, y, w, h, runs, size=14, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, font=SANS, bold=False, spacing=1.15):
        """runs: 문자열 또는 [(문자열, 색, 글꼴?, 굵게?)] 의 리스트 / 여러 문단은 '\\n' 이 아닌 리스트의 리스트로."""
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        tf.margin_left = tf.margin_right = Inches(0.05)
        tf.margin_top = tf.margin_bottom = Inches(0.03)
        paras = runs if (runs and isinstance(runs[0], list)) else [runs]
        if isinstance(runs, str):
            paras = [[(runs, C.text)]]
        for i, para in enumerate(paras):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            p.line_spacing = spacing
            for r in para:
                txt, col, *rest = r if isinstance(r, tuple) else (r, C.text)
                run = p.add_run()
                run.text = txt
                run.font.size = Pt(size)
                run.font.name = rest[0] if rest and rest[0] else font
                run.font.bold = rest[1] if len(rest) > 1 else bold
                run.font.color.rgb = _color(col)
        return tb

    def _chrome(self, s, title: str, path_hint: str):
        """모든 내용 슬라이드 공통: 윈도 점, 경로, 제목."""
        for i, col in enumerate((C.red, C.yellow, C.green)):
            d = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.45 + i * 0.27), Inches(0.28), Inches(0.16), Inches(0.16))
            d.fill.solid()
            d.fill.fore_color.rgb = _color(col)
            d.line.fill.background()
        self._text(s, 1.4, 0.2, 8, 0.32, [(f"~/{self.project.lower()}/{path_hint}", C.muted, MONO)], size=10.5)
        self._text(s, W - 3.6, 0.2, 3.2, 0.32, [(f"{self.project} · v0.1", C.muted, MONO)], size=10.5, align=PP_ALIGN.RIGHT)
        ln = s.shapes.add_connector(1, Inches(0.4), Inches(0.62), Inches(W - 0.4), Inches(0.62))
        ln.line.color.rgb = _color(C.border)
        ln.line.width = Pt(0.75)
        self._text(s, 0.45, 0.72, 12.4, 0.7, [("## ", C.green, MONO, True), (title, C.text, SANS, True)], size=26)

    # ------------------------------------------------------------------ #
    # 슬라이드 유형
    # ------------------------------------------------------------------ #
    def cover(self, title: str, subtitle: str, tag: str, meta: list[str] | None = None):
        s = self._new_slide()
        self._rect(s, 0.9, 1.5, 11.5, 4.6, fill=C.panel, line=C.border)
        for i, col in enumerate((C.red, C.yellow, C.green)):  # 윈도 점
            d = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(1.2 + i * 0.3), Inches(1.75), Inches(0.18), Inches(0.18))
            d.fill.solid()
            d.fill.fore_color.rgb = _color(col)
            d.line.fill.background()
        self._text(s, 2.3, 1.68, 8, 0.3, [(f"$ cat {tag}.md", C.muted, MONO)], size=12)
        self._text(s, 1.2, 2.4, 11, 1.1, [("> ", C.green, MONO, True), (title, C.blue, SANS, True)], size=48)
        self._text(s, 1.2, 3.55, 11, 0.8, [(subtitle, C.text, SANS, True)], size=26)
        lines = meta or []
        self._text(s, 1.25, 4.6, 11, 1.4, [[(f"// {m}", C.muted, MONO)] for m in lines], size=13, spacing=1.3)
        self._text(s, 0.9, 6.5, 11.5, 0.4, [("Soft-ware Developer · AI Developer 채용공고 통합 수집·분석 플랫폼", C.muted, MONO)], size=11, align=PP_ALIGN.CENTER)
        return s

    def section(self, title: str, subtitle: str = ""):
        s = self._new_slide()
        self._text(s, 1.0, 2.7, 11.3, 1.0, [("// ", C.green, MONO, True), (title, C.text, SANS, True)], size=40)
        if subtitle:
            self._text(s, 1.0, 3.8, 11.3, 0.8, [(subtitle, C.muted, SANS)], size=18)
        return s

    def toc(self, items: list[tuple[str, str]], title="목차 (Table of Contents)"):
        """items: [(번호, 제목)]"""
        s = self._new_slide()
        self._chrome(s, title, "docs/TOC.md")
        half = (len(items) + 1) // 2
        for col, chunk in enumerate((items[:half], items[half:])):
            for i, (no, name) in enumerate(chunk):
                y = 1.75 + i * 0.62
                self._rect(s, 0.6 + col * 6.2, y, 5.9, 0.52, fill=C.panel)
                self._text(s, 0.75 + col * 6.2, y + 0.04, 0.8, 0.44, [(no, C.green, MONO, True)], size=16, anchor=MSO_ANCHOR.MIDDLE)
                self._text(s, 1.5 + col * 6.2, y + 0.04, 5.0, 0.44, [(name, C.text)], size=16, anchor=MSO_ANCHOR.MIDDLE)
        return s

    def bullets(self, title: str, items: list, path="docs/notes.md", size=18, sub: str | None = None):
        """items: 문자열 또는 (문자열, [하위 항목…])."""
        s = self._new_slide()
        self._chrome(s, title, path)
        y0 = 1.65
        if sub:
            self._text(s, 0.5, 1.4, 12.3, 0.4, [(sub, C.muted, SANS)], size=13)
            y0 = 1.95
        paras = []
        for it in items:
            head, children = (it, []) if isinstance(it, str) else it
            paras.append([("▸ ", C.blue, MONO, True), (head, C.text)])
            for ch in children:
                paras.append([("      · ", C.muted, MONO), (ch, C.muted)])
        self._text(s, 0.6, y0, 12.1, 5.3, paras, size=size, spacing=1.35)
        return s

    def cards(self, title: str, cards: list[tuple[str, str]], cols=3, path="docs/overview.md", accent=None, body_size=13):
        s = self._new_slide()
        self._chrome(s, title, path)
        rows = (len(cards) + cols - 1) // cols
        cw, gap = (12.3 - gap_total(cols)) / cols, 0.2
        ch = min(3.4, (5.2 - gap * (rows - 1)) / rows)
        palette = accent or [C.blue, C.green, C.purple, C.orange, C.yellow, C.red]
        for i, (head, body) in enumerate(cards):
            r, c = divmod(i, cols)
            x, y = 0.5 + c * (cw + gap), 1.7 + r * (ch + gap)
            self._rect(s, x, y, cw, ch)
            bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y + 0.1), Inches(0.07), Inches(ch - 0.2))
            bar.fill.solid()
            bar.fill.fore_color.rgb = _color(palette[i % len(palette)])
            bar.line.fill.background()
            self._text(s, x + 0.2, y + 0.08, cw - 0.3, 0.45, [(head, palette[i % len(palette)], SANS, True)], size=15.5)
            self._text(s, x + 0.2, y + 0.58, cw - 0.3, ch - 0.65, body, size=body_size, spacing=1.25)
        return s

    def table(self, title: str, headers: list[str], rows: list[list[str]], widths: list[float], path="docs/table.md", size=11.5, per_slide=9, row_h=0.5, mono_cols=(), color_col: dict | None = None, note: str | None = None):
        """긴 표는 per_slide 행 단위로 자동 분할한다. widths 의 합은 12.3 이 되게."""
        pages = [rows[i : i + per_slide] for i in range(0, len(rows), per_slide)] or [[]]
        for pi, chunk in enumerate(pages):
            s = self._new_slide()
            suffix = f"  ({pi + 1}/{len(pages)})" if len(pages) > 1 else ""
            self._chrome(s, title + suffix, path)
            top = 1.55
            shape = s.shapes.add_table(len(chunk) + 1, len(headers), Inches(0.5), Inches(top), Inches(sum(widths)), Inches(row_h * (len(chunk) + 1)))
            tbl = shape.table
            tblPr = shape._element.graphic.graphicData.tbl.tblPr
            tblPr.set("bandRow", "0")
            tblPr.set("firstRow", "0")
            for j, wd in enumerate(widths):
                tbl.columns[j].width = Inches(wd)
            for r in range(len(chunk) + 1):
                tbl.rows[r].height = Inches(row_h)
                for cidx in range(len(headers)):
                    cell = tbl.cell(r, cidx)
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = _color("#1f6feb" if r == 0 else (C.panel if r % 2 else C.panel2))
                    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                    cell.margin_left = cell.margin_right = Inches(0.08)
                    cell.margin_top = cell.margin_bottom = Inches(0.02)
                    tf = cell.text_frame
                    tf.word_wrap = True
                    txt = headers[cidx] if r == 0 else str(chunk[r - 1][cidx])
                    p = tf.paragraphs[0]
                    run = p.add_run()
                    run.text = txt
                    run.font.size = Pt(size)
                    run.font.bold = r == 0
                    run.font.name = MONO if (cidx in mono_cols and r > 0) else SANS
                    col = "#ffffff" if r == 0 else C.text
                    if r > 0 and color_col and cidx in color_col:
                        col = color_col[cidx].get(txt, col)
                    run.font.color.rgb = _color(col)
            if note:
                self._text(s, 0.5, 6.72, 12.3, 0.3, [(note, C.muted, MONO)], size=10)
        return self

    def code(self, title: str, source: str, lang="python", caption: str | None = None, path="src/code.py", size=11):
        """코드 패널. 40줄 넘으면 자동으로 다음 슬라이드에 이어서 출력."""
        lines = source.rstrip("\n").split("\n")
        per = int((4.0 if caption else 4.4) / (size * 1.3 / 72))  # 패널 높이에 들어가는 줄 수
        chunks = [lines[i : i + per] for i in range(0, len(lines), per)]
        for ci, chunk in enumerate(chunks):
            s = self._new_slide()
            self._chrome(s, title + (f"  ({ci + 1}/{len(chunks)})" if len(chunks) > 1 else ""), path)
            top = 1.55
            self._rect(s, 0.5, top, 12.3, 5.1 if caption else 5.55, fill="#0b0f14", line=C.border)
            self._text(s, 0.62, top + 0.05, 5, 0.28, [(f" {lang} ", C.muted, MONO)], size=10)
            paras = []
            for ln in chunk:
                paras.append(_highlight(ln.replace("\t", "    ")) or [("", C.text)])
            paras = [[(t if t else " ", col, MONO) for t, col in para] or [(" ", C.text, MONO)] for para in paras]
            self._text(s, 0.65, top + 0.35, 12.0, 4.7, paras, size=size, font=MONO, spacing=1.08)
            if caption:
                self._text(s, 0.5, 6.7, 12.3, 0.5, [("// ", C.green, MONO, True), (caption, C.muted)], size=12.5)
        return self

    def image(self, title: str, img: Path, caption: str | None = None, path="docs/images"):
        from PIL import Image

        s = self._new_slide()
        self._chrome(s, title, f"{path}/{Path(img).name}")
        iw, ih = Image.open(img).size
        maxw, maxh = 12.3, 5.2 if caption else 5.6
        scale = min(maxw / iw, maxh / ih)
        w, h = iw * scale, ih * scale
        s.shapes.add_picture(str(img), Inches((W - w) / 2), Inches(1.5), Inches(w), Inches(h))
        if caption:
            self._text(s, 0.5, 6.85, 12.3, 0.45, [("// ", C.green, MONO, True), (caption, C.muted)], size=12)
        return s

    def two_col_image(self, title: str, left_img: Path, right_img: Path, caption: str | None = None):
        from PIL import Image

        s = self._new_slide()
        self._chrome(s, title, "docs/images/charts")
        for k, img in enumerate((left_img, right_img)):
            iw, ih = Image.open(img).size
            scale = min(6.0 / iw, 4.4 / ih)
            s.shapes.add_picture(str(img), Inches(0.5 + k * 6.2), Inches(1.7), Inches(iw * scale), Inches(ih * scale))
        if caption:
            self._text(s, 0.5, 6.4, 12.3, 0.8, [("// ", C.green, MONO, True), (caption, C.muted)], size=13)
        return s

    # ------------------------------------------------------------------ #
    def save(self, out_dir: Path) -> Path:
        """쪽번호 푸터를 일괄 추가한 뒤 저장한다."""
        total = len(self.prs.slides)
        for i, s in enumerate(self.prs.slides, start=1):
            if i == 1:
                continue  # 표지는 푸터 없음
            self._text(s, W - 2.2, H - 0.42, 1.8, 0.3, [(f"{i:02d} / {total:02d}", C.muted, MONO)], size=10, align=PP_ALIGN.RIGHT)
            self._text(s, 0.45, H - 0.42, 6, 0.3, [("// built with python-pptx · 2026-11-27", C.border, MONO)], size=9.5)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / self.filename
        self.prs.save(path)
        return path


def gap_total(cols: int, gap: float = 0.2) -> float:
    """카드 사이 간격 총합."""
    return gap * (cols - 1)
