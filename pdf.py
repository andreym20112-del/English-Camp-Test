"""PDF: hojas en blanco para imprimir, respuestas de alumnos y reporte de notas."""
import io

from fpdf import FPDF
from fpdf.enums import MethodReturnValue
from PIL import Image

from core import BLANK, ROOT

PT = 0.3528  # mm por punto


def new_pdf(orientation="P"):
    pdf = FPDF(orientation=orientation, format="A4")
    pdf.add_font("Loma", "", ROOT / "assets/fonts/Loma.otf")
    pdf.add_font("Loma", "B", ROOT / "assets/fonts/Loma-Bold.otf")
    pdf.set_text_shaping(True)          # tailandés correcto
    pdf.set_auto_page_break(False)
    pdf.set_margins(8, 8, 8)
    return pdf


def pieces(pdf, word, width):
    """Parte palabras más anchas que la línea (p. ej. texto tailandés sin espacios)."""
    out, cur = [], ""
    for ch in word:
        if cur and pdf.get_string_width(cur + ch) > width:
            out.append(cur)
            cur = ""
        cur += ch
    return out + [cur]


def layout(pdf, frame, answers, width, size):
    """Devuelve líneas de elementos (texto, ancho, subrayado, es_respuesta)."""
    pdf.set_font("Loma", "", size)
    tokens, n = [], 0
    for part in BLANK.split(frame):
        if BLANK.fullmatch(part):
            answer = (answers[n] if answers and n < len(answers) else "").strip()
            n += 1
            if answer:
                for word in answer.split():
                    for p in pieces(pdf, word, width):
                        tokens.append((p, pdf.get_string_width(p), True, True))
            else:
                w = min(width, max(24, len(part) * 3.8))
                tokens.append(("", w, True, False))
        else:
            for word in part.split():
                glue = word[0] in ".,;:!?" and tokens
                tokens.append((("\b" if glue else "") + word, pdf.get_string_width(word), False, False))
    lines, line, used, space = [], [], 0, pdf.get_string_width(" ")
    for text, w, under, is_answer in tokens:
        gap = 0 if (not line or text.startswith("\b")) else space
        if line and used + gap + w > width:
            lines.append(line)
            line, used, gap = [], 0, 0
        line.append((text.lstrip("\b"), w, under, is_answer, gap))
        used += gap + w
    return lines + [line] if line else lines


def draw_frames(pdf, sub_or_cfg, cfg, x, y, width, size, answers, draw=True):
    frames = sub_or_cfg["frames"]
    lh = size * PT * 1.75
    for i, frame in enumerate(frames):
        lines = layout(pdf, frame, answers[i] if answers else None, width - 15, size)
        h = max(1, len(lines)) * lh + 2.6
        if draw:
            bg, accent = cfg["colors"][i % len(cfg["colors"])]
            pdf.set_fill_color(bg)
            pdf.set_draw_color(accent)
            pdf.set_line_width(0.3)
            pdf.rect(x, y, width, h, style="DF", round_corners=True, corner_radius=4)
            pdf.set_fill_color(accent)
            pdf.ellipse(x + 2, y + h / 2 - 3, 6, 6, style="F")
            pdf.set_text_color("#ffffff")
            pdf.set_font("Loma", "B", 10)
            pdf.set_xy(x + 2, y + h / 2 - 3)
            pdf.cell(6, 6, str(i + 1), align="C")
            for row, line in enumerate(lines):
                cx, cy = x + 11, y + 1.3 + row * lh
                for text, w, under, is_answer, gap in line:
                    if under:
                        pdf.set_draw_color("#333333")
                        start = cx if is_answer else cx + gap
                        pdf.line(start, cy + lh * 0.82, cx + gap + w, cy + lh * 0.82)
                    cx += gap
                    if text:
                        pdf.set_font("Loma", "", size)
                        pdf.set_text_color("#1740a8" if is_answer else cfg["text_color"])
                        pdf.set_xy(cx, cy)
                        pdf.c_margin = 0
                        pdf.cell(w, lh, text)
                        pdf.c_margin = 1
                    cx += w
        y += h + 1.5
    return y


def pill(pdf, x, y, text, color, w=None):
    pdf.set_font("Loma", "B", 13)
    w = w or pdf.get_string_width(text) + 10
    pdf.set_fill_color(color)
    pdf.rect(x, y, w, 8, style="F", round_corners=True, corner_radius=4)
    pdf.set_text_color("#ffffff")
    pdf.set_xy(x, y)
    pdf.cell(w, 8, text, align="C")


def white_box(pdf, x, y, w, h, color):
    pdf.set_fill_color("#ffffff")
    pdf.set_draw_color(color)
    pdf.set_line_width(0.5)
    pdf.rect(x, y, w, h, style="DF", round_corners=True, corner_radius=4)


def text_height(pdf, text, width, size):
    pdf.set_font("Loma", "", size)
    return pdf.multi_cell(width, size * PT * 1.5, text, dry_run=True,
                          output=MethodReturnValue.HEIGHT)


def score_box(pdf, cfg, y, sub):
    rubric = list(sub["scores"].items()) if sub and sub["scores"] else None
    maxes = {name: m for name, m in cfg["rubric"]}
    white_box(pdf, 8, y, 194, 30, cfg["header_color"])
    pdf.set_text_color(cfg["text_color"])
    pdf.set_font("Loma", "", 10)
    cells = [(n, rubric and dict(rubric).get(n), m) for n, m in cfg["rubric"]]
    if rubric:
        cells = [(n, v, maxes.get(n, "")) for n, v in rubric]
    for i, (name, value, top) in enumerate(cells[:8]):
        pdf.set_xy(11 + (i % 3) * 48, y + 2 + (i // 3) * 6)
        shown = f"{value:g}" if isinstance(value, (int, float)) else "____"
        pdf.cell(47, 6, f"{name[:24]}: {shown} / {top}")
    total = f"{sub['total']:g}" if sub and sub["total"] is not None else "______"
    out_of = sub["max_total"] if sub and sub["max_total"] else sum(m for _, m in cfg["rubric"])
    pdf.set_font("Loma", "B", 13)
    pdf.set_xy(156, y + 2)
    pdf.cell(44, 8, f"TOTAL: {total} / {out_of:g}")
    pdf.set_font("Loma", "", 10)
    teacher = (sub or {}).get("teacher") or "______________"
    pdf.set_xy(156, y + 10)
    pdf.cell(44, 6, f"Teacher: {teacher[:22]}")
    comment = (sub or {}).get("comment") or "_" * 80
    pdf.set_xy(11, y + 20)
    pdf.cell(188, 6, f"Comment: {comment}"[:120])


def sheet(pdf, cfg, banner, sub=None, with_score=True):
    pdf.add_page()
    pdf.set_fill_color(cfg["page_bg"])
    pdf.rect(0, 0, 210, 297, style="F")
    img = Image.open(io.BytesIO(banner))
    bw, bh = 194, 194 * img.height / img.width
    if bh > 60:
        bh, bw = 60, 60 * img.width / img.height
    pdf.image(img, x=(210 - bw) / 2, y=6, w=bw, h=bh)
    if cfg["overlay_title"]:
        pill(pdf, 40, 6 + bh - 11, cfg["overlay_title"][:55], cfg["task_color"], 130)
    y = 6 + bh + 3

    if cfg["pair"] or not cfg["photo"] or sub or True:
        count = 2 if cfg["pair"] else 1
        white_box(pdf, 8, y, 194, 7 * count + 3, cfg["task_color"])
        pdf.set_font("Loma", "", 11)
        pdf.set_text_color(cfg["text_color"])
        for n in range(1, count + 1):
            name = (sub or {}).get(f"name{n}") or "_" * 55
            klass = (sub or {}).get(f"class{n}") or "________"
            pdf.set_xy(12, y + 1.5 + (n - 1) * 7)
            pdf.cell(140, 7, f"Name ({n}): {name}")
            pdf.cell(45, 7, f"Class: {klass}")
        y += 7 * count + 6

    th = text_height(pdf, cfg["task"], 162, 11)
    white_box(pdf, 8, y, 194, th + 4, cfg["task_color"])
    pill(pdf, 11, y + (th + 4) / 2 - 4, "Task:", cfg["task_color"], 22)
    pdf.set_text_color(cfg["text_color"])
    pdf.set_font("Loma", "", 11)
    pdf.set_xy(36, y + 2)
    pdf.multi_cell(162, 11 * PT * 1.5, cfg["task"])
    y += th + 7

    photo_side = cfg["photo"]
    fx, fw = (96, 106) if photo_side else (8, 194)
    pill(pdf, fx + fw / 2 - 30, y, "Sentence Frames", cfg["header_color"], 60)
    y += 10

    frames = sub["frames"] if sub else cfg["frames"]
    source = {"frames": frames}
    answers = sub["answers"] if sub else None
    words = cfg["words"]
    word_cols = 3
    words_h = (10 + 6 * -(-len(words) // word_cols) + 4) if words else 0
    bottom = 297 - 6 - (33 if with_score else 0)
    for size in (13, 12, 11.5, 11, 10.5, 10):
        end = draw_frames(pdf, source, cfg, fx, y, fw, size, answers, draw=False)
        if end + words_h <= bottom:
            break
    overflow = end + words_h > bottom + 1
    end = draw_frames(pdf, source, cfg, fx, y, fw, size, answers)

    if words:
        wy = end + 1
        pill(pdf, fx + fw / 2 - 25, wy, "Useful Words", cfg["header_color"], 50)
        wy += 10
        chosen = set((sub or {}).get("words") or [])
        for i, word in enumerate(words):
            x = fx + 2 + (i % word_cols) * (fw / word_cols)
            yy = wy + (i // word_cols) * 6
            pdf.set_draw_color("#333333")
            pdf.set_line_width(0.3)
            pdf.rect(x, yy + 1, 3.5, 3.5)
            if word in chosen:
                pdf.line(x + 0.5, yy + 2.5, x + 1.6, yy + 4)
                pdf.line(x + 1.6, yy + 4, x + 3.5, yy + 0.8)
            pdf.set_font("Loma", "", 10)
            pdf.set_text_color(cfg["text_color"])
            pdf.set_xy(x + 5, yy)
            pdf.cell(fw / word_cols - 5, 6, word)
        end = wy + 6 * -(-len(words) // word_cols)

    if photo_side:
        top, height = y - 10, min(max(end - y + 10, 90), bottom - y + 10)
        white_box(pdf, 8, top, 84, height, cfg["header_color"])
        if sub and sub.get("photo"):
            pdf.image(io.BytesIO(sub["photo"]), x=11, y=top + 3, w=78, h=height - 6,
                      keep_aspect_ratio=True)
        else:
            pdf.set_font("Loma", "B", 13)
            pdf.set_text_color("#6a6fb0")
            pdf.set_xy(8, top + height / 2 - 5)
            pdf.cell(84, 10, "Paste Your Photo Here", align="C")

    if with_score:
        if overflow:                      # textos muy largos: la nota va en otra página
            pdf.add_page()
            end = 10
        score_box(pdf, cfg, max(end + 3, 261) if not overflow else 10, sub)


def blank_sheets(cfg, banner, copies=1, with_score=True):
    pdf = new_pdf()
    for _ in range(copies):
        sheet(pdf, cfg, banner, None, with_score)
    return bytes(pdf.output())


def submission_sheets(subs, configs, banners, with_score=True):
    pdf = new_pdf()
    for sub in subs:
        sheet(pdf, configs[sub["kind"]], banners[sub["kind"]], sub, with_score)
    return bytes(pdf.output())


def grade_report(rows, headers):
    pdf = new_pdf("L")
    pdf.set_auto_page_break(True, 10)
    pdf.add_page()
    pdf.set_font("Loma", "B", 15)
    pdf.cell(0, 10, "English Camp · Grades", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Loma", "", 9)
    with pdf.table(col_widths=(8, 16, 36, 12, 36, 12, 14, 30), text_align="LEFT") as table:
        table.row(headers)
        for r in rows:
            table.row([str(v) for v in r])
    return bytes(pdf.output())
