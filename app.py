"""English Camp: actividad online + test + panel de profesores.  Ejecutar: streamlit run app.py"""
import base64
import hmac
import html
import io
import json

import pandas as pd
import streamlit as st

import core
import pdf

st.set_page_config(page_title="English Camp", page_icon="📸", layout="centered")

SHEETS = {"activity": "Activity", "test": "Test"}


def esc(text):
    return html.escape(str(text or ""))


def md(body, **kw):
    st.markdown(body, unsafe_allow_html=True, **kw)


def style(cfg):
    rows = "".join(
        f".st-key-row_{i}{{background:{bg};border:2px solid {ac}66;border-radius:26px;padding:8px 14px}}"
        f".n{i}{{background:{ac}}}" for i, (bg, ac) in enumerate(cfg["colors"]))
    md(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Fredoka:wght@400;600;700&family=Mali:wght@400;600&display=swap');
.stApp{{background:{cfg['page_bg']}}}
.stApp p, .stApp label, .stApp input, .stApp textarea{{font-family:'Fredoka','Mali',sans-serif;color:{cfg['text_color']}}}
header[data-testid="stHeader"]{{background:{cfg['page_bg']}}}
.num{{display:inline-flex;width:34px;height:34px;border-radius:50%;align-items:center;justify-content:center;
      color:#fff!important;font-weight:700;border:2px solid #fff;box-shadow:0 2px 5px #0003}}
.pill{{display:table;margin:12px auto 4px;padding:6px 30px;border-radius:30px;color:#fff;font:700 1.35rem 'Fredoka',sans-serif;
      border:3px solid #fff;box-shadow:0 3px 8px #0002}}
.head{{background:{cfg['header_color']}}} .tpill{{background:{cfg['task_color']}}}
.task{{background:#fff;border:4px solid {cfg['task_color']}44;border-radius:28px;padding:12px 20px;font-size:1.05rem}}
.task b{{background:{cfg['task_color']};color:#fff;border-radius:20px;padding:3px 14px;margin-right:8px}}
.banner{{position:relative}} .banner img{{width:100%;border-radius:20px}}
.banner div{{position:absolute;left:0;right:0;bottom:10px}}
.ans{{border-bottom:2px solid #333;color:#1740a8;font-weight:600;padding:0 8px}}
.ro{{border-radius:26px;padding:8px 14px;margin-bottom:8px;line-height:2.2}}
[data-testid="stTextInput"] input{{background:#fff}}
[data-testid^="stBaseButton-primary"] p{{color:#fff}}
{rows}</style>""")


def header(kind, cfg):
    img = base64.b64encode(core.banner(kind)).decode()
    title = (f"<div><span class='pill tpill'>{esc(cfg['overlay_title'])}</span></div>"
             if cfg["overlay_title"] else "")
    md(f"<div class='banner'><img src='data:image/jpeg;base64,{img}' alt='{esc(cfg['title'])}'>{title}</div>")


def frame_inputs(cfg, prefix):
    answers = []
    for i, frame in enumerate(cfg["frames"]):
        row = []
        with st.container(key=f"row_{i}"):
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                md(f"<span class='num n{i}'>{i + 1}</span>", width="content")
                for j, part in enumerate(core.BLANK.split(frame)):
                    if core.BLANK.fullmatch(part):
                        row.append(st.text_input(
                            f"Sentence {i + 1}, blank {len(row) + 1}", key=f"{prefix}_{i}_{j}",
                            max_chars=200, label_visibility="collapsed",
                            width=min(520, max(150, len(part) * 24))))
                    elif part.strip():
                        md(esc(part.strip()), width="content")
        answers.append(row)
    return answers


def student_page(kind):
    cfg = core.load_config(kind)
    style(cfg)
    header(kind, cfg)
    if not cfg["open"]:
        st.info("This sheet is closed. Please ask your teacher. 🙂")
        return
    done_key, round_key = f"done_{kind}", f"round_{kind}"
    if st.session_state.get(done_key):
        sub = core.get_submission(st.session_state[done_key])
        st.success(f"Sent! Great job 🎉  Your number is #{st.session_state[done_key]}.")
        if sub:
            st.download_button("⬇️ Download my sheet (PDF)", pdf.submission_sheets(
                [sub], {kind: cfg}, {kind: core.banner(kind)}, with_score=False),
                f"{kind}_{sub['id']}.pdf", "application/pdf")
        if st.button("Start a new one"):
            del st.session_state[done_key]
            st.session_state[round_key] = st.session_state.get(round_key, 0) + 1
            st.rerun()
        return
    p = f"{kind}{st.session_state.get(round_key, 0)}"

    if cfg["pair"]:
        md("<span class='pill tpill'>Pair Work</span>")
    names = []
    for n in range(1, 3 if cfg["pair"] else 2):
        a, b = st.columns([3, 1])
        names.append((a.text_input(f"Name ({n})", key=f"{p}_name{n}", max_chars=80),
                      b.text_input("Class", key=f"{p}_class{n}", max_chars=20)))
    md(f"<div class='task'><b>Task:</b>{esc(cfg['task'])}</div>")

    photo = None
    if cfg["photo"]:
        md("<span class='pill head'>📷 Your Photo</span>")
        upload = st.file_uploader("Paste your photo here", type=["jpg", "jpeg", "png", "webp"], key=f"{p}_photo")
        if upload:
            try:
                photo = core.shrink(upload.getvalue())
                st.image(photo, width="stretch")
            except Exception:
                st.error("I can't open this picture. Please try a JPG or PNG.")

    md("<span class='pill head'>Sentence Frames</span>")
    answers = frame_inputs(cfg, p)

    words = []
    if cfg["words"]:
        md("<span class='pill head'>💡 Useful Words</span>")
        cols = st.columns(3)
        for i, word in enumerate(cfg["words"]):
            if cols[i % 3].checkbox(word, key=f"{p}_word{i}"):
                words.append(word)

    if st.button("✅ Send my answers", type="primary", width="stretch"):
        missing = [str(i + 1) for i, row in enumerate(answers) if any(not a.strip() for a in row)]
        if any(not name.strip() or not klass.strip() for name, klass in names):
            st.error("Please write every name and class.")
        elif cfg["photo"] and not photo:
            st.error("Please add your photo.")
        elif missing:
            st.error("Please complete sentence: " + ", ".join(missing))
        else:
            second = names[1] if len(names) > 1 else (None, None)
            st.session_state[done_key] = core.add_submission(
                kind=kind, name1=names[0][0].strip(), class1=names[0][1].strip(),
                name2=second[0], class2=second[1], photo=photo,
                frames=json.dumps(cfg["frames"], ensure_ascii=False),
                answers=json.dumps(answers, ensure_ascii=False),
                words=json.dumps(words, ensure_ascii=False))
            st.rerun()


# ---------------------------------------------------------------- Profesores

def tr(es, en):
    return es if st.session_state.get("lang", "Español") == "Español" else en


def read_only(sub, cfg):
    for i, frame in enumerate(sub["frames"]):
        row, out, n = sub["answers"][i], "", 0
        for part in core.BLANK.split(frame):
            if core.BLANK.fullmatch(part):
                out += f"<span class='ans'>{esc(row[n])}</span>"
                n += 1
            else:
                out += esc(part)
        bg, ac = cfg["colors"][i % len(cfg["colors"])]
        md(f"<div class='ro' style='background:{bg};border:2px solid {ac}66'>"
           f"<span class='num' style='background:{ac}'>{i + 1}</span> {out}</div>")


def safe_cell(v):
    """Evita que un nombre como '=1+1' se ejecute como fórmula en Excel."""
    return "'" + v if isinstance(v, str) and v[:1] in "=+-@" else v


def grading_tab(configs):
    f1, f2, f3 = st.columns(3)
    kind = f1.selectbox(tr("Hoja", "Sheet"), [None, "activity", "test"],
                        format_func=lambda k: SHEETS.get(k, tr("Todas", "All")))
    subs = core.list_submissions(kind)
    classes = sorted({s["class1"] for s in subs})
    klass = f2.selectbox(tr("Clase", "Class"), [None] + classes, format_func=lambda c: c or tr("Todas", "All"))
    pending = f3.toggle(tr("Solo sin calificar", "Ungraded only"))
    subs = [s for s in subs if (not klass or s["class1"] == klass) and (not pending or s["total"] is None)]
    if not subs:
        st.info(tr("No hay respuestas con este filtro.", "No answers match this filter."))
        return

    by_id = {s["id"]: s for s in subs}
    sid = st.selectbox(tr("Respuesta", "Submission"), list(by_id), format_func=lambda i: (
        f"#{i} · {SHEETS[by_id[i]['kind']]} · {by_id[i]['name1']}"
        + (f" + {by_id[i]['name2']}" if by_id[i]["name2"] else "")
        + f" · {by_id[i]['class1']} · " + ("✅" if by_id[i]["total"] is not None else "⏳")))
    sub, cfg = by_id[sid], configs[by_id[sid]["kind"]]
    if sub["photo"]:
        st.image(sub["photo"], width=420)
    read_only(sub, cfg)
    if sub["words"]:
        st.caption("Useful words: " + ", ".join(sub["words"]))

    with st.form(f"grade_{sid}"):
        scores = {}
        cols = st.columns(2)
        for i, (name, top) in enumerate(cfg["rubric"]):
            old = min(float(sub["scores"].get(name, 0)), float(top))
            scores[name] = cols[i % 2].number_input(f"{name} (/{top})", 0.0, float(top), old, 0.5, key=f"s{sid}_{i}")
        comment = st.text_input(tr("Comentario", "Comment"), sub["comment"] or "", max_chars=90, key=f"c{sid}")
        teacher = st.text_input(tr("Profesor/a", "Teacher"), sub["teacher"] or st.session_state.get("teacher", ""),
                                max_chars=40, key=f"t{sid}")
        if st.form_submit_button(tr("💾 Guardar nota", "💾 Save grade"), type="primary"):
            st.session_state.teacher = teacher
            core.grade(sid, scores, sum(m for _, m in cfg["rubric"]), comment, teacher)
            st.rerun()
    if sub["total"] is not None:
        st.success(f"Total: {sub['total']:g} / {sub['max_total']:g}")
    with st.expander(tr("Borrar esta respuesta", "Delete this submission")):
        if st.checkbox(tr("Sí, borrar definitivamente", "Yes, delete permanently"), key=f"del{sid}"):
            if st.button(tr("Borrar", "Delete")):
                core.delete_submission(sid)
                st.rerun()


def export_tab(configs):
    banners = {k: core.banner(k) for k in SHEETS}
    st.subheader(tr("🖨️ Imprimir y calificar en papel", "🖨️ Print and grade on paper"))
    a, b = st.columns(2)
    kind = a.selectbox(tr("Hoja en blanco", "Blank sheet"), list(SHEETS), format_func=SHEETS.get)
    copies = b.number_input(tr("Copias", "Copies"), 1, 100, 1)
    box = st.checkbox(tr("Incluir casilla de calificación", "Include score box"), True)
    st.download_button(tr("⬇️ PDF en blanco", "⬇️ Blank PDF"),
                       lambda: pdf.blank_sheets(configs[kind], banners[kind], int(copies), box),
                       f"{kind}_blank.pdf", "application/pdf")

    st.subheader(tr("📦 Exportar respuestas y notas", "📦 Export answers and grades"))
    which = st.selectbox(tr("Incluir", "Include"), [None, "activity", "test"],
                         format_func=lambda k: SHEETS.get(k, tr("Todas", "All")), key="exp_kind")
    subs = core.list_submissions(which)
    if not subs:
        st.info(tr("Todavía no hay respuestas.", "No answers yet."))
        return
    st.download_button(tr("⬇️ Respuestas de los alumnos (PDF)", "⬇️ Student sheets (PDF)"),
                       lambda: pdf.submission_sheets(subs, configs, banners, True),
                       "student_sheets.pdf", "application/pdf")

    heads = ["ID", "Sheet", "Name 1", "Class 1", "Name 2", "Class 2", "Total", "Teacher"]
    rows = [[s["id"], SHEETS[s["kind"]], s["name1"], s["class1"], s["name2"] or "", s["class2"] or "",
             f"{s['total']:g}/{s['max_total']:g}" if s["total"] is not None else "-", s["teacher"] or ""]
            for s in subs]
    st.download_button(tr("⬇️ Lista de notas (PDF)", "⬇️ Grade list (PDF)"),
                       lambda: pdf.grade_report(rows, heads), "grades.pdf", "application/pdf")

    full = []
    for s, row in zip(subs, rows):
        item = dict(zip(heads, row))
        item.update({"Max": s["max_total"], "Total": s["total"], "Comment": s["comment"], "Sent": s["created_at"]})
        item.update(s["scores"])
        for i, frame in enumerate(s["frames"]):
            parts = iter(s["answers"][i])
            item[f"{s['kind']} {i + 1}"] = core.BLANK.sub(lambda _: next(parts), frame)
        full.append({k: safe_cell(v) for k, v in item.items()})
    df = pd.DataFrame(full)
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    a, b = st.columns(2)
    a.download_button("⬇️ Excel", buf.getvalue(), "grades.xlsx")
    b.download_button("⬇️ CSV", df.to_csv(index=False).encode("utf-8-sig"), "grades.csv", "text/csv")
    st.dataframe(pd.DataFrame(rows, columns=heads).astype(str), hide_index=True)


def editor_tab():
    kind = st.radio(tr("¿Qué hoja quieres editar?", "Which sheet?"), list(SHEETS),
                    format_func=SHEETS.get, horizontal=True)
    cfg = core.load_config(kind)
    rev = st.session_state.get("rev", 0)
    k = lambda name: f"ed_{kind}_{rev}_{name}"

    st.markdown("**Banner**")
    st.image(core.banner(kind))
    st.caption(tr("Recomendado: imagen horizontal de unos 1200 × 320 px.", "Best: a wide picture, about 1200 × 320 px."))
    upload = st.file_uploader(tr("Cambiar imagen", "Replace picture"), type=["jpg", "jpeg", "png", "webp"], key=k("banner"))

    cfg["overlay_title"] = st.text_input(tr("Título encima del banner (vacío = ninguno)", "Title over the banner (empty = none)"),
                                         cfg["overlay_title"], key=k("overlay"))
    cfg["task"] = st.text_area(tr("Instrucciones", "Task"), cfg["task"], key=k("task"))
    a, b, c = st.columns(3)
    cfg["open"] = a.toggle(tr("Abierta a alumnos", "Open to students"), cfg["open"], key=k("open"))
    cfg["pair"] = b.toggle(tr("En parejas", "Pair work"), cfg["pair"], key=k("pair"))
    cfg["photo"] = c.toggle(tr("Pide foto", "Asks for photo"), cfg["photo"], key=k("photo"))

    st.markdown(tr("**Colores generales**", "**General colors**"))
    cols = st.columns(4)
    for col, (field, es, en) in zip(cols, [("page_bg", "Fondo", "Background"), ("header_color", "Títulos", "Headings"),
                                           ("task_color", "Tarea", "Task"), ("text_color", "Texto", "Text")]):
        cfg[field] = col.color_picker(tr(es, en), cfg[field], key=k(field))

    frames = st.text_area(tr("Frases (una por línea; ___ es un espacio, más guiones = espacio más largo)",
                             "Frames (one per line; ___ is a blank, more underscores = longer blank)"),
                          "\n".join(cfg["frames"]), height=260, key=k("frames"))
    cfg["frames"] = [f.strip() for f in frames.splitlines() if f.strip()] or cfg["frames"]

    st.markdown(tr("**Color de cada fila** (relleno y número)", "**Row colors** (fill and number)"))
    colors = []
    for i, frame in enumerate(cfg["frames"]):
        default = cfg["colors"][i] if i < len(cfg["colors"]) else list(core.PALETTE[i % len(core.PALETTE)])
        a, b, c = st.columns([1, 1, 6], vertical_alignment="center")
        bg = a.color_picker(f"Fill {i + 1}", default[0], key=k(f"bg{i}"), label_visibility="collapsed")
        ac = b.color_picker(f"Number {i + 1}", default[1], key=k(f"ac{i}"), label_visibility="collapsed")
        c.markdown(f"<div class='ro' style='background:{bg};margin:0'><span class='num' style='background:{ac}'>{i + 1}</span> "
                   f"{esc(frame)}</div>", unsafe_allow_html=True)
        colors.append([bg, ac])
    cfg["colors"] = colors

    words = st.text_input(tr("Palabras útiles (separadas por comas)", "Useful words (comma separated)"),
                          ", ".join(cfg["words"]), key=k("words"))
    cfg["words"] = [w.strip() for w in words.split(",") if w.strip()]

    st.markdown(tr("**Rúbrica**", "**Rubric**"))
    table = st.data_editor(pd.DataFrame(cfg["rubric"], columns=["Criterion", "Max"]), num_rows="dynamic",
                           hide_index=True, key=k("rubric"))
    rubric = [[str(r.Criterion).strip(), int(r.Max)] for r in table.itertuples()
              if pd.notna(r.Criterion) and str(r.Criterion).strip() and pd.notna(r.Max) and r.Max >= 1]
    cfg["rubric"] = rubric or cfg["rubric"]

    a, b = st.columns(2)
    if a.button(tr("💾 Guardar cambios", "💾 Save changes"), type="primary", width="stretch"):
        try:
            if upload:
                core.set_banner(kind, upload.getvalue())
            core.save_config(kind, cfg)
            st.session_state.rev = rev + 1
            st.session_state.saved = True
            st.rerun()
        except OSError:
            st.error(tr("No pude abrir esa imagen.", "I could not open that picture."))
    if b.button(tr("↩️ Restaurar diseño original", "↩️ Restore original design"), width="stretch"):
        core.set_banner(kind, None)
        core.set_setting(f"config_{kind}", None)
        st.session_state.rev = rev + 1
        st.rerun()
    if st.session_state.pop("saved", False):
        st.success(tr("Guardado.", "Saved."))


def teacher_page():
    style(core.load_config("activity"))
    st.radio("Language", ["Español", "English"], key="lang", horizontal=True, label_visibility="collapsed")
    st.title(tr("Panel de profesores", "Teacher panel"))
    password = str(core.secret("TEACHER_PASSWORD", "camp2026"))
    if not st.session_state.get("auth"):
        with st.form("login"):
            typed = st.text_input(tr("Contraseña", "Password"), type="password")
            if st.form_submit_button(tr("Entrar", "Log in")):
                if hmac.compare_digest(typed.encode(), password.encode()):
                    st.session_state.auth = True
                    st.rerun()
                st.error(tr("Contraseña incorrecta.", "Wrong password."))
        return
    if password == "camp2026":
        st.warning(tr("Cambia la contraseña inicial (TEACHER_PASSWORD) antes de compartir el enlace.",
                      "Change the starting password (TEACHER_PASSWORD) before sharing the link."))
    configs = {k: core.load_config(k) for k in SHEETS}
    view = st.segmented_control("View", ["grade", "export", "design"], default="grade", label_visibility="collapsed",
                                format_func={"grade": tr("✏️ Calificar", "✏️ Grade"),
                                             "export": tr("🖨️ Imprimir / Exportar", "🖨️ Print / Export"),
                                             "design": tr("🎨 Diseño", "🎨 Design")}.get)
    if view == "export":
        export_tab(configs)
    elif view == "design":
        editor_tab()
    else:
        grading_tab(configs)


def activity():
    student_page("activity")


def test():
    student_page("test")


def home():
    cfg = core.load_config("activity")
    style(cfg)
    header("activity", cfg)
    st.page_link(PAGES[1], label="Online activity: photo and description", icon="📸")
    st.page_link(PAGES[2], label="Test", icon="📝")


PAGES = [
    st.Page(home, title="Home", icon="🏠", default=True),
    st.Page(activity, title="Activity", icon="📸", url_path="activity"),
    st.Page(test, title="Test", icon="📝", url_path="test"),
    st.Page(teacher_page, title="Teachers", icon="🧑‍🏫", url_path="teachers"),
]
st.navigation(PAGES, position="top").run()
