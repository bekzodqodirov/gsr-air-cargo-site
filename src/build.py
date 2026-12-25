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
ANCHOR = {"home": "#top", "commercial": "#bulk", "prices": "#prices", "calc": "#calculator",
          "forbidden": "#restrictions", "faq": "#faq", "contacts": "#contacts", "yiwu": "#warehouses", "guangzhou": "#warehouses"}
HEADER_NAV = {"uz": ["commercial", "prices", "forbidden", "faq", "contacts"],
              "ru": ["commercial", "prices", "forbidden", "faq", "contacts"],
              "en": ["commercial", "prices", "calc", "forbidden", "faq", "contacts"],
              "zh": ["commercial", "prices", "calc", "forbidden", "faq", "contacts"]}
MENU_NAV = {"uz": ["home", "commercial", "prices", "forbidden", "faq", "contacts", "yiwu", "guangzhou"],
            "ru": ["home", "commercial", "prices", "forbidden", "faq", "contacts", "yiwu", "guangzhou"],
            "en": ["commercial", "prices", "calc", "forbidden", "faq", "contacts"],
            "zh": ["commercial", "prices", "calc", "forbidden", "faq", "contacts"]}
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
    rate = rate_from(mod.T, lang)   # "8,5 $/kg dan" once the owner sets TIERS, else "so'rov bo'yicha"

    def f(s):
        for k, v in TOK.items():
            s = s.replace(k, v)
        s = s.replace("%RATE%", rate)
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

    def tg(self, text=None):
        t = self.T["hello"] if text is None else text
        return "https://t.me/" + K.TG_COMMERCIAL + ("?text=" + urllib.parse.quote(t) if t else "")

    def small_url(self):
        """Parent site's air cargo page: where small parcels (under MIN_KG) go."""
        return K.PARENT + K.P["avia"][self.lang if self.lang in ("uz", "ru", "en") else "en"]


def a_tg(c, cls, label=None, two=False):
    T = c.T
    if two:
        return (f'<a class="btn {cls} b-two" href="{esc(c.tg())}" target="_blank" rel="noopener">'
                f'{ic("tg")}<span>{T["btn_tg_short"]}</span><small>@{K.TG_COMMERCIAL}</small></a>')
    return f'<a class="btn {cls}" href="{esc(c.tg())}" target="_blank" rel="noopener">{ic("tg")}{label or T["btn_tg"]}</a>'


def a_tel(c, cls, label=None, two=False, tel=K.TEL_COMMERCIAL, telh=K.TEL_COMMERCIAL_H):
    if two:
        return (f'<a class="btn {cls} b-two" href="tel:{tel}">{ic("phone")}<span>{c.T["btn_call"]}</span><small>{telh}</small></a>')
    return f'<a class="btn {cls}" href="tel:{tel}">{ic("phone")}{label or telh}</a>'


def acts_main(c, cls1="b-red", cls2="b-line"):
    """The two main actions everywhere: Telegram to the manager, and a phone call."""
    return a_tg(c, cls1, two=True) + a_tel(c, cls2, two=True)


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


# ---------------------------------------------------------------- numbers and tariffs
MONTHS = {"uz": ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"],
          "ru": ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"],
          "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]}


def num(v, lang):
    """1000 -> '1 000' (uz, ru), '1,000' (en), '1000' (zh); 8.5 -> '8,5' (uz, ru), '8.5' (en, zh)."""
    s = f"{v:,.2f}".rstrip("0").rstrip(".")
    if lang in ("uz", "ru"):
        return s.replace(",", " ").replace(".", ",")
    return s.replace(",", "") if lang == "zh" else s


def human_date(iso, lang):
    y, m, d = (int(x) for x in iso.split("-"))
    if lang == "uz":
        return f"{y}-yil {d}-{MONTHS['uz'][m - 1]}"
    if lang == "ru":
        return f"{d} {MONTHS['ru'][m - 1]} {y} года"
    if lang == "zh":
        return f"{y} 年 {m} 月 {d} 日"
    return f"{d} {MONTHS['en'][m - 1]} {y}"


def min_rate(k):
    return min(r[k] for _, r in K.TIERS)


def rate_from(T, lang, k="o"):
    """'8,5 $/kg dan' from the cheapest tier, or 'so'rov bo'yicha' while the owner has not set rates."""
    TT = T["tariff"]
    return TT["from_rate"].format(r=num(min_rate(k), lang)) if K.TIERS else TT["ask"]


def tier_labels(c):
    TT = c.T["tariff"]
    out = []
    for i, (a, _) in enumerate(K.TIERS):
        if i + 1 < len(K.TIERS):
            out.append(TT["rng"].format(a=num(a, c.lang), b=num(K.TIERS[i + 1][0] - 1, c.lang)))
        else:
            out.append(TT["from"].format(a=num(a, c.lang)))
    return out


def rate_html(c, v):
    return f'{num(v, c.lang)} <small>{c.T["tariff"]["unit"]}</small>'


def tariff_table(c, hl=None):
    TT = c.T["tariff"]
    body = []
    for i, (name, sub, k) in enumerate(TT["rows"]):
        cls = ' class="hl"' if hl == i else ""
        if K.TIERS:
            cells = "".join(f'<td class="p">{rate_html(c, r[k])}</td>' for _, r in K.TIERS)
        else:   # prices on request (owner, 2026-12-25): the cell asks the manager, with this goods type filled in
            cells = (f'<td class="p"><a class="more ask" href="{esc(c.tg(TT["ask_msg"].format(cat=name)))}" target="_blank" '
                     f'rel="noopener">{TT["ask_link"]}</a></td>')
        body.append(f'<tr{cls}><td><b>{name}</b><span>{sub}</span></td>{cells}</tr>')
    if K.TIERS and len(K.TIERS) > 1:
        heads = "".join(f'<th scope="col" class="p">{h}</th>' for h in tier_labels(c))
    else:
        heads = f'<th scope="col" class="p">{TT["th"][1]}</th>'
    return (f'<div class="tw"><table class="tbl"><thead><tr><th scope="col">{TT["th"][0]}</th>{heads}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def tariff_note(c):
    TT = c.T["tariff"]
    if K.TIERS:
        return TT["note"] + (c.sp + TT["upd"].format(d=human_date(K.TIERS_DATE, c.lang)) if K.TIERS_DATE else "")
    return TT["note"] + c.sp + TT["ask_note"]


def tariff_summary(c, extra=True):
    """Rows for side panels: minimum batch, price per goods category, chargeable weight rule, transit."""
    TT = c.T["tariff"]
    rows = [(TT["min_l"], TT["min_v"])]
    rows += [(name, rate_from(c.T, c.lang, k)) for name, _, k in TT["rows"]]
    if extra:
        rows += [(TT["vol_l"], TT["vol_v"]), (TT["eta_l"], TT["eta_v"])]
    return rows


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
    parent = (f'<li><a href="{K.FTL}{K.FTL_P[c.lang]}">{F["ftl"]}</a></li>' +
              "".join(f'<li><a href="{K.PARENT}{K.P[k][c.lang if c.lang in ("uz", "ru", "en") else "en"]}">{lab}</a></li>'
                      for k, lab in F["parent"]))
    contacts = (f'<li>{T["mgr_short"]}{c.co}<a href="https://t.me/{K.TG_COMMERCIAL}" target="_blank" rel="noopener">@{K.TG_COMMERCIAL}</a></li>'
                f'<li><a href="tel:{K.TEL_COMMERCIAL}">{K.TEL_COMMERCIAL_H}</a></li>'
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
            f'{a_tg(c, "b-red", T["mbar_tg"])}<a class="btn b-line" href="tel:{K.TEL_COMMERCIAL}">{ic("phone")}{T["mbar_call"]}</a></nav>')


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
            f'<div class="acts">{acts_main(c)}</div>'
            f'<p class="hmeta"><a href="#calculator">{P["calc_link"]}</a> · {T["office_l"]}{c.co}'
            f'<a href="tel:{K.TEL_OFFICE}">{K.TEL_OFFICE_H}</a> · {T["hours"]}</p>'
            f'<p class="hsmall">{T["small_q"]} <a href="{c.small_url()}" rel="noopener">{T["small_a"]}</a></p></div>'
            f'<div class="h-b">{board(c)}</div>'
            f'<div class="h-s"><div class="sky">{svg.sky("d", L)}{svg.sky("t", L)}{svg.sky("m", L)}</div></div>'
            f'</div></section>')


def stats(c):
    items = "".join(f'<div class="stat"><b>{v}<small>{u}</small></b><span>{d}</span></div>' for v, u, d in c.T["stats"])
    return f'<div class="stats" role="region" aria-label="{c.ui["stats"]}"><div class="sgrid">{items}</div></div>'


def offer_section(c):
    """Who the site is for: one dark card for bulk batches, one small card that sends small parcels to the parent site."""
    P, T = c.P, c.T
    D, S = T["offer"], T["small"]
    prices = "".join(f'<div><b>{a}</b><span>{b}</span></div>' for a, b in D["prices"])
    big = (f'<article class="aud dk" aria-labelledby="bulk-h">'
           f'<div class="atop"><div><p class="atag">{D["tag"]}</p><h3 id="bulk-h">{D["h"]}</h3><p class="lead">{D["lead"]}</p></div>'
           f'<span class="aico">{ic("plane")}</span></div>'
           f'{ck(D["items"])}<div class="aprice">{prices}</div>'
           f'<div class="who"><p class="h">{T["mgr_c"]}<b>@{K.TG_COMMERCIAL}</b>{K.TEL_COMMERCIAL_H}</p>'
           f'<div class="acts">{a_tg(c, "b-white")}{a_tel(c, "b-ghost", T["btn_call"])}</div></div>'
           f'{more(c, "commercial", D["more"])}</article>')
    small = (f'<aside class="aud sm" aria-labelledby="small-h"><div class="atop"><div><p class="atag">{S["tag"]}</p>'
             f'<h3 id="small-h">{S["h"]}</h3><p class="lead">{S["lead"]}</p></div><span class="aico">{ic("box")}</span></div>'
             f'{ck(S["items"], "xl")}'
             f'<div class="acts"><a class="btn b-line" href="{c.small_url()}" rel="noopener">{S["btn"]}</a></div></aside>')
    return band(sh(P["duo_eb"], P["duo_h"], P["duo_intro"], hid="duo-h") + f'<div class="duo duo-x">{big}{small}</div>',
                sid="bulk", label="duo-h")


def incl_panel(c):
    I, E = c.T["incl"], c.T["extra"]
    dl = "".join(f'<dt>{n}{f"<span>{s}</span>" if s else ""}</dt><dd>{p}</dd>' for n, s, p in E["items"])
    return f'<div class="panel"><h3>{I["h"]}</h3>{ck(I["items"])}<h3 class="mt">{E["h"]}</h3><dl class="dl">{dl}</dl></div>'


def prices_section(c, eb, h, intro, more_html="", cls="alt"):
    return band(sh(eb, h, intro, more_html, hid="prices-h") +
                f'<div class="two w"><div>{tariff_table(c)}<p class="note mt">{tariff_note(c)}</p></div>{incl_panel(c)}</div>',
                cls, "prices", "prices-h")


def seg(name, opts, checked, label_id):
    out = []
    for o in opts:
        v, lab = o[0], o[1]
        sm = f"<small>{o[2]}</small>" if len(o) > 2 and o[2] else ""
        ch = " checked" if v == checked else ""
        out.append(f'<label><input type="radio" name="{name}" value="{v}"{ch}><span>{lab}{sm}</span></label>')
    return f'<fieldset class="seg" aria-labelledby="{label_id}">' + "".join(out) + "</fieldset>"


CALC_DEFAULTS = {"kg": "350", "n": "12", "L": "60", "W": "50", "H": "40", "val": "5000"}


def calculator(c):
    C = c.T["calc"]
    d = CALC_DEFAULTS
    cats = [(k, lab, (rate_from(c.T, c.lang, k) if K.TIERS else sub)) for k, lab, sub in C["cat"]]

    def inp(i, val, unit, mode="decimal", aria=None, lab=None):
        a = f' aria-label="{esc(aria)}"' if aria else ""
        lb = f'<label class="fl" for="{i}">{lab}</label>' if lab else ""
        return (f'<div>{lb}<div class="inp"><input id="{i}" name="{i}" type="text" inputmode="{mode}" value="{val}" '
                f'autocomplete="off"{a}><em>{unit}</em></div></div>')

    def chk(i, pair, on=False):
        return (f'<label class="chk"><input type="checkbox" id="{i}"{" checked" if on else ""}>'
                f'<span>{pair[0]}</span><em>{pair[1]}</em></label>')
    form = (f'<form id="calc" novalidate><div class="mini" id="mini" aria-hidden="true"></div>'
            f'<div class="r2">{inp("kg", d["kg"], C["js"]["kg"], lab=C["kg_l"])}{inp("n", d["n"], C["n_u"], "numeric", lab=C["n_l"])}</div>'
            f'<div><span class="fl" id="dim-l">{C["dim_l"]}</span><div class="r3">'
            f'{inp("L", d["L"], C["cm"], aria=C["L"] + ", " + C["cm"])}{inp("W", d["W"], C["cm"], aria=C["W"] + ", " + C["cm"])}'
            f'{inp("H", d["H"], C["cm"], aria=C["H"] + ", " + C["cm"])}</div>'
            f'<p class="hint">{C["L"]} × {C["W"]} × {C["H"]}. {C["dim_hint"]}</p></div>'
            f'<div><span class="fl" id="cat-l">{C["cat_l"]}</span>{seg("cat", cats, "o", "cat-l")}</div>'
            f'<div><span class="fl" id="ex-l">{C["ex_l"]}</span><fieldset class="chks" aria-labelledby="ex-l">'
            f'{chk("xph", C["ph"])}{chk("xrp", C["rp"])}{chk("xck", C["ck"])}{chk("xin", C["in"])}'
            f'<div id="valbox" hidden>{inp("val", d["val"], "$", lab=C["val_l"])}</div></fieldset></div>'
            f'<div><button type="button" class="btn b-line" id="rs">{C["reset"]}</button></div></form>')
    res = (f'<div class="res" aria-live="polite"><span class="k" id="resk">{C["res_k"]}</span>'
           f'<output class="tot" id="tot" for="kg n L W H">—</output><span class="eta" id="eta"></span>'
           f'<dl id="br"></dl><p class="tip" id="tip"></p>'
           f'<div class="acts"><a class="btn b-white" id="go" href="{esc(c.tg())}" target="_blank" rel="noopener">{ic("tg")}<span>{C["go"]}</span></a></div>'
           f'<small>{C["small"]}</small></div>')
    return f'<div class="calc">{form}{res}</div>'


def calc_section(c, eb, h, intro, cls=""):
    return band(sh(eb, h, intro, hid="calc-h") + calculator(c), cls, "calculator", "calc-h")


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
                f'<a class="more" href="{K.PARENT}{K.P["avto"][lang]}">{M["link"]}</a>'
                f'<a class="more" href="{K.FTL}{K.FTL_P[c.lang]}">{M["link_ftl"]}</a></div></div>', cls, "compare", "cmp-h")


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
            f'<div><label class="fl" for="nm">{L["nm"]}</label><div class="inp"><input id="nm" name="nm" autocomplete="name"></div></div>'
            f'<div><label class="fl" for="co">{L["co"]}</label><div class="inp"><input id="co" name="co" autocomplete="organization"></div></div>'
            f'<div><label class="fl" for="ph">{L["ph"]}</label><div class="inp"><input id="ph" name="ph" type="tel" autocomplete="tel" placeholder="{L["ph_ph"]}"></div></div>'
            f'<div><label class="fl" for="cg">{L["cg"]}</label><textarea id="cg" name="cg" rows="3" placeholder="{esc(L["cg_ph"])}"></textarea></div>'
            f'<button class="btn b-red" type="submit">{ic("tg")}{L["submit"]}</button>'
            f'<p class="note">{L["note"]}</p>'
            f'<div class="sent" id="sent" aria-live="polite"><p>{L["sent"]}</p><pre id="msg"></pre>'
            f'<div class="acts"><a class="btn b-red" id="lgo" href="https://t.me/{K.TG_COMMERCIAL}" target="_blank" rel="noopener">{ic("tg")}<span>{L["open"]}</span></a>'
            f'<button type="button" class="btn b-line" id="lcp">{L["copy"]}</button></div></div></form>')


def mgr_cards(c):
    T = c.T
    return (f'<div class="mgrs"><div class="mgr"><span class="l">{ic("brief")}{T["mgr_c"]}</span>'
            f'<a class="h" href="https://t.me/{K.TG_COMMERCIAL}" target="_blank" rel="noopener">@{K.TG_COMMERCIAL}</a>'
            f'<a class="p" href="tel:{K.TEL_COMMERCIAL}">{K.TEL_COMMERCIAL_H}</a>'
            f'<div class="acts">{a_tg(c, "b-white")}{a_tel(c, "b-ghost", T["btn_call"])}</div></div></div>')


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
            f'<div class="acts">{acts_main(c, "b-white", "b-ghost")}</div></div></section>')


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
    out = [hero_home(c), stats(c), offer_section(c),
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
    return "".join(out), items


def mgr_note(c):
    T = c.T
    return (f'<p class="note mt">{T["mgr_c"]}{c.co}<a href="https://t.me/{K.TG_COMMERCIAL}" target="_blank" rel="noopener">@{K.TG_COMMERCIAL}</a>, '
            f'<a href="tel:{K.TEL_COMMERCIAL}">{K.TEL_COMMERCIAL_H}</a></p>')


def page_commercial(c):
    P, T = c.P, c.T
    aside = f'<aside class="panel"><h2 class="h3">{P["aside_h"]}</h2>{dl_rows(tariff_summary(c, extra=False))}{mgr_note(c)}</aside>'
    out = [page_hero(c, aside, acts_main(c)),
           band(sh(P["who_eb"], P["who_h"], hid="who-h") + cards(P["who"]), "", "who", "who-h"),
           band(sh(P["tar_eb"], P["tar_h"], P["tar_intro"], hid="tar-h") +
                f'<div class="two w"><div>{tariff_table(c, hl=1)}<p class="note mt">{tariff_note(c)}</p></div>'
                f'<div class="panel"><h3>{P["ex_h"]}</h3><p>{P["ex"]}</p></div></div>', "alt", "prices", "tar-h"),
           band(sh(P["doc_eb"], P["doc_h"], hid="doc-h") +
                f'<div class="two"><div class="panel"><h3>{P["doc_a_h"]}</h3><p>{P["doc_a"]}</p></div>'
                f'<div class="panel"><h3>{P["doc_b_h"]}</h3>{ck(P["doc_b"])}<p class="note mt">{P["doc_b_note"]}</p></div></div>',
                "", "customs", "doc-h"),
           band(sh(P["prep_eb"], P["prep_h"], hid="prep-h") + cards(P["prep"]), "alt", "china", "prep-h"),
           calc_section(c, T["nav"]["prices"], c.PG["home"]["calc_h"], c.PG["home"]["calc_intro"]),
           faq_section(c, P["faq_eb"], P["faq_h"], P["faq"], more(c, "faq", T["more_faq"])),
           cta_band(c, T["cta_c"]["h"], T["cta_c"]["p"])]
    return "".join(out), P["faq"]


def page_prices(c):
    P, T = c.P, c.T
    aside = f'<aside class="panel"><h2 class="h3">{P["aside_h"]}</h2>{dl_rows(tariff_summary(c))}</aside>'
    a, b = P["box_a"], P["box_b"]
    boxes = (f'<div class="panel"><h3>{T["calc"]["js"]["charge"]}</h3><dl class="dl">'
             f'<dt>{a[0]}<span>{a[1]}</span></dt><dd>{a[2]}</dd><dt>{b[0]}<span>{b[1]}</span></dt><dd>{b[2]}</dd></dl>'
             f'<p class="note mt">{P["box_note"]}</p></div>')
    out = [page_hero(c, aside, acts_main(c)),
           band(sh(P["tar_eb"], P["tar_h"], hid="tar-h") +
                f'<div class="two w"><div>{tariff_table(c)}<p class="note mt">{tariff_note(c)}</p></div>{incl_panel(c)}</div>',
                "", "prices", "tar-h"),
           band(sh(P["vw_eb"], P["vw_h"], hid="vw-h") + f'<div class="two w"><div class="prose">{P["vw"]}</div>{boxes}</div>',
                "alt", "volume", "vw-h"),
           band(sh(P["cus_eb"], P["cus_h"], hid="cus-h") +
                f'<div class="two"><div class="panel"><h3>{P["cus_a_h"]}</h3><p>{P["cus_a"]}</p></div>'
                f'<div class="panel"><h3>{P["cus_b_h"]}</h3><p>{P["cus_b"]}</p></div>'
                f'<div class="panel"><h3>{P["sea_h"]}</h3><p>{P["sea"]}</p></div>'
                f'<div class="panel"><h3>{P["pay_h"]}</h3><p>{P["pay"]}</p></div></div>', "", "customs", "cus-h"),
           calc_section(c, P["calc_eb"], P["calc_h"], P["calc_intro"], "alt"),
           faq_section(c, c.PG["home"]["faq_eb"], c.FAQ[0][0], c.FAQ[0][1], more(c, "faq", T["more_faq"]), ""),
           cta_band(c, T["cta"]["h"], T["cta"]["p"])]
    return "".join(out), c.FAQ[0][1]


def page_forbidden(c):
    P, T = c.P, c.T
    aside = (f'<aside class="panel"><h2 class="h3">{P["aside_h"]}</h2><p>{P["aside_p"]}</p>'
             f'<div class="acts">{a_tg(c, "b-red")}{a_tel(c, "b-line", T["btn_call"])}</div></aside>')
    lang = c.lang if c.lang in ("uz", "ru", "en") else "en"
    out = [page_hero(c, aside, acts_main(c)),
           band(sh(P["list_eb"], P["list_h"], hid="list-h") + nog_grid(P["items"]), "", "restrictions", "list-h"),
           band(sh(P["ok_eb"], P["ok_h"], hid="ok-h") +
                '<ul class="ok">' + "".join(f"<li>{ic('check')}{x}</li>" for x in P["ok"]) + "</ul>", "alt", "allowed", "ok-h"),
           band(f'<div class="two"><div><p class="eb">{P["alt_eb"]}</p><h2 id="alt-h">{P["alt_h"]}</h2></div>'
                f'<div><p class="intro">{P["alt_p"]}</p><a class="more" href="{K.PARENT}{K.P["avto"][lang]}">{P["alt_link"]}</a></div></div>',
                "", "alternative", "alt-h"),
           faq_section(c, P["faq_eb"], P["faq_h"], P["faq"], more(c, "faq", T["more_faq"])),
           cta_band(c, T["cta"]["h"], T["cta"]["p"])]
    return "".join(out), P["faq"]


def mgr_cards_light(c):
    T = c.T
    rows = [(f'{T["mgr_c"]}<span><a href="https://t.me/{K.TG_COMMERCIAL}" target="_blank" rel="noopener">@{K.TG_COMMERCIAL}</a></span>',
             f'<a href="tel:{K.TEL_COMMERCIAL}">{K.TEL_COMMERCIAL_H}</a>'),
            (f'{T["office_l"]}<span>{T["hours"]}</span>', f'<a href="tel:{K.TEL_OFFICE}">{K.TEL_OFFICE_H}</a>')]
    return dl_rows(rows)


def page_faq(c):
    P, T = c.P, c.T
    aside = f'<aside class="panel"><h2 class="h3">{T["nav"]["contacts"]}</h2>{mgr_cards_light(c)}</aside>'
    groups = "".join(f'<h2 class="fgrp">{g}</h2>' + faq_items(items) for g, items in c.FAQ)
    out = [page_hero(c, aside, acts_main(c)),
           band(f'<div class="faq">{groups}</div>', "", "faq"),
           cta_band(c, T["cta"]["h"], T["cta"]["p"])]
    return "".join(out), faq_flat(c)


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
    out = [page_hero(c, aside, acts_main(c)),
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
    out = [page_hero(c, aside, acts_main(c)), first,
           band(sh(P["goods_eb"], P["goods_h"], hid="goods-h") + cards(P["goods"]), "alt", "goods", "goods-h"),
           band(sh(P["st_eb"], P["st_h"], hid="st-h") + stages_bar(stages) + f'<p class="note mt">{T["stages_note"]}</p>',
                "", "route", "st-h"),
           prices_section(c, c.PG["home"]["pr_eb"], c.PG["home"]["pr_h"], c.PG["home"]["pr_intro"], more(c, "prices", T["more_prices"])),
           cta_band(c, T["cta"]["h"], T["cta"]["p"])]
    return "".join(out), None


BUILDERS = {"home": page_home, "commercial": page_commercial, "prices": page_prices,
            "forbidden": page_forbidden, "faq": page_faq, "contacts": page_contacts,
            "yiwu": lambda c: page_route(c, "yiwu"), "guangzhou": lambda c: page_route(c, "guangzhou")}


# ---------------------------------------------------------------- structured data
def hours_spec():
    return {"@type": "OpeningHoursSpecification",
            "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"], "opens": "09:00", "closes": "19:00"}


def offers(c):
    """Bulk air cargo offers. Until the owner sets TIERS there is no price: one offer with the 200 kg minimum and transit."""
    T = c.T
    base = {"eligibleQuantity": {"@type": "QuantitativeValue", "minValue": K.MIN_KG, "unitCode": "KGM"},
            "deliveryLeadTime": {"@type": "QuantitativeValue", "minValue": 5, "maxValue": 10, "unitCode": "DAY"},
            "areaServed": {"@type": "Country", "name": "Uzbekistan"}, "seller": {"@id": ORG_ID}}
    if not K.TIERS:
        return [dict({"@type": "Offer", "name": plain(T["offer"]["h"]), "description": plain(tariff_note(c))}, **base)]
    out = []
    for name, sub, k in T["tariff"]["rows"]:
        specs = []
        for i, (a, r) in enumerate(K.TIERS):
            q = {"@type": "QuantitativeValue", "minValue": a, "unitCode": "KGM"}
            if i + 1 < len(K.TIERS):
                q["maxValue"] = K.TIERS[i + 1][0] - 1
            specs.append({"@type": "UnitPriceSpecification", "price": r[k], "priceCurrency": "USD", "unitCode": "KGM", "unitText": "kg",
                          "referenceQuantity": {"@type": "QuantitativeValue", "value": 1, "unitCode": "KGM"}, "eligibleQuantity": q})
        o = {"@type": "Offer", "name": plain(name), "description": plain(sub),
             "price": f"{min_rate(k):.2f}", "priceCurrency": "USD", "priceSpecification": specs}
        if K.TIERS_DATE:
            o["validFrom"] = K.TIERS_DATE
        out.append(dict(o, **base))
    return out


def ld_org(c):
    T = c.T
    cps = [{"@type": "ContactPoint", "contactType": "sales", "name": plain(T["mgr_c"]), "telephone": K.TEL_COMMERCIAL,
            "url": f"https://t.me/{K.TG_COMMERCIAL}", "availableLanguage": ["uz", "ru"], "areaServed": "UZ", "hoursAvailable": hours_spec()},
           {"@type": "ContactPoint", "contactType": "customer support", "name": plain(T["office_l"]), "telephone": K.TEL_OFFICE,
            "email": K.EMAIL, "availableLanguage": ["uz", "ru", "en", "zh"], "hoursAvailable": hours_spec()}]
    addr = {"@type": "PostalAddress", "streetAddress": "Alisher Navoiy koʻchasi, 27", "addressLocality": "Tashkent",
            "addressRegion": "Toshkent", "postalCode": K.POSTCODE, "addressCountry": "UZ"}
    places = [{"@type": "Place", "name": "GSR receiving warehouse, Yiwu (义乌)",
               "address": {"@type": "PostalAddress", "streetAddress": "荷花南街2255号, 稠江街道", "addressLocality": "义乌市 Yiwu",
                           "addressRegion": "浙江省 Zhejiang", "addressCountry": "CN"}},
              {"@type": "Place", "name": "GSR receiving point, Guangzhou (广州)",
               "address": {"@type": "PostalAddress", "streetAddress": "小罗永宁路89号, 钟落潭镇, 白云区", "addressLocality": "广州市 Guangzhou",
                           "addressRegion": "广东省 Guangdong", "addressCountry": "CN"}}]
    org = {
        "@type": ["Organization", "LocalBusiness"], "@id": ORG_ID, "name": "GSR Air Cargo",
        "alternateName": ["GSR Avia Kargo", "GSR Авиа Карго", "GSR 空运", "GSR Logistics Air Cargo"],
        "slogan": plain(T["offer"]["h"]),
        "description": plain(T["about"]["def"]), "url": K.DOMAIN + "/",
        "logo": {"@type": "ImageObject", "url": K.DOMAIN + "/assets/logo-512.png", "width": 512, "height": 512},
        "image": K.DOMAIN + "/assets/og/uz-home.png",
        "telephone": K.TEL_COMMERCIAL, "email": K.EMAIL, "address": addr,
        "geo": {"@type": "GeoCoordinates", "latitude": K.GEO[0], "longitude": K.GEO[1]},
        "hasMap": K.YANDEX_MAP, "openingHoursSpecification": [hours_spec()],
        "currenciesAccepted": "USD, UZS", "paymentAccepted": "Cash, Bank transfer, Humo, Uzcard, Click, Payme",
        "areaServed": [{"@type": "Country", "name": "Uzbekistan", "sameAs": "https://www.wikidata.org/wiki/Q265"},
                       {"@type": "Country", "name": "China", "sameAs": "https://www.wikidata.org/wiki/Q148"}],
        "knowsLanguage": ["uz", "ru", "en", "zh"], "contactPoint": cps, "location": places,
        "parentOrganization": {"@id": K.PARENT_ORG_ID},
        "makesOffer": {"@id": SVC_ID},
    }
    if K.TIERS:
        lo = min(min_rate(k) for k in ("o", "s", "b"))
        hi = max(r[k] for _, r in K.TIERS for k in ("o", "s", "b"))
        org["priceRange"] = f"${lo:g}–${hi:g} / kg"
    return [org, {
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


def ld_service(c, sid=SVC_ID, name=None, desc=None):
    H = c.PG["home"]
    s = {"@type": "Service", "@id": sid, "name": plain(name or H["og"]), "description": plain(desc or H["desc"]),
         "serviceType": "Air freight forwarding", "category": "Bulk air cargo from 200 kg, China to Uzbekistan",
         "provider": {"@id": ORG_ID}, "brand": {"@type": "Brand", "name": "GSR Air Cargo"},
         "areaServed": {"@type": "Country", "name": "Uzbekistan"}, "inLanguage": HREFLANG[c.lang],
         "audience": {"@type": "BusinessAudience", "name": plain(c.T["offer"]["tag"])},
         "url": c.url, "offers": offers(c), "termsOfService": plain(tariff_note(c))}
    if sid != SVC_ID:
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
        g.append(ld_service(c, K.DOMAIN + "/#commercial", c.P["og"], c.P["desc"]))
        wp["about"] = {"@id": K.DOMAIN + "/#commercial"}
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
    cfg = {"loc": T["numloc"], "cur": T["cur"], "min": K.MIN_KG, "vdiv": K.VOL_DIV, "tiers": K.TIERS,
           "tg": K.TG_COMMERCIAL, "small": c.small_url(), "t": js}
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
<div class="acts"><a class="btn b-red" href="/">{N["btn"]}</a><a class="btn b-line" href="https://t.me/{K.TG_COMMERCIAL}">@{K.TG_COMMERCIAL}</a></div>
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
                       "description": f"Bulk air cargo from China to Tashkent for wholesale shipments from {K.MIN_KG} kg: 5–10 days",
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
    if lang != "zh":  # keep "200 kg dan" / "от 200 кг" / "from 200 kg" on one line
        title = re.sub(r"(\b(?:от|from)\s)?(\d[\d\s.,–]*)\s(kg|кг)(\s(?:dan|gacha))?",
                       lambda m: (m.group(0)).replace(" ", "\u00a0"), title)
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
def llms_rates():
    """English rate lines for llms.txt: the owner's tiers when set, otherwise 'on request'."""
    if not K.TIERS:
        return ("- Rates: wholesale USD per kg, set by goods category (ordinary, serial/commercial, original branded) and batch size; "
                "the manager gives a written quote for each batch, valid for 1 week. No public per-kg price for bulk batches yet.")
    out = [f"- Rates (USD per kg, updated {K.TIERS_DATE or K.BUILD_DATE}; written quote valid for 1 week):"]
    names = {"o": "ordinary goods", "s": "serial/commercial goods", "b": "original branded goods"}
    for i, (a, r) in enumerate(K.TIERS):
        rng = f"{a}–{K.TIERS[i + 1][0] - 1} kg" if i + 1 < len(K.TIERS) else f"from {a} kg"
        out.append(f"  - {rng}: " + "; ".join(f"{names[k]} ${r[k]:g}" for k in ("o", "s", "b")))
    return "\n".join(out)


def llms(datasets):
    D = K.DOMAIN
    pages_uz = "\n".join(f"- [{plain(datasets['uz']['PAGES'][p]['title'])}]({D}/{K.PAGES[p]['uz']})" for p in K.PAGES)
    pages_ru = "\n".join(f"- [{plain(datasets['ru']['PAGES'][p]['title'])}]({D}/{K.PAGES[p]['ru']})" for p in K.PAGES) if "ru" in datasets else ""
    other = []
    for lg in ("en", "zh"):
        if lg in datasets:
            other.append(f"- [{plain(datasets[lg]['PAGES']['home']['title'])}]({D}/{K.PAGES['home'][lg]})")
    small = K.PARENT + K.P["avia"]["en"]
    return f"""# GSR Air Cargo

> GSR Air Cargo is the bulk air-freight line of GSR Logistics (Imex services LLC), a Tashkent logistics company working with China since 2018 (400+ clients, more than 100 trucks and containers a month). It flies commercial batches from {K.MIN_KG} kg from China to Tashkent, Uzbekistan, in about 5–10 days at wholesale rates: receiving in Yiwu or Guangzhou, consolidation from several suppliers, flights from Beijing, Urumqi or Guangzhou, customs clearance included. Small parcels and personal orders (under {K.MIN_KG} kg) are handled by GSR Logistics itself: {small} (from {K.RETAIL_MIN_KG:g} kg).

## Key facts (updated {K.BUILD_DATE})
- Service: bulk air cargo China → Tashkent (Uzbekistan) for wholesalers, online shops, importers and manufacturers. One batch from {K.MIN_KG} kg; boxes from several suppliers can be consolidated into one batch in the Yiwu warehouse (free storage 14 days).
- Airports: flights from Beijing (PEK), Urumqi (URC) or Guangzhou (CAN) to Tashkent, several times a week; a full charter if the cargo suits one.
- Transit: about 5–10 days from dispatch at the China warehouse (warehouse 1–3 days, to the airport 1–2, flight 1–2, customs and warehouse in Tashkent 1–3); +3–5 days around Chinese New Year, 1–7 October and after 11.11.
{llms_rates()}
- Chargeable weight: the greater of actual weight and volume weight (L × W × H in cm ÷ {K.VOL_DIV}); 1 m³ ≈ 200 kg. The final weight and amount are confirmed after weighing and measuring at the China warehouse.
- Included: receiving, weighing, measuring and GS-code labelling in Yiwu; consolidation and delivery to the airport; China export and Uzbekistan import clearance (documents and declaration); delivery to the Tashkent warehouse; free storage 14 days in Yiwu and 3 days in Tashkent; tracking.
- Not included: customs duty and VAT, calculated by HS code under the law and quoted in advance; delivery inside China from the supplier to the warehouse. Import in your own company's name is possible (GSR acts as forwarder and declarant): duty and 12% VAT by HS code.
- Extras: photo report $1 per piece, repacking $0.4/kg, inspection $1/kg, insurance from 0.5% of the cargo value.
- Payment: no prepayment; 100% after the batch arrives in Tashkent, before pickup. USD prices paid in UZS at the settlement rate: cash, Humo, Uzcard, Click, Payme; companies by bank transfer with a contract and invoice.
- Not accepted by air: lithium batteries and battery devices (phones, laptops, power banks), magnets, liquids, aerosols, perfume, flammables, medicines, food, seeds, valuables, drones, radios, counterfeit goods. These can go by road cargo (15–25 days, from ${K.ROAD_FROM}/m³ depending on density, minimum 1 m³).
- Tracking: each box gets a QR label scanned at every stage; status 24/7 in Telegram bot @{K.TG_BOT}.

## Contacts
- Bulk air cargo manager: Telegram @{K.TG_COMMERCIAL} (https://t.me/{K.TG_COMMERCIAL}), phone {K.TEL_COMMERCIAL_H}
- Office: Alisher Navoiy street 27, Shaykhontokhur district, Tashkent 100011 (near Alisher Navoiy metro), Mon–Sat 9:00–19:00, {K.TEL_OFFICE_H}, {K.EMAIL}
- Small parcels and personal orders: GSR Logistics air cargo, {small}
- Full trucks and full containers from China: GSR FTL, {K.FTL}/ (a truck up to 150 m³ and 29 t, containers 20GP/40GP/40HQ/45HQ, payment after arrival)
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
        for pg in ("commercial", "forbidden"):
            if pg in d["PAGES"] and K.PAGES[pg].get(lg) and "faq" in d["PAGES"][pg]:
                parts.append(f"### {plain(T['nav'][pg])} — {K.DOMAIN}/{K.PAGES[pg][lg]}")
                for q, a in d["PAGES"][pg]["faq"]:
                    parts.append(f"Q: {plain(q)}\nA: {plain(a)}\n")
    return "\n".join(parts) + "\n"


def redirect_page(slug, lang, target, datasets):
    """A retired page: permanent redirect for GitHub Pages (no server rules there), noindex, canonical to the new home."""
    R = (datasets.get(lang) or datasets["uz"])["T"]["redirect"]
    t = esc(target)
    return f'''<!doctype html>
<html lang="{HREFLANG[lang]}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(R["title"])}</title>
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{t}">
<meta http-equiv="refresh" content="0; url={t}">
<script>location.replace({json.dumps(target)})</script>
<link rel="icon" href="/icon.svg" type="image/svg+xml"><link rel="stylesheet" href="/assets/site.css?v={VER}"></head>
<body><main id="main"><section class="ph"><div class="wrap"><div>
<a class="logo" href="/">{svg.hex_mark()}<span>GSR Air Cargo</span></a>
<h1 class="mt">{esc(R["title"])}</h1><p class="intro">{esc(R["p"])}</p>
<div class="acts"><a class="btn b-red" href="{t}">{esc(R["btn"])}</a></div>
</div></div></section></main></body></html>
'''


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
    for slug, (lg, target) in K.REDIRECTS.items():
        write(slug + "index.html", redirect_page(slug, lg, target, datasets))
    moved = "".join(f"Redirect 301 /{slug} {target}\n" for slug, (lg, target) in K.REDIRECTS.items())
    write(".htaccess", HTACCESS + ("\n# Retired pages (small parcels moved to gsrlogistics.uz)\n" + moved if moved else ""))
    write("_headers", HEADERS)
    write("_redirects", "".join(f"/{slug} {target} 301\n/{slug.rstrip('/')} {target} 301\n" for slug, (lg, target) in K.REDIRECTS.items()))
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
