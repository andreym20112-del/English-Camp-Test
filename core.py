"""Datos: configuración editable, base de datos SQL e imágenes."""
import base64
import copy
import io
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageOps
from sqlalchemy import (Column, Float, Integer, LargeBinary, MetaData, String,
                        Table, Text, create_engine, delete, insert, select, update)

ROOT = Path(__file__).parent
BANGKOK = timezone(timedelta(hours=7))
BLANK = re.compile(r"(_{3,})")

PALETTE = [("#ffe3f1", "#f0468a"), ("#fff1dc", "#ff9800"), ("#e3f7df", "#4caf50"),
           ("#dff0ff", "#1e9bea"), ("#eee3ff", "#8a4fd8"), ("#ffe3f6", "#ee4f9d"),
           ("#fff4d6", "#f4ae00"), ("#e0f2ff", "#1e88e5"), ("#ecdfff", "#8e44d6")]

RUBRIC = [["Task completion", 5], ["Grammar", 5], ["Vocabulary", 5], ["Spelling & punctuation", 5]]

COMMON = {"open": True, "page_bg": "#e3f4ff", "header_color": "#7b3fc4",
          "task_color": "#e0247a", "text_color": "#14142b", "overlay_title": "",
          "pair": True, "rubric": RUBRIC}

DEFAULTS = {
    "activity": {
        **COMMON, "title": "Capture & Describe", "photo": True,
        "task": "Take one photo at Wat Pha Sorn Kaew and paste it in the box. Then use the "
                "sentence frames to write a short description (5–7 sentences).",
        "frames": [
            "This photo is at __________.",
            "In the photo, I can see ______________.",
            "The place is ______ and __________.",
            "It looks ________.",
            "I feel ______ there because ______________.",
            "I like this place because ______________.",
            "Next time, I want to __________.",
        ],
        "words": ["temple", "Buddha statue", "stupa", "view", "mountain", "beautiful",
                  "big", "peaceful", "colorful"],
    },
    "test": {
        **COMMON, "title": "Test: A Half Day at Wat Pha Sorn Kaew", "photo": False,
        "task": "Use the sentence frames below to write a short description (5–7 sentences) "
                "about Wat Pha Sorn Kaew.",
        "frames": [
            "Wat Pha Sorn Kaew is a beautiful and famous temple in ________.",
            "It is located on __________ in Khao Kho.",
            "The temple is special because ______________.",
            "The main highlight is __________, which looks _________.",
            "The design of the temple is _________ and _________.",
            "The atmosphere is ________ and ________, so it is a great place to ________.",
            "I can see ________, ________, and ________ there.",
            "I like this temple because ______________.",
            "Next time, I would like to _________ at Wat Pha Sorn Kaew with _________.",
        ],
        "words": [],
    },
}

metadata = MetaData()
submissions = Table(
    "submissions", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("kind", String(20), nullable=False),
    Column("name1", String(120), nullable=False), Column("class1", String(40)),
    Column("name2", String(120)), Column("class2", String(40)),
    Column("frames", Text, nullable=False),   # copia de las frases al momento de enviar
    Column("answers", Text, nullable=False),
    Column("words", Text), Column("photo", LargeBinary),
    Column("created_at", String(20)),
    Column("scores", Text), Column("total", Float), Column("max_total", Float),
    Column("comment", Text), Column("teacher", String(120)), Column("graded_at", String(20)),
)
settings = Table("settings", metadata,
                 Column("key", String(60), primary_key=True), Column("value", Text))


def secret(name, default=None):
    try:
        import streamlit as st
        if name in st.secrets:
            return st.secrets[name]
    except Exception:
        pass
    return os.environ.get(name, default)


_engine = None


def engine():
    """SQLite local por defecto; con DATABASE_URL usa Postgres (Supabase, Neon...)."""
    global _engine
    if _engine is None:
        url = secret("DATABASE_URL", f"sqlite:///{ROOT / 'camp.db'}")
        url = url.replace("postgres://", "postgresql://", 1)
        _engine = create_engine(url, pool_pre_ping=True)
        metadata.create_all(_engine)
    return _engine


def now():
    return datetime.now(BANGKOK).strftime("%Y-%m-%d %H:%M")


def get_setting(key):
    with engine().connect() as c:
        return c.execute(select(settings.c.value).where(settings.c.key == key)).scalar()


def set_setting(key, value):
    with engine().begin() as c:
        c.execute(delete(settings).where(settings.c.key == key))
        if value is not None:
            c.execute(insert(settings).values(key=key, value=value))


def load_config(kind):
    cfg = copy.deepcopy(DEFAULTS[kind])
    saved = get_setting(f"config_{kind}")
    if saved:
        cfg.update(json.loads(saved))
    colors = cfg.get("colors") or []
    cfg["colors"] = [list(colors[i]) if i < len(colors) else list(PALETTE[i % len(PALETTE)])
                     for i in range(len(cfg["frames"]))]
    return cfg


def save_config(kind, cfg):
    set_setting(f"config_{kind}", json.dumps(cfg, ensure_ascii=False))


def shrink(data, max_side=1600):
    """Valida la imagen, respeta la rotación del celular y la comprime a JPEG."""
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGBA")
    flat = Image.new("RGB", img.size, "white")
    flat.paste(img, mask=img.split()[3])
    flat.thumbnail((max_side, max_side))
    out = io.BytesIO()
    flat.save(out, "JPEG", quality=85)
    return out.getvalue()


def banner(kind):
    saved = get_setting(f"banner_{kind}")
    if saved:
        return base64.b64decode(saved)
    return (ROOT / "assets" / f"banner_{kind}.jpg").read_bytes()


def set_banner(kind, data):
    set_setting(f"banner_{kind}", None if data is None else base64.b64encode(shrink(data)).decode())


def add_submission(**values):
    values["created_at"] = now()
    with engine().begin() as c:
        return c.execute(insert(submissions).values(**values)).inserted_primary_key[0]


def _decode(row):
    d = dict(row._mapping)
    for k, empty in (("frames", []), ("answers", []), ("words", []), ("scores", {})):
        d[k] = json.loads(d[k]) if d[k] else empty
    return d


def list_submissions(kind=None):
    q = select(submissions).order_by(submissions.c.id)
    if kind:
        q = q.where(submissions.c.kind == kind)
    with engine().connect() as c:
        return [_decode(r) for r in c.execute(q)]


def get_submission(sid):
    with engine().connect() as c:
        row = c.execute(select(submissions).where(submissions.c.id == sid)).first()
    return _decode(row) if row else None


def grade(sid, scores, max_total, comment, teacher):
    with engine().begin() as c:
        c.execute(update(submissions).where(submissions.c.id == sid).values(
            scores=json.dumps(scores, ensure_ascii=False), total=sum(scores.values()),
            max_total=max_total, comment=comment, teacher=teacher, graded_at=now()))


def delete_submission(sid):
    with engine().begin() as c:
        c.execute(delete(submissions).where(submissions.c.id == sid))
