#!/usr/bin/env python3
"""GSR Air Cargo static site generator.

    python3 build.py             -> ../docs     clean URLs, served by GitHub Pages (main branch, /docs)
    python3 build.py --preview   -> ../preview  links end in index.html (for viewers without a web server)
    python3 build.py --no-og     skip rendering the 1200x630 share images (faster)

Facts (prices, contacts, addresses) live in config.py; page copy lives in text_uz/ru/en/zh.py.
"""
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

import config as K
import svg

SRC = Path(__file__).resolve().parent
PREVIEW = "--preview" in sys.argv
OUT = SRC.parent / ("preview" if PREVIEW else "docs")
VER = K.BUILD_DATE.replace("-", "")

LANGS = ["uz", "ru", "en", "zh"]
HREFLANG = {"uz": "uz", "ru": "ru", "en": "en", "zh": "zh-Hans"}
LANG_LABEL = {"uz": "UZ", "ru": "RU", "en": "EN", "zh": "中文"}
LANG_TITLE = {"uz": "O\u02bbzbekcha", "ru": "Русский", "en": "English", "zh": "简体中文"}
OG_LOCALE = {"uz": "uz_UZ", "ru": "ru_RU", "en": "en_US", "zh": "zh_CN"}
ANCHOR = {"home": "#top", "commercial": "#commercial", "personal": "#personal", "prices": "#prices", "calc": "#calculator",
          "forbidden": "#restrictions", "faq": "#faq", "contacts": "#contacts", "yiwu": "#warehouses", "guangzhou": "#warehouses"}
HEADER_NAV = {"uz": ["commercial", "personal", "prices", "faq", "contacts"],
              "ru": ["commercial", "personal", "prices", "faq", "contacts"],
              "en": ["commercial", "personal", "prices", "calc", "forbidden", "faq", "contacts"],
              "zh": ["commercial", "personal", "prices", "calc", "forbidden", "faq", "contacts"]}
MENU_NAV = {"uz": ["home", "commercial", "personal", "prices", "forbidden", "faq", "contacts", "yiwu", "guangzhou"],
            "ru": ["home", "commercial", "personal", "prices", "forbidden", "faq", "contacts", "yiwu", "guangzhou"],
            "en": ["commercial", "personal", "prices", "calc", "forbidden", "faq", "contacts"],
            "zh": ["commercial", "personal", "prices", "calc", "forbidden", "faq", "contacts"]}
UI = {
    "uz": {"lang": "Sayt tili", "nav": "Asosiy menyu", "quick": "Tezkor aloqa", "bc": "Navigatsiya zanjiri",
           "home": "GSR Air Cargo, bosh sahifa", "stats": "Asosiy raqamlar"},
    "ru": {"lang": "Язык сайта", "nav": "Главное меню", "quick": "Быстрая связь", "bc": "Навигационная цепочка",
           "home": "GSR Air Cargo, главная", "stats": "Главные цифры"},
    "en": {"lang": "Site language", "nav": "Main menu", "quick": "Quick contact", "bc": "Breadcrumb",
           "home": "GSR Air Cargo, home", "stats": "Key figures"},
    "zh": {"lang": "网站语言", "nav": "主菜单", "quick": "快速联系", "bc": "导航路径",
           "home": "GSR Air Cargo 首页", "stats": "关键数字"},
}
ORG_ID = K.DOMAIN + "/#org"
SITE_ID = K.DOMAIN + "/#website"
SVC_ID = K.DOMAIN + "/#air-cargo"
TOK = {"%TGC%": K.TG_COMMERCIAL, "%TELC_H%": K.TEL_COMMERCIAL_H, "%TELC%": K.TEL_COMMERCIAL,
       "%TGP%": K.TG_PERSONAL, "%TELP_H%": K.TEL_PERSONAL_H, "%TELP%": K.TEL_PERSONAL,
       "%TELO_H%": K.TEL_OFFICE_H, "%TELO%": K.TEL_OFFICE, "%BOT%": "@" + K.TG_BOT,
       "%EMAIL%": K.EMAIL, "%MAP%": K.YANDEX_MAP}


# ---------------------------------------------------------------- text helpers
def uzfix(s):
    """Official Uzbek Latin letters: o' g' -> oʻ gʻ (U+02BB), the tutuq belgisi -> ʼ (U+02BC)."""
    s = re.sub(r"([oOgG])'", "\\1\u02bb", s)
    return re.sub(r"(?<=[A-Za-z\u02bb])'(?=[A-Za-z])", "\u02bc", s)


def deep(x, f):
    if isinstance(x, str):
        return f(x)
    if isinstance(x, list):
        return [deep(i, f) for i in x]
    if isinstance(x, tuple):
        return tuple(deep(i, f) for i in x)
    if isinstance(x, dict):
        return {k: deep(v, f) for k, v in x.items()}
    return x


def load(lang):
    mod = __import__("text_" + lang)

    def f(s):
        for k, v in TOK.items():
            s = s.replace(k, v)
        if lang == "zh":   # keep a number with its Chinese unit (5–10 天, 9 美元) on one line
            s = re.sub(r"(\d) (?=[\u4e00-\u9fff])", "\\1\u00a0", s)
        return uzfix(s) if lang == "uz" else s
    return {"T": deep(mod.T, f), "FAQ": deep(mod.FAQ, f), "PAGES": deep(mod.PAGES, f), "HOME_FAQ": getattr(mod, "HOME_FAQ", None)}


RANGE = re.compile(r"[+$]?\d+(?:[.,:]\d+)*\u2013\d+(?:[.,:]\d+)*(?:[ \u00a0](?:kun|kunda|kunlik|days|day|дней|дня|день|kg|кг|天)\b)?")


def nobr(h):
    parts = re.split(r"(<svg\b.*?</svg>|<script\b.*?</script>)", h, flags=re.S)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r">([^<>]+)<", lambda m: ">" + RANGE.sub(lambda r: "<x-nw>" + r.group(0) + "</x-nw>", m.group(1)) + "<", parts[i])
    return "".join(parts)


def esc(s):
    return html.escape(s, quote=True)


def plain(s):
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def relp(frm, to):
    a, b = frm.strip("/"), to.strip("/")
    r = os.path.relpath("/" + b, "/" + a)
    r = "" if r == "." else r + "/"
    if PREVIEW:
        return r + "index.html"
    return r or "./"


ic = svg.icon


# ---------------------------------------------------------------- context
class Ctx:
    def __init__(self, lang, page, data):
        self.lang, self.page, self.d = lang, page, data
        self.T, self.FAQ, self.PG = data["T"], data["FAQ"], data["PAGES"]
        self.P = self.PG[page]
        self.slug = K.PAGES[page][lang]
        self.url = K.DOMAIN + "/" + self.slug
        self.ui = UI[lang]
        self.home = page == "home"
        self.co = "\uff1a" if lang == "zh" else ": "   # full-width colon in Chinese
        self.sp = "" if lang == "zh" else " "           # no space after 。 in Chinese

    def has(self, page):
        return page in K.PAGES and K.PAGES[page].get(self.lang) is not None

    def href(self, page, lang=None):
        lang = lang or self.lang
        s = K.PAGES[page].get(lang)
        if s is None:
            s = K.PAGES["home"][lang]
        return relp(self.slug, s)

    def nav_href(self, key):
        if key != "calc" and self.has(key):
            return self.href(key)
        a = ANCHOR.get(key, "")
        return a if self.home else self.href("home") + a

    def asset(self, path):
        return os.path.relpath("/" + path, "/" + self.slug.strip("/"))

    def tg(self, aud, text=None):
        h = K.TG_COMMERCIAL if aud == "c" else K.TG_PERSONAL
        t = self.T["hello_c" if aud == "c" else "hello_p"] if text is None else text
        return "https://t.me/" + h + ("?text=" + urllib.parse.quote(t) if t else "")


def mgr(aud):
    if aud == "c":
        return K.TG_COMMERCIAL, K.TEL_COMMERCIAL, K.TEL_COMMERCIAL_H
    return K.TG_PERSONAL, K.TEL_PERSONAL, K.TEL_PERSONAL_H


def a_tg(c, aud, cls, label=None, two=False):
    h, _, _ = mgr(aud)
    T = c.T
    if two:
        lab = T["aud_c"] if aud == "c" else T["aud_p_short"]
        return (f'<a class="btn {cls} b-two" href="{esc(c.tg(aud))}" target="_blank" rel="noopener">'
                f'{ic("tg")}<span>{lab}</span><small>@{h}</small></a>')
    return f'<a class="btn {cls}" href="{esc(c.tg(aud))}" target="_blank" rel="noopener">{ic("tg")}{label or T["btn_tg"]}</a>'


def a_tel(aud, cls, label):
    _, tel, _ = mgr(aud)
    return f'<a class="btn {cls}" href="tel:{tel}">{ic("phone")}{label}</a>'


def sh(eb, h, intro=None, more="", hid=None):
    i = f' id="{hid}"' if hid else ""
    s = f'<div class="sh"><div><p class="eb">{eb}</p><h2{i}>{h}</h2>'
    if intro:
        s += f'<p class="intro">{intro}</p>'
    return s + f'</div>{more}</div>'


def more(c, page, label):
    return f'<a class="more" href="{c.href(page)}">{label}</a>' if c.has(page) else ""


def band(inner, cls="", sid=None, label=None):
    i = f' id="{sid}"' if sid else ""
    lab = f' aria-labelledby="{label}"' if label else ""
    return f'<section class="band{(" " + cls) if cls else ""}"{i}{lab}><div class="wrap">{inner}</div></section>'


def ck(items, cls="ck"):
    return f'<ul class="{cls}">' + "".join(f"<li>{x}</li>" for x in items) + "</ul>"


# ---------------------------------------------------------------- header / footer
def lang_switch(c, extra_cls=""):
    out = []
    for lg in LANGS:
        cur = ' aria-current="true"' if lg == c.lang else ""
        out.append(f'<a href="{c.href(c.page if K.PAGES[c.page].get(lg) else "home", lg)}" hreflang="{HREFLANG[lg]}" '
                   f'lang="{HREFLANG[lg]}" title="{LANG_TITLE[lg]}"{cur}>{LANG_LABEL[lg]}</a>')
    return f'<nav class="lang{extra_cls}" aria-label="{c.ui["lang"]}">' + "".join(out) + "</nav>"


def header(c):
    T = c.T
    items = []
    for k in HEADER_NAV[c.lang]:
        cur = ' aria-current="page"' if (k == c.page and not c.home) else ""
        items.append(f'<a href="{c.nav_href(k)}"{cur}>{T["nav"][k]}</a>')
    menu = []
    for k in MENU_NAV[c.lang]:
        cur = ' aria-current="page"' if (k == c.page and not (c.home and k != "home")) else ""
        menu.append(f'<a href="{c.nav_href(k) if k != "home" else c.href("home")}"{cur}>{T["nav"][k]}</a>')
    return (f'<header class="hdr"><div class="hin">'
            f'<a class="logo" href="{c.href("home")}" aria-label="{c.ui["home"]}">{svg.hex_mark()}<span>GSR Air Cargo</span></a>'
            f'<nav class="nav" aria-label="{c.ui["nav"]}">{"".join(items)}</nav>'
            f'<div class="hr">{lang_switch(c, " ltop")}'
            f'<details class="mnav"><summary aria-label="{T["menu"]}">{ic("menu")}</summary>'
            f'<nav aria-label="{c.ui["nav"]}">{"".join(menu)}{lang_switch(c, " lmob")}</nav></details>'
            f'</div></div></header>')


def footer(c):
    T, F = c.T, c.T["footer"]
    pages = []
    for k in MENU_NAV[c.lang]:
        if k == "home":
            continue
        pages.append(f'<li><a href="{c.nav_href(k)}">{T["nav"][k]}</a></li>')
    parent = "".join(f'<li><a href="{K.PARENT}{K.P[k][c.lang if c.lang in ("uz", "ru", "en") else "en"]}">{lab}</a></li>'
                     for k, lab in F["parent"])
    cc, cp = mgr("c"), mgr("p")
    contacts = (f'<li>{T["aud_c"]}{c.co}<a href="https://t.me/{cc[0]}" target="_blank" rel="noopener">@{cc[0]}</a></li>'
                f'<li><a href="tel:{cc[1]}">{cc[2]}</a></li>'
                f'<li>{T["aud_p_short"]}{c.co}<a href="https://t.me/{cp[0]}" target="_blank" rel="noopener">@{cp[0]}</a></li>'
                f'<li><a href="tel:{cp[1]}">{cp[2]}</a></li>'
                f'<li>{T["office_l"]}{c.co}<a href="tel:{K.TEL_OFFICE}">{K.TEL_OFFICE_H}</a></li>'
                f'<li><a href="mailto:{K.EMAIL}">{K.EMAIL}</a></li>'
                f'<li>{F["bot"]}{c.co}<a href="https://t.me/{K.TG_BOT}" target="_blank" rel="noopener">@{K.TG_BOT}</a></li>'
                f'<li><a href="https://t.me/{K.TG_CHANNEL}" target="_blank" rel="noopener">{F["channel"]}</a> · '
                f'<a href="https://www.instagram.com/{K.INSTAGRAM}/" target="_blank" rel="noopener">{F["ig"]}</a></li>')
    return (f'<footer class="ftr"><div class="fgrid">'
            f'<div><a class="logo" href="{c.href("home")}">{svg.hex_mark()}<span>GSR Air Cargo</span></a><p class="about">{F["about"]}</p></div>'
            f'<div><h2>{F["c1"]}</h2><ul>{"".join(pages)}</ul></div>'
            f'<div><h2>{F["c2"]}</h2><ul>{parent}</ul></div>'
            f'<div><h2>{F["c3"]}</h2><ul>{contacts}</ul></div>'
            f'</div><div class="fbot"><span>{F["copy"]}</span><span>{F["upd"]}</span></div></footer>')


def mbar(c):
    T = c.T
    return (f'<nav class="mbar" aria-label="{c.ui["quick"]}">'
            f'{a_tg(c, "c", "b-red", T["mbar_c"])}{a_tg(c, "p", "b-line", T["mbar_p"])}</nav>')


# ---------------------------------------------------------------- blocks
def board(c):
    B = c.T["board"]
    rows = []
    for code, title, sub, t in B["rows"]:
        if len(code) == 3 and code.isupper():
            lead = '<span class="flaps" aria-hidden="true">' + "".join(f'<span class="flap">{ch}</span>' for ch in code) + "</span>"
        else:
            lead = f'<span class="bico" aria-hidden="true">{ic(code)}</span>'
        fly = " fly" if code == "TAS" else ""
        rows.append(f'<div class="brow{fly}">{lead}<p>{title}<span>{sub}</span></p><span class="t">{t}</span></div>')
    return (f'<div class="board" role="group" aria-label="{esc(plain(B["h"] + ": " + B["r"]))}">'
            f'<div class="bh"><b>{ic("plane")}{B["h"]}</b><span>{B["r"]}</span></div>'
            f'<div class="brows">{"".join(rows)}</div>'
            f'<div class="bfoot"><b>{B["total"]}</b><span>{B["foot"]}</span></div></div>')


def hero_home(c):
    P, T = c.P, c.T
    L = T["sky"]
    return (f'<section class="hero" id="top" aria-labelledby="h1"><div class="hgrid">'
            f'<div class="h-t"><p class="eb">{P["eb"]}</p><h1 id="h1">{P["h1"]}{c.sp}<span class="g">{P["h1g"]}</span></h1></div>'
            f'<div class="h-c"><p class="intro">{P["lead"]}</p>'
            f'<div class="acts">{a_tg(c, "c", "b-red", two=True)}{a_tg(c, "p", "b-line", two=True)}</div>'
            f'<p class="hmeta"><a href="#calculator">{P["calc_link"]}</a> · {T["office_l"]}{c.co}'
            f'<a href="tel:{K.TEL_OFFICE}">{K.TEL_OFFICE_H}</a> · {T["hours"]}</p></div>'
            f'<div class="h-b">{board(c)}</div>'
            f'<div class="h-s"><div class="sky">{svg.sky("d", L)}{svg.sky("t", L)}{svg.sky("m", L)}</div></div>'
            f'</div></section>')


def stats(c):
    items = "".join(f'<div class="stat"><b>{v}<small>{u}</small></b><span>{d}</span></div>' for v, u, d in c.T["stats"])
    return f'<div class="stats" role="region" aria-label="{c.ui["stats"]}"><div class="sgrid">{items}</div></div>'


def aud_card(c, aud):
    T = c.T
    D = T["duo"][aud]
    dark = aud == "c"
    h, tel, telh = mgr(aud)
    sid = "commercial" if aud == "c" else "personal"
    page = sid
    b1, b2 = ("b-white", "b-ghost") if dark else ("b-red", "b-line")
    prices = "".join(f'<div><b>{a}</b><span>{b}</span></div>' for a, b in D["prices"])
    mo = more(c, page, D["more"])
    return (f'<article class="aud{" dk" if dark else ""}" id="{sid}" aria-labelledby="{sid}-h">'
            f'<div class="atop"><div><p class="atag">{D["tag"]}</p><h3 id="{sid}-h">{D["h"]}</h3><p class="lead">{D["lead"]}</p></div>'
            f'<span class="aico">{ic("brief" if aud == "c" else "user")}</span></div>'
            f'{ck(D["items"])}<div class="aprice">{prices}</div>'
            f'<div class="who"><p class="h">{T["mgr_" + aud]}<b>@{h}</b>{telh}</p>'
            f'<div class="acts">{a_tg(c, aud, b1)}{a_tel(aud, b2, T["btn_call"])}</div></div>{mo}</article>')


def duo_section(c):
    P = c.P
    return band(sh(P["duo_eb"], P["duo_h"], P["duo_intro"], hid="duo-h") +
                f'<div class="duo">{aud_card(c, "c")}{aud_card(c, "p")}</div>', sid="directions", label="duo-h")


def tariff_table(c, rows=None, hl=None):
    TT = c.T["tariff"]
    rows = rows if rows is not None else TT["rows"]
    body = []
    for i, (name, sub, p) in enumerate(rows):
        price = f'<small>{TT["ind"]}</small>' if p == "ind" else f'{p} <small>{TT["unit"]}</small>'
        cls = ' class="hl"' if hl == i else ""
        body.append(f'<tr{cls}><td><b>{name}</b><span>{sub}</span></td><td class="p">{price}</td></tr>')
    th = TT["th"]
    return (f'<div class="tw"><table class="tbl"><thead><tr><th scope="col">{th[0]}</th><th scope="col" class="p">{th[1]}</th></tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def incl_panel(c):
    I, E = c.T["incl"], c.T["extra"]
    dl = "".join(f'<dt>{n}{f"<span>{s}</span>" if s else ""}</dt><dd>{p}</dd>' for n, s, p in E["items"])
    return f'<div class="panel"><h3>{I["h"]}</h3>{ck(I["items"])}<h3 class="mt">{E["h"]}</h3><dl class="dl">{dl}</dl></div>'


def prices_section(c, eb, h, intro, more_html="", cls="alt"):
    return band(sh(eb, h, intro, more_html, hid="prices-h") +
                f'<div class="two w"><div>{tariff_table(c)}<p class="note mt">{c.T["tariff"]["note"]}</p></div>{incl_panel(c)}</div>',
                cls, "prices", "prices-h")


def seg(name, opts, checked, label_id):
    out = []
    for o in opts:
        v, lab = o[0], o[1]
        sm = f"<small>{o[2]}</small>" if len(o) > 2 and o[2] else ""
        ch = " checked" if v == checked else ""
        out.append(f'<label><input type="radio" name="{name}" value="{v}"{ch}><span>{lab}{sm}</span></label>')
    return f'<fieldset class="seg" aria-labelledby="{label_id}">' + "".join(out) + "</fieldset>"


def calculator(c, preset="p"):
    C = c.T["calc"]
    cat = "s" if preset == "c" else "o"

    def inp(i, val, unit, mode="decimal", aria=None, lab=None):
        a = f' aria-label="{esc(aria)}"' if aria else ""
        lb = f'<label class="fl" for="{i}">{lab}</label>' if lab else ""
        return (f'<div>{lb}<div class="inp"><input id="{i}" name="{i}" type="text" inputmode="{mode}" value="{val}" '
                f'autocomplete="off"{a}><em>{unit}</em></div></div>')

    def chk(i, pair, on=False):
        return (f'<label class="chk"><input type="checkbox" id="{i}"{" checked" if on else ""}>'
                f'<span>{pair[0]}</span><em>{pair[1]}</em></label>')
    form = (f'<form id="calc" novalidate><div class="mini" id="mini" aria-hidden="true"></div>'
            f'<div><span class="fl" id="aud-l">{C["aud_l"]}</span>{seg("aud", C["aud"], preset, "aud-l")}</div>'
            f'<div class="r2">{inp("kg", "8", C["js"]["kg"], lab=C["kg_l"])}{inp("n", "1", C["n_u"], "numeric", lab=C["n_l"])}</div>'
            f'<div><span class="fl" id="dim-l">{C["dim_l"]}</span><div class="r3">'
            f'{inp("L", "50", C["cm"], aria=C["L"] + ", " + C["cm"])}{inp("W", "40", C["cm"], aria=C["W"] + ", " + C["cm"])}'
            f'{inp("H", "30", C["cm"], aria=C["H"] + ", " + C["cm"])}</div>'
            f'<p class="hint">{C["L"]} × {C["W"]} × {C["H"]}. {C["dim_hint"]}</p></div>'
            f'<div><span class="fl" id="cat-l">{C["cat_l"]}</span>{seg("cat", C["cat"], cat, "cat-l")}</div>'
            f'<div><span class="fl" id="ex-l">{C["ex_l"]}</span><fieldset class="chks" aria-labelledby="ex-l">'
            f'{chk("xph", C["ph"])}{chk("xrp", C["rp"])}{chk("xck", C["ck"])}{chk("xin", C["in"])}'
            f'<div id="valbox" hidden>{inp("val", "300", "$", lab=C["val_l"])}</div>'
            f'{chk("xdl", C["dl"], True)}</fieldset></div>'
            f'<div><button type="button" class="btn b-line" id="rs">{C["reset"]}</button></div></form>')
    res = (f'<div class="res" aria-live="polite"><span class="k">{C["res_k"]}</span>'
           f'<output class="tot" id="tot" for="kg n L W H">—</output><span class="eta" id="eta"></span>'
           f'<dl id="br"></dl><p class="tip" id="tip"></p>'
           f'<div class="acts"><a class="btn b-white" id="go" href="{esc(c.tg(preset))}" target="_blank" rel="noopener">{ic("tg")}<span>{C["go"]}</span></a></div>'
           f'<small>{C["small"]}</small></div>')
    return f'<div class="calc">{form}{res}</div>'


def calc_section(c, eb, h, intro, preset="p", cls=""):
    return band(sh(eb, h, intro, hid="calc-h") + calculator(c, preset), cls, "calculator", "calc-h")


def steps_list(steps, cls="steps"):
    return f'<ol class="{cls}">' + "".join(
        f'<li><span class="n" aria-hidden="true">{i}</span><h3>{t}</h3><p>{d}</p></li>' for i, (t, d) in enumerate(steps, 1)) + "</ol>"


def stages_bar(stages):
    return '<div class="stages">' + "".join(
        f'<div class="stg{" fly" if fly else ""}" style="--w:{w}"><b>{t}</b><span>{name}</span></div>'
        for name, t, w, fly in stages) + "</div>"


def process_section(c, eb, h, cls="alt"):
    T = c.T
    return band(sh(eb, h, hid="proc-h") + steps_list(T["steps"]) + stages_bar(T["stages"]) +
                f'<p class="note mt">{T["stages_note"]}</p>', cls, "process", "proc-h")


def tracking_section(c):
    R = c.T["track"]
    chips = "".join(f"<li>{x}</li>" for x in R["chips"])
    return band(f'<div class="two"><div><p class="eb">{R["eb"]}</p><h2 id="trk-h">{R["h"]}</h2><p class="intro">{R["p"]}</p>'
                f'<ul class="chips">{chips}</ul></div>'
                f'<div class="bot"><div class="ring" aria-hidden="true">GS</div><div><h3>@{K.TG_BOT}</h3><p>{R["bot_p"]}</p>'
                f'<a class="btn b-white" href="https://t.me/{K.TG_BOT}" target="_blank" rel="noopener">{ic("tg")}{R["bot_btn"]}</a></div></div></div>',
                "inv", "tracking", "trk-h")


def compare_section(c, cls=""):
    M = c.T["cmp"]
    a, b = M["a"], M["b"]
    lang = c.lang if c.lang in ("uz", "ru", "en") else "en"
    return band(sh(M["eb"], M["h"], M["intro"], hid="cmp-h") +
                f'<div class="cmp"><div class="on"><h3>{ic("plane")}{a[0]}</h3><p class="big">{a[1]} <small>{a[2]}</small></p>{ck(a[3])}</div>'
                f'<div><h3>{ic("truck")}{b[0]}</h3><p class="big">{b[1]} <small>{b[2]}</small></p>{ck(b[3])}'
                f'<a class="more" href="{K.PARENT}{K.P["avto"][lang]}">{M["link"]}</a></div></div>', cls, "compare", "cmp-h")


def nog_grid(items):
    return '<div class="nog">' + "".join(f'<div>{ic(i)}<h3>{t}</h3><p>{d}</p></div>' for i, t, d in items) + "</div>"


def forbidden_section(c, eb, h, intro, cls="alt"):
    return band(sh(eb, h, intro, more(c, "forbidden", c.T["more_forbidden"]), hid="nog-h") + nog_grid(c.T["nog"]) +
                f'<p class="note mt">{c.T["nog_note"]}</p>', cls, "restrictions", "nog-h")


def about_section(c, cls=""):
    A = c.T["about"]
    facts = "".join(f'<div><b>{v}<small>{u}</small></b><span>{d}</span></div>' for v, u, d in A["facts"])
    return band(f'<div class="two w"><div><p class="eb">{A["eb"]}</p><h2 id="about-h">{A["h"]}</h2>'
                f'<p class="def mt">{A["def"]}</p><p>{A["p"]}</p><a class="more" href="{K.PARENT}/" rel="noopener">{A["link"]}</a></div>'
                f'<div class="facts">{facts}</div></div>', cls, "about", "about-h")


def faq_items(items):
    return "".join(f'<details><summary>{q}</summary><div class="a"><p>{a}</p></div></details>' for q, a in items)


def faq_section(c, eb, h, items, more_html="", cls="alt"):
    return band(sh(eb, h, more=more_html, hid="faq-h") + f'<div class="faq">{faq_items(items)}</div>', cls, "faq", "faq-h")


def lead_form(c):
    L = c.T["lead"]
    return (f'<form class="form" id="lead" novalidate><h3>{L["h"]}</h3>'
            f'<div><span class="fl" id="laud-l">{L["aud_l"]}</span>{seg("laud", L["aud"], "p", "laud-l")}</div>'
            f'<div><label class="fl" for="nm">{L["nm"]}</label><div class="inp"><input id="nm" name="nm" autocomplete="name"></div></div>'
            f'<div><label class="fl" for="ph">{L["ph"]}</label><div class="inp"><input id="ph" name="ph" type="tel" autocomplete="tel" placeholder="{L["ph_ph"]}"></div></div>'
            f'<div><label class="fl" for="cg">{L["cg"]}</label><textarea id="cg" name="cg" rows="3" placeholder="{esc(L["cg_ph"])}"></textarea></div>'
            f'<button class="btn b-red" type="submit">{ic("tg")}{L["submit"]}</button>'
            f'<p class="note">{L["note"]}</p>'
            f'<div class="sent" id="sent" aria-live="polite"><p>{L["sent"]}</p><pre id="msg"></pre>'
            f'<div class="acts"><a class="btn b-red" id="lgo" href="https://t.me/{K.TG_PERSONAL}" target="_blank" rel="noopener">{ic("tg")}<span>{L["open"]}</span></a>'
            f'<button type="button" class="btn b-line" id="lcp">{L["copy"]}</button></div></div></form>')


def mgr_cards(c):
    T = c.T
    out = []
    for aud in ("c", "p"):
        h, tel, telh = mgr(aud)
        out.append(f'<div class="mgr"><span class="l">{ic("brief" if aud == "c" else "user")}{T["mgr_" + aud]}</span>'
                   f'<a class="h" href="https://t.me/{h}" target="_blank" rel="noopener">@{h}</a><a class="p" href="tel:{tel}">{telh}</a>'
                   f'<div class="acts">{a_tg(c, aud, "b-white")}{a_tel(aud, "b-ghost", T["btn_call"])}</div></div>')
    return '<div class="mgrs">' + "".join(out) + "</div>"


def contact_section(c, eb=None, h=None, intro=None):
    C = c.T["contact"]
    return band(f'<div class="cgrid"><div><p class="eb">{eb or C["eb"]}</p><h2 id="ct-h">{h or C["h"]}</h2>'
                f'<p class="intro">{intro or C["intro"]}</p>{mgr_cards(c)}<p class="office">{C["office"]}</p></div>{lead_form(c)}</div>',
                "inv", "contacts", "ct-h")


def addr_panel(c, which, P):
    if which == "yiwu":
        h, aid = P["yiwu_h"], "a-yiwu"
        body = f"{K.YIWU_ADDR}\n{K.YIWU_RECV}\n{K.YIWU_TEL}"
        meta = f'{P["recv"]}{c.co}<span lang="zh-Hans">{K.YIWU_RECV}</span> · {P["tel"]}{c.co}{K.YIWU_TEL}'
    else:
        h, aid = P["gz_h"], "a-gz"
        body = f"{K.GZ_ADDR}\n{K.GZ_TEL}"
        meta = f'{P["tel"]}{c.co}{K.GZ_TEL}'
    return (f'<div class="panel"><h3>{h}</h3><div class="addr"><p class="zh" id="{aid}" lang="zh-Hans">{body}</p>'
            f'<div class="row"><span class="note">{meta}</span>'
            f'<button class="copy" type="button" data-copy="{aid}">{ic("copy")}<span>{P["copy"]}</span></button></div></div></div>')


def addresses_section(c, P, cls="alt"):
    return band(sh(P["cn_eb"], P["cn_h"], P["cn_intro"], hid="wh-h") +
                f'<div class="two">{addr_panel(c, "yiwu", P)}{addr_panel(c, "gz", P)}</div>', cls, "warehouses", "wh-h")


def cta_band(c, h, p):
    return (f'<section class="band inv tight"><div class="wrap cta"><div><h2>{h}</h2><p class="intro">{p}</p></div>'
            f'<div class="acts">{a_tg(c, "c", "b-white", two=True)}{a_tg(c, "p", "b-ghost", two=True)}</div></div></section>')


def cards(items, cls="cards", c=None):
    out = []
    for it in items:
        icn, t, d = it[0], it[1], it[2]
        out.append(f'<div class="card">{ic(icn)}<h3>{t}</h3><p>{d}</p></div>')
    return f'<div class="{cls}">' + "".join(out) + "</div>"


def page_hero(c, aside, acts):
    P, T = c.P, c.T
    crumbs = (f'<nav aria-label="{c.ui["bc"]}"><ol class="bc"><li><a href="{c.href("home")}">{T["crumb_home"]}</a></li>'
              f'<li aria-current="page">{T["nav"][c.page]}</li></ol></nav>')
    return (f'<section class="ph" aria-labelledby="h1"><div class="wrap"><div>{crumbs}<p class="eb">{P["eb"]}</p>'
            f'<h1 id="h1">{P["h1"]}{c.sp}<span class="g">{P["h1g"]}</span></h1><p class="intro">{P["lead"]}</p>'
            f'<div class="acts">{acts}</div></div>{aside}</div></section>{svg.strip()}')


def dl_rows(rows):
    return '<dl class="dl">' + "".join(f"<dt>{a}</dt><dd>{b}</dd>" for a, b in rows) + "</dl>"


def both_two(c):
    return a_tg(c, "c", "b-red", two=True) + a_tg(c, "p", "b-line", two=True)


# ---------------------------------------------------------------- pages
def faq_flat(c):
    return [qa for _, g in c.FAQ for qa in g]


def faq_grouped(c, eb, h, cls=""):
    groups = "".join(f'<h3 class="fgrp">{g}</h3>' + faq_items(items) for g, items in c.FAQ)
    return band(sh(eb, h, hid="faq-h") + f'<div class="faq">{groups}</div>', cls, "faq", "faq-h")


def page_home(c):
    P, T = c.P, c.T
    hf = c.d["HOME_FAQ"]
    items = [c.FAQ[g][1][i] for g, i in hf] if hf else faq_flat(c)
    out = [hero_home(c), stats(c), duo_section(c),
           prices_section(c, P["pr_eb"], P["pr_h"], P["pr_intro"], more(c, "prices", T["more_prices"])),
           calc_section(c, P["calc_eb"], P["calc_h"], P["calc_intro"]),
           process_section(c, P["st_eb"], P["st_h"]),
           tracking_section(c), compare_section(c),
           forbidden_section(c, P["nog_eb"], P["nog_h"], P["nog_intro"])]
    if not c.has("contacts"):
        out.append(addresses_section(c, P, cls=""))
    out += [about_section(c, "" if c.has("contacts") else "alt"),
            (faq_section(c, P["faq_eb"], P["faq_h"], items, more(c, "faq", T["more_faq"]), "alt") if hf
             else faq_grouped(c, P["faq_eb"], P["faq_h"])),
            contact_section(c)]
    faq_ld = None if hf else items
    return "".join(out), faq_ld


def page_commercial(c):
    P, T = c.P, c.T
    rows = [T["tariff"]["rows"][i] for i in (1, 2, 3, 0)]
    aside = (f'<aside class="panel"><h2 class="h3">{P["aside_h"]}</h2>'
             + dl_rows([(r[0], (r[2] + " " + T["tariff"]["unit"]) if r[2] != "ind" else T["tariff"]["ind"]) for r in rows])
             + f'<p class="note mt">{T["mgr_c"]}: <a href="https://t.me/{K.TG_COMMERCIAL}" target="_blank" rel="noopener">@{K.TG_COMMERCIAL}</a>, '
             f'<a href="tel:{K.TEL_COMMERCIAL}">{K.TEL_COMMERCIAL_H}</a></p></aside>')
    acts = a_tg(c, "c", "b-red") + a_tel("c", "b-line", K.TEL_COMMERCIAL_H)
    out = [page_hero(c, aside, acts),
           band(sh(P["who_eb"], P["who_h"], hid="who-h") + cards(P["who"]), "", "who", "who-h"),
           band(sh(P["tar_eb"], P["tar_h"], P["tar_intro"], hid="tar-h") +
                f'<div class="two w"><div>{tariff_table(c, rows, hl=0)}<p class="note mt">{T["tariff"]["note"]}</p></div>'
                f'<div class="panel"><h3>{P["ex_h"]}</h3><p>{P["ex"]}</p></div></div>', "alt", "prices", "tar-h"),
           band(sh(P["doc_eb"], P["doc_h"], hid="doc-h") +
                f'<div class="two"><div class="panel"><h3>{P["doc_a_h"]}</h3><p>{P["doc_a"]}</p></div>'
                f'<div class="panel"><h3>{P["doc_b_h"]}</h3>{ck(P["doc_b"])}<p class="note mt">{P["doc_b_note"]}</p></div></div>',
                "", "customs", "doc-h"),
           band(sh(P["prep_eb"], P["prep_h"], hid="prep-h") + cards(P["prep"]), "alt", "china", "prep-h"),
           calc_section(c, T["nav"]["prices"], P.get("calc_h", c.PG["home"]["calc_h"]), c.PG["home"]["calc_intro"], "c"),
           faq_section(c, P["faq_eb"], P["faq_h"], P["faq"], more(c, "faq", T["more_faq"])),
           cta_band(c, T["cta_c"]["h"], T["cta_c"]["p"])]
    return "".join(out), P["faq"]


def page_personal(c):
    P, T = c.P, c.T
    aside = f'<aside class="panel"><h2 class="h3">{P["aside_h"]}</h2>{dl_rows(P["aside_rows"])}</aside>'
    acts = a_tg(c, "p", "b-red") + a_tel("p", "b-line", K.TEL_PERSONAL_H)
    ex = "".join(f'<dt>{a}<span>{b}</span></dt><dd>{p}</dd>' for a, b, p in P["ex"])
    out = [page_hero(c, aside, acts),
           band(sh(P["how_eb"], P["how_h"], hid="how-h") + steps_list(P["how"], "steps s4"), "", "how", "how-h"),
           band(sh(P["can_eb"], P["can_h"], hid="can-h") +
                f'<div class="two"><div class="panel"><h3>{P["ok_h"]}</h3>{ck(P["ok"])}</div>'
                f'<div class="panel"><h3>{P["no_h"]}</h3>{ck(P["no"], "xl")}'
                f'<p class="mt">{more(c, "forbidden", T["more_forbidden"])}</p></div></div>', "alt", "allowed", "can-h"),
           band(sh(P["pr_eb"], P["pr_h"], hid="pr-h") +
                f'<div class="two w"><div>{tariff_table(c, P["rows"], hl=0)}<p class="note mt">{P["rule"]}</p></div>'
                f'<div class="panel"><h3>{P["ex_h"]}</h3><dl class="dl">{ex}</dl><p class="note mt">{P["ex_tip"]}</p></div></div>',
                "", "prices", "pr-h"),
           band(sh(P["plus_eb"], P["plus_h"], hid="plus-h") + cards(P["plus"]), "alt", "benefits", "plus-h"),
           calc_section(c, T["nav"]["prices"], c.PG["home"]["calc_h"], c.PG["home"]["calc_intro"], "p"),
           faq_section(c, P["faq_eb"], P["faq_h"], P["faq"], more(c, "faq", T["more_faq"])),
           cta_band(c, T["cta_p"]["h"], T["cta_p"]["p"])]
    return "".join(out), P["faq"]


def page_prices(c):
    P, T = c.P, c.T
    TT = T["tariff"]
    aside = (f'<aside class="panel"><h2 class="h3">{P["aside_h"]}</h2>'
             + dl_rows([(r[0], (r[2] + " " + TT["unit"]) if r[2] != "ind" else TT["ind"]) for r in TT["rows"]])
             + "</aside>")
    a, b = P["box_a"], P["box_b"]
    boxes = (f'<div class="panel"><h3>{T["calc"]["js"]["vol"]}</h3><dl class="dl">'
             f'<dt>{a[0]}<span>{a[1]}</span></dt><dd>{a[2]}</dd><dt>{b[0]}<span>{b[1]}</span></dt><dd>{b[2]}</dd></dl></div>')
    out = [page_hero(c, aside, both_two(c)),
           band(sh(P["tar_eb"], P["tar_h"], hid="tar-h") +
                f'<div class="two w"><div>{tariff_table(c)}<p class="note mt">{TT["note"]}</p></div>{incl_panel(c)}</div>',
                "", "prices", "tar-h"),
           band(sh(P["vw_eb"], P["vw_h"], hid="vw-h") + f'<div class="two w"><div class="prose">{P["vw"]}</div>{boxes}</div>',
                "alt", "volume", "vw-h"),
           band(sh(P["cus_eb"], P["cus_h"], hid="cus-h") +
                f'<div class="two"><div class="panel"><h3>{P["cus_a_h"]}</h3><p>{P["cus_a"]}</p></div>'
                f'<div class="panel"><h3>{P["cus_b_h"]}</h3><p>{P["cus_b"]}</p></div>'
                f'<div class="panel"><h3>{P["sea_h"]}</h3><p>{P["sea"]}</p></div>'
                f'<div class="panel"><h3>{P["pay_h"]}</h3><p>{P["pay"]}</p></div></div>', "", "customs", "cus-h"),
           calc_section(c, P["calc_eb"], P["calc_h"], P["calc_intro"], "p", "alt"),
           faq_section(c, c.PG["home"]["faq_eb"], c.FAQ[0][0], c.FAQ[0][1], more(c, "faq", T["more_faq"]), ""),
           cta_band(c, T["cta"]["h"], T["cta"]["p"])]
    return "".join(out), None


def page_forbidden(c):
    P, T = c.P, c.T
    aside = (f'<aside class="panel"><h2 class="h3">{P["aside_h"]}</h2><p>{P["aside_p"]}</p>'
             f'<div class="acts">{a_tg(c, "c", "b-red", T["aud_c"])}{a_tg(c, "p", "b-line", T["aud_p_short"])}</div></aside>')
    lang = c.lang if c.lang in ("uz", "ru", "en") else "en"
    out = [page_hero(c, aside, both_two(c)),
           band(sh(P["list_eb"], P["list_h"], hid="list-h") + nog_grid(P["items"]), "", "restrictions", "list-h"),
           band(sh(P["ok_eb"], P["ok_h"], hid="ok-h") +
                '<ul class="ok">' + "".join(f"<li>{ic('check')}{x}</li>" for x in P["ok"]) + "</ul>", "alt", "allowed", "ok-h"),
           band(f'<div class="two"><div><p class="eb">{P["alt_eb"]}</p><h2 id="alt-h">{P["alt_h"]}</h2></div>'
                f'<div><p class="intro">{P["alt_p"]}</p><a class="more" href="{K.PARENT}{K.P["avto"][lang]}">{P["alt_link"]}</a></div></div>',
                "", "alternative", "alt-h"),
           faq_section(c, P["faq_eb"], P["faq_h"], P["faq"], more(c, "faq", T["more_faq"])),
           cta_band(c, T["cta"]["h"], T["cta"]["p"])]
    return "".join(out), P["faq"]


def page_faq(c):
    P, T = c.P, c.T
    aside = f'<aside class="panel"><h2 class="h3">{T["nav"]["contacts"]}</h2>{mgr_cards_light(c)}</aside>'
    groups = "".join(f'<h2 class="fgrp">{g}</h2>' + faq_items(items) for g, items in c.FAQ)
    out = [page_hero(c, aside, both_two(c)),
           band(f'<div class="faq">{groups}</div>', "", "faq"),
           cta_band(c, T["cta"]["h"], T["cta"]["p"])]
    return "".join(out), faq_flat(c)


def mgr_cards_light(c):
    T = c.T
    rows = []
    for aud in ("c", "p"):
        h, tel, telh = mgr(aud)
        rows.append((f'{T["aud_c"] if aud == "c" else T["aud_p_short"]}<span><a href="https://t.me/{h}" target="_blank" rel="noopener">@{h}</a></span>',
                     f'<a href="tel:{tel}">{telh}</a>'))
    rows.append((f'{T["office_l"]}<span>{T["hours"]}</span>', f'<a href="tel:{K.TEL_OFFICE}">{K.TEL_OFFICE_H}</a>'))
    return dl_rows(rows)


def page_contacts(c):
    P, T = c.P, c.T
    aside = f'<aside class="panel"><h2 class="h3">{T["nav"]["contacts"]}</h2>{mgr_cards_light(c)}</aside>'
    rows = "".join(f'<dt>{ic(i)} {a}</dt><dd>{b}</dd>' for i, a, b in P["off_rows"])
    office = (f'<div class="two"><div class="panel"><h3>{P["off_h"]}</h3><dl class="dl dli">{rows}</dl>'
              f'<p class="mt"><a class="btn b-line" href="{K.YANDEX_MAP}" target="_blank" rel="noopener">{ic("pin")}{P["map"]}</a></p></div>'
              f'<div class="panel"><h3>{P["way_h"]}</h3>{steps_list([(x, "") for x in P["way"]], "steps s1")}</div></div>')
    channels = [("qr", "@" + K.TG_BOT, T["track"]["bot_p"], f"https://t.me/{K.TG_BOT}"),
                ("tg", T["footer"]["channel"], "t.me/" + K.TG_CHANNEL, f"https://t.me/{K.TG_CHANNEL}"),
                ("ig", T["footer"]["ig"], "@" + K.INSTAGRAM, f"https://www.instagram.com/{K.INSTAGRAM}/")]
    ch = '<div class="cards">' + "".join(
        f'<a class="card" href="{u}" target="_blank" rel="noopener">{ic(i)}<h3>{t}</h3><p>{d}</p></a>' for i, t, d, u in channels) + "</div>"
    out = [page_hero(c, aside, both_two(c)),
           contact_section(c, P["mgr_eb"], P["mgr_h"], T["contact"]["intro"]),
           band(sh(P["off_eb"], P["off_h"], hid="off-h") + office, "", "office", "off-h"),
           addresses_section(c, P),
           band(sh(P["ch_eb"], P["ch_h"], hid="ch-h") + ch, "", "channels", "ch-h")]
    return "".join(out), None


def page_route(c, which):
    P, T = c.P, c.T
    addr_p = c.PG["contacts"]
    aside = addr_panel(c, "yiwu" if which == "yiwu" else "gz", addr_p).replace('<div class="panel">', '<aside class="panel">', 1)
    aside = aside[:-len("</div>")] + "</aside>"
    if which == "yiwu":
        first = band(sh(P["do_eb"], P["do_h"], hid="do-h") + f'<div class="two w"><div>{ck(P["do"])}</div>'
                     f'<div class="panel"><h3>{T["incl"]["h"]}</h3>{ck(T["incl"]["items"][:3])}</div></div>', "", "warehouse", "do-h")
        stages = T["stages"]
    else:
        first = band(sh(P["where_eb"], P["where_h"], hid="wh-h") + f'<div class="prose">{P["where"]}</div>', "", "warehouse", "wh-h")
        stages = P["stages"]
    out = [page_hero(c, aside, both_two(c)), first,
           band(sh(P["goods_eb"], P["goods_h"], hid="goods-h") + cards(P["goods"]), "alt", "goods", "goods-h"),
           band(sh(P["st_eb"], P["st_h"], hid="st-h") + stages_bar(stages) + f'<p class="note mt">{T["stages_note"]}</p>',
                "", "route", "st-h"),
           prices_section(c, c.PG["home"]["pr_eb"], c.PG["home"]["pr_h"], c.PG["home"]["pr_intro"], more(c, "prices", T["more_prices"])),
           cta_band(c, T["cta"]["h"], T["cta"]["p"])]
    return "".join(out), None


BUILDERS = {"home": page_home, "commercial": page_commercial, "personal": page_personal, "prices": page_prices,
            "forbidden": page_forbidden, "faq": page_faq, "contacts": page_contacts,
            "yiwu": lambda c: page_route(c, "yiwu"), "guangzhou": lambda c: page_route(c, "guangzhou")}


# ---------------------------------------------------------------- structured data
def hours_spec():
    return {"@type": "OpeningHoursSpecification",
            "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"], "opens": "09:00", "closes": "19:00"}


def offers(c, keys=("o", "s", "b")):
    rows = {"o": c.T["tariff"]["rows"][0], "s": c.T["tariff"]["rows"][1], "b": c.T["tariff"]["rows"][2]}
    out = []
    for k in keys:
        r = rows[k]
        out.append({"@type": "Offer", "name": plain(r[0]), "description": plain(r[1]),
                    "price": f"{K.RATES[k]:.2f}", "priceCurrency": "USD", "validFrom": K.PRICES_DATE,
                    "priceSpecification": {"@type": "UnitPriceSpecification", "price": K.RATES[k], "priceCurrency": "USD",
                                           "unitCode": "KGM", "unitText": "kg",
                                           "referenceQuantity": {"@type": "QuantitativeValue", "value": 1, "unitCode": "KGM"}},
                    "eligibleQuantity": {"@type": "QuantitativeValue", "minValue": K.MIN_KG, "unitCode": "KGM"},
                    "deliveryLeadTime": {"@type": "QuantitativeValue", "minValue": 5, "maxValue": 10, "unitCode": "DAY"},
                    "seller": {"@id": ORG_ID}})
    return out


def ld_org(c):
    T = c.T
    cps = []
    for aud, typ in (("c", "sales"), ("p", "customer service")):
        h, tel, _ = mgr(aud)
        cps.append({"@type": "ContactPoint", "contactType": typ, "name": plain(T["mgr_" + aud]), "telephone": tel,
                    "url": f"https://t.me/{h}", "availableLanguage": ["uz", "ru"], "areaServed": "UZ", "hoursAvailable": hours_spec()})
    cps.append({"@type": "ContactPoint", "contactType": "customer support", "name": plain(T["office_l"]), "telephone": K.TEL_OFFICE,
                "email": K.EMAIL, "availableLanguage": ["uz", "ru", "en", "zh"], "hoursAvailable": hours_spec()})
    addr = {"@type": "PostalAddress", "streetAddress": "Alisher Navoiy ko\u02bbchasi, 27", "addressLocality": "Tashkent",
            "addressRegion": "Toshkent", "postalCode": K.POSTCODE, "addressCountry": "UZ"}
    places = [{"@type": "Place", "name": "GSR receiving warehouse, Yiwu (义乌)",
               "address": {"@type": "PostalAddress", "streetAddress": "荷花南街2255号, 稠江街道", "addressLocality": "义乌市 Yiwu",
                           "addressRegion": "浙江省 Zhejiang", "addressCountry": "CN"}},
              {"@type": "Place", "name": "GSR receiving point, Guangzhou (广州)",
               "address": {"@type": "PostalAddress", "streetAddress": "小罗永宁路89号, 钟落潭镇, 白云区", "addressLocality": "广州市 Guangzhou",
                           "addressRegion": "广东省 Guangdong", "addressCountry": "CN"}}]
    return [{
        "@type": ["Organization", "LocalBusiness"], "@id": ORG_ID, "name": "GSR Air Cargo",
        "alternateName": ["GSR Avia Kargo", "GSR Авиа Карго", "GSR 空运", "GSR Logistics Air Cargo"],
        "description": plain(T["about"]["def"]), "url": K.DOMAIN + "/",
        "logo": {"@type": "ImageObject", "url": K.DOMAIN + "/assets/logo-512.png", "width": 512, "height": 512},
        "image": K.DOMAIN + "/assets/og/uz-home.png",
        "telephone": K.TEL_OFFICE, "email": K.EMAIL, "address": addr,
        "geo": {"@type": "GeoCoordinates", "latitude": K.GEO[0], "longitude": K.GEO[1]},
        "hasMap": K.YANDEX_MAP, "openingHoursSpecification": [hours_spec()],
        "priceRange": "$9–$12 / kg", "currenciesAccepted": "USD, UZS",
        "areaServed": [{"@type": "Country", "name": "Uzbekistan", "sameAs": "https://www.wikidata.org/wiki/Q265"},
                       {"@type": "Country", "name": "China", "sameAs": "https://www.wikidata.org/wiki/Q148"}],
        "knowsLanguage": ["uz", "ru", "en", "zh"], "contactPoint": cps, "location": places,
        "parentOrganization": {"@id": K.PARENT_ORG_ID},
        "makesOffer": {"@id": SVC_ID},
    }, {
        "@type": "Organization", "@id": K.PARENT_ORG_ID, "name": "GSR Logistics", "legalName": "Imex services LLC",
        "alternateName": ["GSR Group", "The Great Silk Road Group"], "url": K.PARENT + "/",
        "address": addr, "telephone": K.TEL_OFFICE,
        "sameAs": [f"https://t.me/{K.TG_CHANNEL}", f"https://www.instagram.com/{K.INSTAGRAM}/",
                   f"https://www.facebook.com/{K.FACEBOOK}", K.YANDEX_MAP],
        "subOrganization": {"@id": ORG_ID},
    }, {
        "@type": "WebSite", "@id": SITE_ID, "url": K.DOMAIN + "/", "name": "GSR Air Cargo",
        "alternateName": "GSR Avia Kargo", "inLanguage": [HREFLANG[x] for x in LANGS], "publisher": {"@id": ORG_ID},
    }]


def ld_service(c, sid=SVC_ID, name=None, desc=None, keys=("o", "s", "b"), audience=None):
    H = c.PG["home"]
    T = c.T
    s = {"@type": "Service", "@id": sid, "name": plain(name or H["og"]), "description": plain(desc or H["desc"]),
         "serviceType": "Air freight forwarding", "category": "Air cargo, China to Uzbekistan",
         "provider": {"@id": ORG_ID}, "brand": {"@type": "Brand", "name": "GSR Air Cargo"},
         "areaServed": {"@type": "Country", "name": "Uzbekistan"}, "inLanguage": HREFLANG[c.lang],
         "url": c.url, "offers": offers(c, keys),
         "termsOfService": plain(T["tariff"]["note"])}
    if audience:
        s["audience"] = audience
    if sid == SVC_ID:
        def sub(aud, page):
            D = T["duo"][aud]
            u = (K.DOMAIN + "/" + K.PAGES[page][c.lang]) if K.PAGES[page].get(c.lang) else (c.url + ANCHOR[page])
            return {"@type": "Offer", "itemOffered": {"@type": "Service", "@id": K.DOMAIN + "/#" + page, "name": plain(D["h"]),
                                                      "description": plain(D["lead"]), "url": u}}
        s["hasOfferCatalog"] = {"@type": "OfferCatalog", "name": plain(c.PG["home"]["duo_h"]),
                                "itemListElement": [sub("c", "commercial"), sub("p", "personal")]}
    else:
        s["isRelatedTo"] = {"@id": SVC_ID}
    return s


def ld_faq(c, items):
    return {"@type": "FAQPage", "@id": c.url + "#faq", "inLanguage": HREFLANG[c.lang], "isPartOf": {"@id": c.url + "#webpage"},
            "mainEntity": [{"@type": "Question", "name": plain(q), "acceptedAnswer": {"@type": "Answer", "text": plain(a)}}
                           for q, a in items]}


def ld_graph(c, title, desc, og_url, faq_items_ld):
    T = c.T
    ptype = {"contacts": "ContactPage", "faq": "WebPage"}.get(c.page, "WebPage")
    wp = {"@type": ptype, "@id": c.url + "#webpage", "url": c.url, "name": title, "description": desc,
          "inLanguage": HREFLANG[c.lang], "isPartOf": {"@id": SITE_ID}, "publisher": {"@id": ORG_ID},
          "about": {"@id": ORG_ID if c.page in ("contacts", "faq") else SVC_ID},
          "primaryImageOfPage": {"@type": "ImageObject", "url": og_url, "width": 1200, "height": 630},
          "datePublished": K.BUILD_DATE, "dateModified": K.BUILD_DATE}
    g = ld_org(c) + [wp]
    if not c.home:
        wp["breadcrumb"] = {"@id": c.url + "#breadcrumb"}
        g.append({"@type": "BreadcrumbList", "@id": c.url + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": plain(T["crumb_home"]), "item": K.DOMAIN + "/" + K.PAGES["home"][c.lang]},
            {"@type": "ListItem", "position": 2, "name": plain(T["nav"][c.page]), "item": c.url}]})
    g.append(ld_service(c))
    if c.page == "commercial":
        g.append(ld_service(c, K.DOMAIN + "/#commercial", T["duo"]["c"]["h"], c.P["desc"], ("s", "b", "o"),
                            {"@type": "BusinessAudience", "name": plain(T["aud_c"])}))
        wp["about"] = {"@id": K.DOMAIN + "/#commercial"}
    if c.page == "personal":
        g.append(ld_service(c, K.DOMAIN + "/#personal", T["duo"]["p"]["h"], c.P["desc"], ("o", "s", "b"),
                            {"@type": "PeopleAudience", "name": plain(T["aud_p"])}))
        wp["about"] = {"@id": K.DOMAIN + "/#personal"}
    if c.home:
        g.append({"@type": "HowTo", "@id": c.url + "#howto", "name": plain(T["howto"]), "inLanguage": HREFLANG[c.lang],
                  "step": [{"@type": "HowToStep", "position": i, "name": plain(t), "text": plain(d)}
                           for i, (t, d) in enumerate(T["steps"], 1)]})
    if c.page == "contacts":
        wp["mainEntity"] = {"@id": ORG_ID}
    if faq_items_ld:
        g.append(ld_faq(c, faq_items_ld))
        if c.page == "faq":
            wp["mainEntity"] = {"@id": c.url + "#faq"}
    data = {"@context": "https://schema.org", "@graph": g}
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


# ---------------------------------------------------------------- document
def alternates(page):
    out = [(HREFLANG[lg], K.DOMAIN + "/" + K.PAGES[page][lg]) for lg in LANGS if K.PAGES[page].get(lg) is not None]
    out.append(("x-default", K.DOMAIN + "/" + K.PAGES[page]["uz"]))
    return out


def og_name(lang, page):
    return f"{lang}-{page}.png"


def document(c, body, faq_ld):
    P, T = c.P, c.T
    title, desc = P["title"], P["desc"]
    og_url = K.DOMAIN + "/assets/og/" + og_name(c.lang, c.page)
    alts = "".join(f'<link rel="alternate" hreflang="{h}" href="{u}">' for h, u in alternates(c.page))
    loc_alt = "".join(f'<meta property="og:locale:alternate" content="{OG_LOCALE[lg]}">'
                      for lg in LANGS if lg != c.lang and K.PAGES[c.page].get(lg) is not None)
    fonts = '<link rel="preload" href="{0}" as="font" type="font/woff2" crossorigin>'.format(c.asset("assets/fonts/onest-latin.woff2"))
    if c.lang == "ru":
        fonts += '<link rel="preload" href="{0}" as="font" type="font/woff2" crossorigin>'.format(c.asset("assets/fonts/onest-cyrillic.woff2"))
    if PREVIEW:  # the preview copy loads Onest from Google Fonts instead of shipping the font files
        fonts = ('<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
                 '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Onest:wght@400..800&amp;display=swap">')
    v = "" if PREVIEW else f"?v={VER}"
    js = deep(T["calc"]["js"], lambda s: re.sub(r"(\d)\u2013(\d)", "\\1\u2060\u2013\u2060\\2", s))  # no line break inside 30–40%
    cfg = {"loc": T["numloc"], "cur": T["cur"], "rates": K.RATES, "tg": {"c": K.TG_COMMERCIAL, "p": K.TG_PERSONAL}, "t": js}
    cfg_json = json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")
    return f'''<!doctype html>
<html lang="{HREFLANG[c.lang]}" dir="ltr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="claude:search" content="{esc(desc)}">
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{c.url}">
{alts}
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0b0b0d" media="(prefers-color-scheme: dark)">
<meta name="format-detection" content="telephone=no">
<meta name="author" content="GSR Logistics (Imex services LLC)">
<meta name="geo.region" content="UZ-TK"><meta name="geo.placename" content="Tashkent"><meta name="geo.position" content="{K.GEO[0]};{K.GEO[1]}"><meta name="ICBM" content="{K.GEO[0]}, {K.GEO[1]}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="GSR Air Cargo">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{c.url}">
<meta property="og:image" content="{og_url}">
<meta property="og:image:type" content="image/png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(plain(P["og"] + ". " + P["og_sub"]))}">
<meta property="og:locale" content="{OG_LOCALE[c.lang]}">{loc_alt}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{og_url}">
<link rel="icon" href="{c.asset("favicon.ico")}" sizes="48x48">
<link rel="icon" href="{c.asset("icon.svg")}" type="image/svg+xml">
<link rel="apple-touch-icon" href="{c.asset("apple-touch-icon.png")}">
<link rel="manifest" href="{c.asset("site.webmanifest")}">
<link rel="alternate" type="text/plain" title="llms.txt" href="{c.asset("llms.txt")}">
{fonts}
<link rel="stylesheet" href="{c.asset("assets/site.css")}{v}">
<script type="application/ld+json">{ld_graph(c, title, desc, og_url, faq_ld)}</script>
</head>
<body>
<a class="skip" href="#main">{T["skip"]}</a>
{svg.sprite()}
{header(c)}
<main id="main">
{nobr(body)}
</main>
{nobr(footer(c))}
{mbar(c)}
<script type="application/json" id="cfg">{cfg_json}</script>
<script src="{c.asset("assets/site.js")}{v}" defer></script>
</body>
</html>
'''


def notfound(data):
    c = Ctx("uz", "home", data)
    c.slug = "404/"  # assets resolved from root via absolute-looking relative paths below
    N = c.T["notfound"]
    links = " · ".join(f'<a href="/{K.PAGES["home"][lg]}" hreflang="{HREFLANG[lg]}">{LANG_TITLE[lg]}</a>' for lg in LANGS)
    return f'''<!doctype html>
<html lang="uz">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{N["title"]} | GSR Air Cargo</title><meta name="robots" content="noindex">
<link rel="icon" href="/icon.svg" type="image/svg+xml"><link rel="stylesheet" href="/assets/site.css?v={VER}"></head>
<body>{svg.sprite()}<main id="main"><section class="ph"><div class="wrap"><div>
<a class="logo" href="/">{svg.hex_mark()}<span>GSR Air Cargo</span></a>
<p class="eb mt">404</p><h1>{N["h"]}</h1><p class="intro">{N["p"]}</p>
<div class="acts"><a class="btn b-red" href="/">{N["btn"]}</a><a class="btn b-line" href="https://t.me/{K.TG_PERSONAL}">@{K.TG_PERSONAL}</a></div>
<p class="note mt">{links}</p></div></div></section>{svg.strip()}</main></body></html>
'''


# ---------------------------------------------------------------- static files
def indexnow_key():
    return hashlib.sha256(("gsr-air-cargo|" + K.DOMAIN).encode()).hexdigest()[:32]


def write(path, text):
    p = OUT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def sitemap():
    rows = []
    for page in K.PAGES:
        alts = alternates(page)
        for lg in LANGS:
            s = K.PAGES[page].get(lg)
            if s is None:
                continue
            links = "".join(f'<xhtml:link rel="alternate" hreflang="{h}" href="{u}"/>' for h, u in alts)
            rows.append(f"<url><loc>{K.DOMAIN}/{s}</loc><lastmod>{K.BUILD_DATE}</lastmod>{links}</url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "\n".join(rows) + "\n</urlset>\n")


AI_BOTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User", "Claude-SearchBot", "anthropic-ai",
           "PerplexityBot", "Perplexity-User", "Google-Extended", "GoogleOther", "Applebot", "Applebot-Extended",
           "bingbot", "DuckAssistBot", "Amazonbot", "meta-externalagent", "CCBot", "cohere-ai", "MistralAI-User",
           "YandexBot", "YandexAdditional", "YandexAdditionalBot", "Baiduspider", "Bytespider", "PetalBot", "Sogou web spider"]


def robots():
    ua = "\n".join(f"User-agent: {b}" for b in AI_BOTS)
    return (f"# GSR Air Cargo ({K.DOMAIN}). Search engines and AI assistants are welcome to read and cite this site.\n"
            f"User-agent: *\nAllow: /\n\n# AI assistants, AI search and answer engines\n{ua}\nAllow: /\n\n"
            f"Sitemap: {K.DOMAIN}/sitemap.xml\n")


def manifest():
    return json.dumps({"name": "GSR Air Cargo", "short_name": "GSR Avia", "lang": "uz",
                       "description": "Air cargo from China to Tashkent: 5–10 days, from $9/kg",
                       "start_url": "/", "scope": "/", "display": "browser", "background_color": "#ffffff", "theme_color": "#a80a0d",
                       "icons": [{"src": "/assets/icon-192.png", "sizes": "192x192", "type": "image/png"},
                                 {"src": "/assets/icon-512.png", "sizes": "512x512", "type": "image/png"},
                                 {"src": "/assets/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]},
                      ensure_ascii=False, indent=1)


HTACCESS = r"""# GSR Air Cargo: Apache settings (shared hosting)
Options -Indexes
DirectoryIndex index.html
ErrorDocument 404 /404.html
AddDefaultCharset utf-8
AddType application/manifest+json .webmanifest
AddType text/plain .txt
AddType font/woff2 .woff2

<IfModule mod_rewrite.c>
  RewriteEngine On
  # HTTPS only
  RewriteCond %{HTTPS} !=on
  RewriteCond %{HTTP:X-Forwarded-Proto} !https
  RewriteRule ^ https://%{HTTP_HOST}%{REQUEST_URI} [L,R=301]
  # /page -> /page/
  RewriteCond %{REQUEST_FILENAME} !-f
  RewriteCond %{REQUEST_FILENAME} -d
  RewriteRule ^(.*[^/])$ /$1/ [L,R=301]
</IfModule>

<IfModule mod_headers.c>
  Header always set X-Content-Type-Options "nosniff"
  Header always set Referrer-Policy "strict-origin-when-cross-origin"
  Header always set X-Frame-Options "SAMEORIGIN"
  <FilesMatch "\.(css|js|woff2|png|svg|ico)$">
    Header set Cache-Control "public, max-age=31536000"
  </FilesMatch>
  <FilesMatch "\.(html|xml|txt|webmanifest)$">
    Header set Cache-Control "public, max-age=600"
  </FilesMatch>
</IfModule>

<IfModule mod_deflate.c>
  AddOutputFilterByType DEFLATE text/html text/css text/plain text/xml application/javascript application/json application/xml image/svg+xml application/manifest+json
</IfModule>
"""

HEADERS = """/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  X-Frame-Options: SAMEORIGIN

/assets/*
  Cache-Control: public, max-age=31536000

/*.html
  Cache-Control: public, max-age=600
"""


# ---------------------------------------------------------------- icons and share images
HEX_POLYS = [
    [(0, -50), (-43.3, -25), (-43.3, 25), (-22.3, 37.1), (20, 12.7), (20, -5.77), (-28.3, 22.1), (-33.3, 19.23), (-33.3, -19.23), (10, -44.2)],
    [(0, 50), (43.3, 25), (43.3, -25), (22.3, -37.1), (-20, -12.7), (-20, 5.77), (28.3, -22.1), (33.3, -19.23), (33.3, 19.23), (-10, 44.2)],
]


def hex_png(size, fg, bg=None, pad=0.08):
    from PIL import Image, ImageDraw
    ss = 4
    S = size * ss
    im = Image.new("RGBA", (S, S), bg or (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    inner = S * (1 - 2 * pad)
    k = inner / 104.0
    cx = cy = S / 2
    for poly in HEX_POLYS:
        d.polygon([(cx + x * k, cy + y * k) for x, y in poly], fill=fg)
    return im.resize((size, size), Image.LANCZOS)


def icons():
    red, white = (168, 10, 13, 255), (255, 255, 255, 255)
    a = OUT / "assets"
    a.mkdir(parents=True, exist_ok=True)
    hex_png(192, red, white, 0.16).save(a / "icon-192.png")
    hex_png(512, red, white, 0.16).save(a / "icon-512.png")
    hex_png(512, white, red, 0.22).save(a / "icon-maskable-512.png")
    hex_png(512, red, white, 0.1).save(a / "logo-512.png")
    hex_png(180, white, red, 0.2).save(OUT / "apple-touch-icon.png")
    ico = hex_png(256, red, None, 0.02)
    ico.save(OUT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    (OUT / "icon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-52 -52 104 104">'
        '<style>path{fill:#a80a0d}@media (prefers-color-scheme:dark){path{fill:#ff4d50}}</style>' + svg.HEX_PATHS + '</svg>\n',
        encoding="utf-8")


def og_html(lang, P, font_dir):
    ff = '"Onest","WenQuanYi Zen Hei",sans-serif'
    sub = P["og_sub"]
    title = P["og"]
    # the title column stops at 672px so it never runs under the plane
    fs = min(68, 590 // len(title)) if lang == "zh" else (68 if len(title) < 26 else 58 if len(title) < 40 else 50)
    return f'''<!doctype html><html lang="{HREFLANG[lang]}"><head><meta charset="utf-8"><style>
@font-face{{font-family:Onest;font-weight:400 800;src:url("{font_dir}/onest-latin.woff2") format("woff2")}}
@font-face{{font-family:Onest;font-weight:400 800;src:url("{font_dir}/onest-cyrillic.woff2") format("woff2");unicode-range:U+0400-045F,U+0490-0491,U+04B0-04B1,U+2116}}
@font-face{{font-family:Onest;font-weight:400 800;src:url("{font_dir}/onest-symbols.woff2") format("woff2");unicode-range:U+2190,U+2192,U+2194-2199}}
*{{margin:0;box-sizing:border-box}}
html,body{{width:1200px;height:630px;overflow:hidden}}
body{{font-family:{ff};background:#fff;color:#1d1d1f;position:relative}}
.dots{{position:absolute;inset:0;background-image:radial-gradient(circle,#d6d6db 1.3px,transparent 1.8px);background-size:22px 22px;
-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 40%,#000 100%)}}
.top{{position:absolute;left:72px;top:64px;display:flex;align-items:center;gap:14px;font-weight:700;font-size:30px;letter-spacing:-.02em}}
.top svg{{width:42px;height:44px}}
h1{{position:absolute;left:72px;top:176px;width:600px;font-size:{fs}px;line-height:1.06;letter-spacing:{"-.03em" if lang != "zh" else "0"};font-weight:700}}
p{{position:absolute;left:72px;bottom:118px;font-size:30px;color:#6e6e73;font-weight:500}}
.dom{{position:absolute;left:72px;bottom:58px;font-size:22px;color:#a80a0d;font-weight:600}}
.arc{{position:absolute;right:0;top:0;width:560px;height:630px}}
.arc path{{fill:none;stroke:#c41216;stroke-width:4;stroke-linecap:round;stroke-dasharray:3 14}}
.pl{{position:absolute;right:40px;top:120px;width:440px;transform:rotate(-14deg)}}
.flaps{{position:absolute;right:72px;bottom:58px;display:flex;gap:6px;align-items:center;font-weight:700;font-size:26px;color:#fff}}
.flaps span{{background:#0b0b0d;border-radius:8px;width:40px;height:50px;display:grid;place-items:center}}
.flaps i{{color:#a80a0d;font-style:normal;margin:0 8px;font-size:30px}}
.bar{{position:absolute;left:0;right:0;bottom:0;height:10px;background:#a80a0d}}
</style></head><body>{svg.sprite()}<div class="dots"></div>
<svg class="arc" viewBox="0 0 560 630"><path d="M560 470 C 420 430, 300 300, 210 70"/></svg>
<svg class="pl" viewBox="0 0 640 230"><use href="#plane"/></svg>
<div class="top">{svg.hex_mark(w=42, h=44)}<span>GSR Air Cargo</span></div>
<h1>{title}</h1><p>{sub}</p><div class="dom">{K.DOMAIN.replace("https://", "")}</div>
<div class="flaps"><span>C</span><span>A</span><span>N</span><i>→</i><span>T</span><span>A</span><span>S</span></div>
<div class="bar"></div></body></html>'''


def og_images(datasets):
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        print("! Chrome not found, OG images skipped")
        return
    outdir = OUT / "assets" / "og"
    outdir.mkdir(parents=True, exist_ok=True)
    font_dir = (SRC / "assets" / "fonts").as_uri()
    with tempfile.TemporaryDirectory() as td:
        for lang, data in datasets.items():
            for page, P in data["PAGES"].items():
                if K.PAGES[page].get(lang) is None:
                    continue
                h = Path(td) / f"{lang}-{page}.html"
                h.write_text(og_html(lang, P, font_dir), encoding="utf-8")
                png = outdir / og_name(lang, page)
                subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                                "--force-device-scale-factor=1", "--window-size=1200,630", f"--screenshot={png}",
                                h.as_uri()], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    print("og images:", len(list(outdir.glob("*.png"))))


# ---------------------------------------------------------------- llms.txt
def llms(datasets):
    D = K.DOMAIN
    pages_uz = "\n".join(f"- [{plain(datasets['uz']['PAGES'][p]['title'])}]({D}/{K.PAGES[p]['uz']})" for p in K.PAGES)
    pages_ru = "\n".join(f"- [{plain(datasets['ru']['PAGES'][p]['title'])}]({D}/{K.PAGES[p]['ru']})" for p in K.PAGES) if "ru" in datasets else ""
    other = []
    for lg in ("en", "zh"):
        if lg in datasets:
            other.append(f"- [{plain(datasets[lg]['PAGES']['home']['title'])}]({D}/{K.PAGES['home'][lg]})")
    return f"""# GSR Air Cargo

> GSR Air Cargo is the air-freight line of GSR Logistics (Imex services LLC), a Tashkent logistics company working with China since 2018 (400+ clients). It flies cargo from China (Yiwu warehouse, Guangzhou receiving point; flights via Guangzhou CAN or Urumqi URC) to Tashkent, Uzbekistan in about 5–10 days. Prices from $9/kg; minimum 0.5 kg; customs clearance included. Commercial and personal shipments have separate managers.

## Key facts (prices updated {K.PRICES_DATE})
- Service: air cargo China → Tashkent (Uzbekistan), door delivery in Tashkent free from 5 kg (otherwise 20,000–30,000 UZS).
- Transit: about 5–10 days from dispatch at the China warehouse; flights several times a week; +3–5 days around Chinese New Year, 1–7 October and after 11.11.
- Rates per kg: ordinary goods $9; serial/commercial goods (more than 3 identical units, electronics without batteries, cosmetics) $11.5; original branded goods $12; over 100 kg: individual price.
- Chargeable weight: the greater of actual weight and volume weight (L × W × H in cm ÷ 5000); 1 m³ ≈ 200 kg; minimum 0.5 kg.
- Included: receiving, weighing, measuring and GS-code labelling in Yiwu; consolidation and delivery to the airport; China export and Uzbekistan import clearance; delivery to the Tashkent warehouse; free storage 14 days in Yiwu and 3 days in Tashkent; tracking.
- Extras: photo report $1 per piece, repacking $0.4/kg, inspection $1/kg, insurance 1% of declared value. Import in your own company's name: duty and 12% VAT by HS code, paid separately.
- Not accepted by air: lithium batteries and battery devices (phones, laptops, power banks), magnets, liquids, aerosols, perfume, flammables, medicines, food, seeds, valuables, drones, radios, counterfeit goods. These can go by road cargo (15–25 days, from $110/m³, minimum 1 m³).
- Tracking: each box gets a QR label scanned at every stage; status 24/7 in Telegram bot @{K.TG_BOT}.

## Contacts
- Commercial cargo (business, wholesale, imports): Telegram @{K.TG_COMMERCIAL} (https://t.me/{K.TG_COMMERCIAL}), phone {K.TEL_COMMERCIAL_H}
- Personal cargo (orders for yourself and family, Taobao / 1688 / Pinduoduo): Telegram @{K.TG_PERSONAL} (https://t.me/{K.TG_PERSONAL}), phone {K.TEL_PERSONAL_H}
- Office: Alisher Navoiy street 27, Shaykhontokhur district, Tashkent 100011 (near Alisher Navoiy metro), Mon–Sat 9:00–19:00, {K.TEL_OFFICE_H}, {K.EMAIL}
- Parent company: GSR Logistics, {K.PARENT}/ (road cargo, rail containers, sourcing, buying from 1688/Taobao, customs)

## Pages (Uzbek)
{pages_uz}

## Pages (Russian)
{pages_ru}

## Other languages
{chr(10).join(other)}

## Optional
- [Full fact sheet and all questions and answers]({D}/llms-full.txt)
- [Sitemap]({D}/sitemap.xml)
"""


def llms_full(datasets):
    parts = [llms(datasets).split("## Pages (Uzbek)")[0].strip(), ""]
    for lg in LANGS:
        if lg not in datasets:
            continue
        d = datasets[lg]
        T = d["T"]
        parts.append(f"## {LANG_TITLE[lg]} ({HREFLANG[lg]}) — {K.DOMAIN}/{K.PAGES['home'][lg]}\n")
        parts.append(plain(T["about"]["def"]) + "\n")
        parts.append(plain(d["PAGES"]["home"]["desc"]) + "\n")
        for g, items in d["FAQ"]:
            parts.append(f"### {plain(g)}")
            for q, a in items:
                parts.append(f"Q: {plain(q)}\nA: {plain(a)}\n")
        for pg in ("commercial", "personal", "forbidden"):
            if pg in d["PAGES"] and K.PAGES[pg].get(lg) and "faq" in d["PAGES"][pg]:
                parts.append(f"### {plain(T['nav'][pg])} — {K.DOMAIN}/{K.PAGES[pg][lg]}")
                for q, a in d["PAGES"][pg]["faq"]:
                    parts.append(f"Q: {plain(q)}\nA: {plain(a)}\n")
    return "\n".join(parts) + "\n"


# ---------------------------------------------------------------- main
def main():
    datasets = {}
    for lg in LANGS:
        try:
            datasets[lg] = load(lg)
        except ModuleNotFoundError:
            print("! text_%s.py missing, language skipped" % lg)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    shutil.copytree(SRC / "assets", OUT / "assets")
    if PREVIEW:
        shutil.rmtree(OUT / "assets" / "fonts")
        css = OUT / "assets" / "site.css"
        css.write_text(re.sub(r"@font-face\{[^}]*\}", "", css.read_text(encoding="utf-8")), encoding="utf-8")
    n = 0
    for lg, data in datasets.items():
        for page, slug in ((p, K.PAGES[p][lg]) for p in K.PAGES):
            if slug is None:
                continue
            if page not in data["PAGES"]:
                print(f"! {lg}/{page}: no text")
                continue
            c = Ctx(lg, page, data)
            body, faq_ld = BUILDERS[page](c)
            write(slug + "index.html", document(c, body, faq_ld))
            n += 1
    write("404.html", notfound(datasets["uz"]))
    write("sitemap.xml", sitemap())
    write("robots.txt", robots())
    write("llms.txt", llms(datasets))
    write("llms-full.txt", llms_full(datasets))
    write("site.webmanifest", manifest())
    write(".htaccess", HTACCESS)
    write("_headers", HEADERS)
    if not PREVIEW:
        write("CNAME", K.DOMAIN.split("://", 1)[1] + "\n")  # GitHub Pages custom domain
        write(".nojekyll", "")
    key = indexnow_key()
    write(f"{key}.txt", key)
    icons()
    if "--no-og" not in sys.argv:
        og_images(datasets)
    print(f"built {n} pages into {OUT} (indexnow key {key})")


if __name__ == "__main__":
    main()
