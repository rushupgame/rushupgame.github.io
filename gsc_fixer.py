#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PlayWhoops Google Search Console & GEO Auto-Fixer (v2.2 - llms.txt + llms-full.txt + RSS WebSub + AI Robots)
Target site: https://www.playwhoops.com (rushupgame/rushupgame.github.io)

Direct adaptations to PlayWhoops GSC Report (11 indexed, 4 non-indexed, 0 crawl backlog, 257 imp/day surge):
  1) Fixes "Explorée, actuellement non indexée (1)" & "Autre page avec balise canonique (1)":
     - Safely canonicalizes legacy duplicate `wolflocal.html` -> `https://www.playwhoops.com/wolf/` (with strict <script>/<style>/<svg> byte-for-byte lock) and removes it from sitemap.xml.
     - Rewrites any lingering internal links to `/wolflocal.html` directly to `/wolf/`.
     - Generates/updates `robots.txt` (`Disallow: /cb/` + `Sitemap: https://www.playwhoops.com/sitemap.xml`) so utility folder `/cb/` never pollutes crawl or "Explorée, non indexée".
  2) Fixes "Page avec redirection (2)":
     - Normalizes all `http://`, non-www `playwhoops.com`, `rushupgame.github.io`, and missing trailing slashes (`/fr` -> `/fr/`, `/wolf` -> `/wolf/`, `/localgame` -> `/localgame/`) across `<link rel="canonical">`, `hreflang`, `og:url`, `<a href>`, and `sitemap.xml`.
  3) Unlocks the invisible pages (only 15 URLs were known to Google because `sitemap.xml` was 4 months old):
     - Injects glassmorphic localized Crawl Bridges on `/`, `/fr/`, `/es/`, `/zh/` linking hubs, new clusters, and unmigrated legacy FR root pages.
     - Consolidates the 7 legacy root FR `.html` pages cleanly into `/fr/jeux/<slug>/` once generated.
  4) 3-Stage Momentum Crawl Regulator (leveraging 0 "Détectée, non indexée" & x13.8 December surge):
     - Stage 1 (Clusters 1..12: seasonal peak + 7 legacy FR consolidations): up to 3 clusters/day (24 pages/day across EN/FR/ES/ZH).
     - Stage 2 (Clusters 13..45): up to 2 clusters/day (16 pages/day).
     - Stage 3 (Evergreen long-tail guides after 45 clusters): 1 round/day (4 guides/day) with 4-guides/cluster ceiling.
"""

import os
import re
import sys
import json
import html
import subprocess
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import date

DEFAULT_HOST = "www.playwhoops.com"
KNOWN_HOSTS = {"playwhoops.com", "www.playwhoops.com", "rushupgame.github.io"}

STATE_FILE = Path("generated_state.json")
SITEMAP_FILE = Path("sitemap.xml")
ROBOTS_FILE = Path("robots.txt")
TMP_INDEXNOW_QUEUE = Path("/tmp/playwhoops_indexnow_urls.json")

BRIDGE_START = "<!-- WHOOPS-SEO-BRIDGE-START -->"
BRIDGE_END = "<!-- WHOOPS-SEO-BRIDGE-END -->"
LEGACY_MESH_START = "<!-- WHOOPS-LEGACY-MESH-START -->"
LEGACY_MESH_END = "<!-- WHOOPS-LEGACY-MESH-END -->"

# Game engines that MUST NEVER be edited
PROTECTED_GAME_APP_DIRS = {"localgame", "onlinegame", "wolf", "wolfonline"}
EXCLUDED_SCAN_DIRS = {"cb", "test", "tests", "tmp", "node_modules", "scripts", "whoops_pack"}
EXCLUDED_ROOT_HTML = {
    "404.html",
    "seo_template.html",
    "blog_template.html",
}

CORE_LANG_DIRS = {"fr", "es", "zh"}

# Mapping of the 7 legacy French flat .html files at root to their clean v5 /fr/jeux/<slug>/ target
LEGACY_ROOT_FR_MAP = {
    "jeu-de-mime-en-ligne.html": ("/fr/jeux/jeu-de-mime-en-ligne/", "Jeu de mime en ligne"),
    "jeu-de-soiree-sur-telephone.html": ("/fr/jeux/jeu-de-soiree-sur-telephone/", "Jeu de soirée sur téléphone"),
    "jeu-en-famille.html": ("/fr/jeux/jeu-en-famille/", "Jeu en famille"),
    "jeu-en-visio-a-distance.html": ("/fr/jeux/jeu-en-visio-a-distance/", "Jeu en visio à distance"),
    "jeu-hors-ligne-sans-wifi.html": ("/fr/jeux/jeu-sur-un-seul-telephone-sans-materiel/", "Jeu sur un seul téléphone"),
    "jeu-pour-grand-groupe.html": ("/fr/jeux/jeu-pour-grand-groupe/", "Jeu pour grand groupe"),
    "team-building-en-ligne.html": ("/fr/jeux/team-building-en-ligne/", "Team building en ligne"),
}


def detect_canonical_base(repo_root: Path) -> str:
    cname_file = repo_root / "CNAME"
    if cname_file.is_file():
        for line in cname_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            host = line.strip().lower().replace("https://", "").replace("http://", "").strip("/")
            if host and "playwhoops.com" in host:
                return f"https://{host}"
    return f"https://{DEFAULT_HOST}"


def is_core_homepage(rel_parts: tuple[str, ...]) -> bool:
    if rel_parts == ("index.html",):
        return True
    if len(rel_parts) == 2 and rel_parts[1].lower() == "index.html" and rel_parts[0].lower() in CORE_LANG_DIRS:
        return True
    return False


def mask_sensitive_blocks(html_text: str) -> tuple[str, list[str]]:
    vault: list[str] = []

    def _store(match: re.Match) -> str:
        raw = match.group(0)
        if raw.startswith("<!--") and any(
            k in raw for k in ("WHOOPS-SEO-BRIDGE", "WHOOPS-LEGACY-MESH", "MESH-START", "MESH-END")
        ):
            return raw
        idx = len(vault)
        vault.append(raw)
        return f"@@__PW_VAULT_{idx}__@@"

    combined = re.compile(
        r"<script\b[\s\S]*?</script>"
        r"|<style\b[\s\S]*?</style>"
        r"|<svg\b[\s\S]*?</svg>"
        r"|<!--[\s\S]*?-->",
        flags=re.IGNORECASE,
    )
    return combined.sub(_store, html_text), vault


def unmask_sensitive_blocks(masked_text: str, vault: list[str]) -> str:
    return re.sub(r"@@__PW_VAULT_(\d+)__@@", lambda m: vault[int(m.group(1))], masked_text)


def verify_strict_code_integrity(
    before: str,
    after: str,
    file_label: str,
    inserted_canonical_line: str | None,
) -> tuple[bool, str]:
    for tag in ("script", "style", "svg"):
        pat = re.compile(rf"<{tag}\b[\s\S]*?</{tag}>", flags=re.IGNORECASE)
        if pat.findall(before) != pat.findall(after):
            return False, f"{file_label}: modification détectée dans <{tag}>"

    def _skeleton(s: str, drop_inserted_can: bool) -> str:
        s = re.sub(rf"{re.escape(BRIDGE_START)}[\s\S]*?{re.escape(BRIDGE_END)}\r?\n?", "", s)
        if drop_inserted_can and inserted_canonical_line:
            s = s.replace(inserted_canonical_line, "", 1)
        v: list[str] = []

        def _m(m: re.Match) -> str:
            v.append(m.group(0))
            return f"@@V{len(v) - 1}@@"

        s = re.sub(r"<script\b[\s\S]*?</script>|<style\b[\s\S]*?</style>|<svg\b[\s\S]*?</svg>", _m, s, flags=re.IGNORECASE)
        s = re.sub(
            r'(<(?:a|link)\b(?:[^>"\']|"[^"]*"|\'[^\']*\')*?(?<!-)\bhref=)(["\'])(?:(?!\2).)*\2',
            r'\1""',
            s,
            flags=re.IGNORECASE,
        )
        s = re.sub(
            r'(<meta\b(?:[^>"\']|"[^"]*"|\'[^\']*\')*?(?<!-)\bcontent=)(["\'])(?:(?!\2).)*\2',
            r'\1""',
            s,
            flags=re.IGNORECASE,
        )
        for idx, val in enumerate(v):
            s = s.replace(f"@@V{idx}@@", val)
        return s

    if _skeleton(before, False) != _skeleton(after, True):
        return False, f"{file_label}: le squelette HTML/texte hors attributs URL a changé"
    return True, "OK"


def atomic_write(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)


def ensure_clean_robots_txt(repo_root: Path, canonical_base: str) -> bool:
    """Configures SEO + GEO AI-crawler rules (ChatGPT, Perplexity, Claude, Gemini, Apple), blocks /cb/, and declares Sitemap + LLMs.txt."""
    robots_path = repo_root / "robots.txt"
    desired = (
        "# PlayWhoops SEO & GEO (Generative Engine Optimization) Directives\n"
        f"# LLMs-Txt: {canonical_base}/llms.txt\n"
        f"# LLMs-Full: {canonical_base}/llms-full.txt\n\n"
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /cb/\n\n"
        "User-agent: OAI-SearchBot\n"
        "User-agent: ChatGPT-User\n"
        "User-agent: GPTBot\n"
        "User-agent: PerplexityBot\n"
        "User-agent: Perplexity-User\n"
        "User-agent: ClaudeBot\n"
        "User-agent: Claude-SearchBot\n"
        "User-agent: Google-Extended\n"
        "User-agent: Applebot-Extended\n"
        "Allow: /\n"
        "Disallow: /cb/\n\n"
        f"Sitemap: {canonical_base}/sitemap.xml\n"
    )
    if not robots_path.is_file() or robots_path.read_text(encoding="utf-8", errors="ignore") != desired:
        atomic_write(robots_path, desired)
        return True
    return False


def expected_canonical_for_file(html_file: Path, repo_root: Path, canonical_base: str) -> str:
    rel_parts = html_file.relative_to(repo_root).parts
    if rel_parts == ("index.html",):
        return f"{canonical_base}/"
    # Obsolete flat duplicate `wolflocal.html` -> consolidate canonical into active `/wolf/` app!
    if rel_parts == ("wolflocal.html",) and (repo_root / "wolf" / "index.html").is_file():
        return f"{canonical_base}/wolf/"
    # 7 legacy root French .html files -> consolidate canonical into `/fr/jeux/<slug>/` once upgraded!
    if len(rel_parts) == 1 and rel_parts[0] in LEGACY_ROOT_FR_MAP:
        target_fr_path, _ = LEGACY_ROOT_FR_MAP[rel_parts[0]]
        if (repo_root / target_fr_path.strip("/") / "index.html").is_file():
            return f"{canonical_base}{target_fr_path}"
    if rel_parts[-1].lower() == "index.html":
        dir_slug = "/".join(rel_parts[:-1])
        return f"{canonical_base}/{dir_slug}/"
    return f"{canonical_base}/{'/'.join(rel_parts)}"


def normalize_url_against_repo(
    raw_attr_val: str,
    source_file: Path,
    repo_root: Path,
    canonical_base: str,
    force_absolute: bool,
    is_core_page: bool,
    broken_accumulator: list[dict],
) -> tuple[str, bool]:
    stripped = raw_attr_val.strip()
    if not stripped or any(tok in stripped for tok in ("{{", "}}", "${", "<%")):
        return raw_attr_val, False
    low = stripped.lower()
    if low.startswith(("#", "?", "mailto:", "tel:", "sms:", "javascript:", "data:", "blob:", "whatsapp:")):
        return raw_attr_val, False

    unescaped = html.unescape(stripped)
    parts = urllib.parse.urlsplit(unescaped)

    if parts.scheme and parts.scheme.lower() not in ("http", "https"):
        return raw_attr_val, False

    host = parts.netloc.lower()
    if host and host not in KNOWN_HOSTS:
        return raw_attr_val, False

    is_abs = bool(host or parts.scheme)
    unquoted_path = urllib.parse.unquote(parts.path)
    if not unquoted_path and not is_abs:
        return raw_attr_val, False

    if is_abs or unquoted_path.startswith("/"):
        rel_clean = unquoted_path.lstrip("/")
        rel_path = Path(rel_clean) if rel_clean else Path(".")
    else:
        try:
            resolved = (source_file.parent / unquoted_path).resolve()
            rel_path = resolved.relative_to(repo_root.resolve())
        except Exception:
            return raw_attr_val, False

    rel_posix = "" if rel_path == Path(".") else rel_path.as_posix().strip("/")

    clean_web_path = None
    if rel_posix == "" or rel_posix.lower() == "index.html":
        clean_web_path = "/"
    elif rel_posix.lower() == "wolflocal.html" and (repo_root / "wolf" / "index.html").is_file():
        clean_web_path = "/wolf/"
    elif rel_posix in LEGACY_ROOT_FR_MAP and (repo_root / LEGACY_ROOT_FR_MAP[rel_posix][0].strip("/") / "index.html").is_file():
        clean_web_path = LEGACY_ROOT_FR_MAP[rel_posix][0]
    elif rel_posix.lower().endswith("/index.html"):
        sub_dir = rel_posix[: -len("/index.html")].strip("/")
        if (repo_root / sub_dir / "index.html").is_file():
            clean_web_path = f"/{sub_dir}/"
    elif (repo_root / rel_posix).is_dir() and (repo_root / rel_posix / "index.html").is_file():
        clean_web_path = f"/{rel_posix}/"
    elif (repo_root / rel_posix).is_file():
        clean_web_path = f"/{rel_posix}"
    elif (repo_root / f"{rel_posix}.html").is_file():
        clean_web_path = f"/{rel_posix}.html"

    if clean_web_path is None:
        broken_accumulator.append({
            "file": source_file.relative_to(repo_root).as_posix(),
            "href": unescaped,
        })
        if not is_core_page and not force_absolute:
            src_rel = source_file.relative_to(repo_root).as_posix()
            if src_rel.startswith("fr/") or src_rel in LEGACY_ROOT_FR_MAP:
                return ("/fr/jeux/" if (repo_root / "fr/jeux/index.html").is_file() else "/fr/"), True
            if src_rel.startswith("es/"):
                return ("/es/juegos/" if (repo_root / "es/juegos/index.html").is_file() else "/es/"), True
            if src_rel.startswith("zh/"):
                return ("/zh/games/" if (repo_root / "zh/games/index.html").is_file() else "/zh/"), True
            return ("/games/" if (repo_root / "games/index.html").is_file() else "/"), True
        return raw_attr_val, False

    q_str = f"?{parts.query}" if parts.query else ""
    f_str = f"#{parts.fragment}" if parts.fragment else ""

    if force_absolute or is_abs:
        rebuilt_unescaped = f"{canonical_base}{clean_web_path}{q_str}{f_str}"
    else:
        rebuilt_unescaped = f"{clean_web_path}{q_str}{f_str}"

    rebuilt_attr = html.escape(rebuilt_unescaped, quote=True) if "&amp;" in raw_attr_val else rebuilt_unescaped
    return rebuilt_attr, (rebuilt_attr != raw_attr_val)


def patch_head_and_links(
    masked_html: str,
    html_file: Path,
    repo_root: Path,
    canonical_base: str,
    is_core_page: bool,
    canonical_only: bool,
    stats: dict,
    broken_links: list[dict],
) -> tuple[str, str | None]:
    expected_can = expected_canonical_for_file(html_file, repo_root, canonical_base)
    inserted_can_line: str | None = None

    has_noindex = bool(
        re.search(
            r'<meta\b(?:[^>"\']|"[^"]*"|\'[^\']*\')*(?<!-)\bcontent=["\'][^"\']*noindex[^"\']*["\']',
            masked_html[:8000],
            flags=re.IGNORECASE,
        )
    )

    can_tag_re = re.compile(
        r'(<link\b(?:[^>"\']|"[^"]*"|\'[^\']*\')*(?<!-)\brel=["\']canonical["\'](?:[^>"\']|"[^"]*"|\'[^\']*\')*>)',
        flags=re.IGNORECASE,
    )
    if can_tag_re.search(masked_html):
        def _fix_can_tag(m: re.Match) -> str:
            tag = m.group(1)
            new_tag = re.sub(
                r'((?<!-)\bhref=(["\']))((?:(?!\2).)*)(\2)',
                lambda hm: f"{hm.group(1)}{expected_can}{hm.group(4)}",
                tag,
                count=1,
                flags=re.IGNORECASE,
            )
            if new_tag != tag:
                stats["canonicals_fixed"] += 1
            return new_tag

        masked_html = can_tag_re.sub(_fix_can_tag, masked_html, count=1)
    elif not has_noindex and "</head>" in masked_html.lower():
        inserted_can_line = f'<link rel="canonical" href="{expected_can}">\n'
        masked_html = re.sub(
            r"(</head>)",
            lambda m: inserted_can_line + m.group(1),
            masked_html,
            count=1,
            flags=re.IGNORECASE,
        )
        stats["canonicals_fixed"] += 1

    if canonical_only:
        return masked_html, inserted_can_line

    hreflang_tag_re = re.compile(
        r'(<link\b(?:[^>"\']|"[^"]*"|\'[^\']*\')*(?<!-)\bhreflang=["\'][^"\']+["\'](?:[^>"\']|"[^"]*"|\'[^\']*\')*>)',
        flags=re.IGNORECASE,
    )

    def _fix_hreflang_tag(m: re.Match) -> str:
        tag = m.group(1)

        def _repl_href(hm: re.Match) -> str:
            new_u, chg = normalize_url_against_repo(
                hm.group(3), html_file, repo_root, canonical_base,
                force_absolute=True, is_core_page=is_core_page, broken_accumulator=broken_links,
            )
            if chg:
                stats["hreflangs_fixed"] += 1
            return f"{hm.group(1)}{new_u}{hm.group(4)}"

        return re.sub(r'((?<!-)\bhref=(["\']))((?:(?!\2).)*)(\2)', _repl_href, tag, count=1, flags=re.IGNORECASE)

    masked_html = hreflang_tag_re.sub(_fix_hreflang_tag, masked_html)

    og_url_re = re.compile(
        r'(<meta\b(?:[^>"\']|"[^"]*"|\'[^\']*\')*(?<!-)\bproperty=["\']og:url["\'](?:[^>"\']|"[^"]*"|\'[^\']*\')*>)',
        flags=re.IGNORECASE,
    )

    def _fix_og_url(m: re.Match) -> str:
        tag = m.group(1)
        new_tag = re.sub(
            r'((?<!-)\bcontent=(["\']))((?:(?!\2).)*)(\2)',
            lambda cm: f"{cm.group(1)}{expected_can}{cm.group(4)}",
            tag,
            count=1,
            flags=re.IGNORECASE,
        )
        if new_tag != tag:
            stats["og_urls_fixed"] += 1
        return new_tag

    masked_html = og_url_re.sub(_fix_og_url, masked_html)

    a_tag_re = re.compile(r'(<a\b(?:[^>"\']|"[^"]*"|\'[^\']*\')*>)', flags=re.IGNORECASE)

    def _fix_a_tag(m: re.Match) -> str:
        tag = m.group(1)

        def _repl_a_href(hm: re.Match) -> str:
            new_u, chg = normalize_url_against_repo(
                hm.group(3), html_file, repo_root, canonical_base,
                force_absolute=False, is_core_page=is_core_page, broken_accumulator=broken_links,
            )
            if chg:
                stats["links_fixed"] += 1
            return f"{hm.group(1)}{new_u}{hm.group(4)}"

        return re.sub(r'((?<!-)\bhref=(["\']))((?:(?!\2).)*)(\2)', _repl_a_href, tag, count=1, flags=re.IGNORECASE)

    masked_html = a_tag_re.sub(_fix_a_tag, masked_html)
    if not is_core_page and not has_noindex and "</head>" in masked_html.lower():
        extra_alt = ""
        if "/feed.xml" not in masked_html:
            extra_alt += f'<link rel="alternate" type="application/rss+xml" title="Whoops! RSS Feed" href="{canonical_base}/feed.xml">\n'
        if "/llms.txt" not in masked_html:
            extra_alt += f'<link rel="alternate" type="text/plain" title="Whoops! LLM Context" href="{canonical_base}/llms.txt">\n'
        if extra_alt:
            masked_html = re.sub(r"(</head>)", lambda m: extra_alt + m.group(1), masked_html, count=1, flags=re.IGNORECASE)
    return masked_html, inserted_can_line


def build_homepage_crawl_bridge(lang_code: str, repo_root: Path, state: dict) -> str:
    cfg = {
        "en": {
            "aria": "Party game modes and game night guides",
            "heading": "Explore Game Night Modes, Rules & Playbooks",
            "hub_games": ("🎮 All Games & Modes", "/games/"),
            "hub_guides": ("📘 Game Night Blog", "/blog/"),
        },
        "fr": {
            "aria": "Modes de jeux de soirée et guides pratiques",
            "heading": "Explorer nos Modes de Jeu, Règles & Guides de Soirée",
            "hub_games": ("🎮 Tous les Jeux & Modes", "/fr/jeux/"),
            "hub_guides": ("📘 Blog Jeux de Soirée", "/fr/blog/"),
        },
        "es": {
            "aria": "Modos de juegos de fiesta y guías",
            "heading": "Explorar Modos de Juego, Reglas y Guías",
            "hub_games": ("🎮 Todos los Juegos y Modos", "/es/juegos/"),
            "hub_guides": ("📘 Blog de Juegos", "/es/blog/"),
        },
        "zh": {
            "aria": "派对游戏玩法专区与攻略指南",
            "heading": "探索多人派对玩法、狼人杀板子与聚会攻略",
            "hub_games": ("🎮 全部游戏玩法", "/zh/games/"),
            "hub_guides": ("📘 派对游戏攻略博客", "/zh/blog/"),
        },
    }[lang_code]

    pills: list[tuple[str, str, bool]] = []
    seen: set[str] = set()

    for lbl, p in (cfg["hub_games"], cfg["hub_guides"]):
        if (repo_root / p.strip("/") / "index.html").is_file():
            pills.append((lbl, p, True))
            seen.add(p)

    for cl in reversed(state.get("clusters", [])):
        info = cl.get("langs", {}).get(lang_code)
        if not info:
            continue
        lp = info.get("landing_path", "")
        if lp and lp not in seen and (repo_root / lp.strip("/") / "index.html").is_file():
            icon = "🐺" if cl.get("theme") == "night" else "🎯"
            pills.append((f"{icon} {info.get('label', lp.strip('/'))}", lp, False))
            seen.add(lp)
        if len(pills) >= 12:
            break

    g_count = 0
    for cl in reversed(state.get("clusters", [])):
        info = cl.get("langs", {}).get(lang_code)
        if not info:
            continue
        gp = (info.get("blog_path") or info.get("guide_path", ""))
        if gp and gp not in seen and (repo_root / gp.strip("/") / "index.html").is_file():
            gt = (info.get("blog_title") or info.get("guide_title", ""))
            short_gt = gt[:42] + ("…" if len(gt) > 42 else "")
            pills.append((f"📘 {short_gt}", gp, False))
            seen.add(gp)
            g_count += 1
        if g_count >= 3:
            break

    # Link unmigrated legacy root FR pages from /fr/ AND / until upgraded so Google discovers all 7 immediately!
    if lang_code in ("fr", "en"):
        for leg_file, (target_fr, leg_lbl) in LEGACY_ROOT_FR_MAP.items():
            if not (repo_root / target_fr.strip("/") / "index.html").is_file() and (repo_root / leg_file).is_file():
                p = f"/{leg_file}"
                if p not in seen and len(pills) < 16:
                    pills.append((f"🎲 {leg_lbl}", p, False))
                    seen.add(p)

    if not pills:
        return ""

    links_html = []
    for label, href_path, is_hub in pills:
        bg = "rgba(255,71,87,.1)" if is_hub else "#ffffff"
        bd = "rgba(255,71,87,.32)" if is_hub else "rgba(0,0,0,.08)"
        col = "#ff4757" if is_hub else "#1e293b"
        fw = "800" if is_hub else "700"
        links_html.append(
            f'<a href="{href_path}" style="display:inline-block;background:{bg};color:{col};'
            f'text-decoration:none;font-weight:{fw};font-size:12.5px;line-height:1.3;padding:7px 14px;'
            f'border:1px solid {bd};border-radius:999px;box-shadow:0 2px 8px rgba(0,0,0,.03);">{html.escape(label)}</a>'
        )

    joined_links = "\n      ".join(links_html)
    return (
        f"{BRIDGE_START}\n"
        f'<aside id="whoops-seo-crawl-bridge" aria-label="{html.escape(cfg["aria"])}" '
        f'style="box-sizing:border-box;width:100%;max-width:1120px;background:rgba(255,255,255,.86);'
        f'border:1px solid rgba(0,0,0,.06);border-radius:28px;padding:22px 20px;margin-top:36px;'
        f'box-shadow:0 10px 30px rgba(0,0,0,.03);">\n'
        f'  <div style="text-align:center;">\n'
        f'    <div style="font-size:12px;font-weight:800;text-transform:uppercase;letter-spacing:.6px;'
        f'margin-bottom:12px;color:#475569;">{html.escape(cfg["heading"])}</div>\n'
        f'    <div style="display:flex;flex-wrap:wrap;gap:8px;justify-content:center;align-items:center;">\n'
        f'      {joined_links}\n'
        f'    </div>\n'
        f'  </div>\n'
        f'</aside>\n'
        f"{BRIDGE_END}"
    )


def inject_or_update_block_before_footer(masked_html: str, start_marker: str, end_marker: str, new_block: str) -> str:
    if not new_block:
        return masked_html
    if start_marker in masked_html and end_marker in masked_html:
        pattern = re.compile(rf"{re.escape(start_marker)}[\s\S]*?{re.escape(end_marker)}")
        return pattern.sub(lambda _: new_block, masked_html, count=1)

    m_footer = re.search(r"<footer\b", masked_html, flags=re.IGNORECASE)
    if m_footer:
        pos = m_footer.start()
        return masked_html[:pos] + new_block + "\n" + masked_html[pos:]

    m_body_end = re.search(r"</body>", masked_html, flags=re.IGNORECASE)
    if m_body_end:
        pos = m_body_end.start()
        return masked_html[:pos] + new_block + "\n" + masked_html[pos:]
    return masked_html


def inject_legacy_root_fr_mesh(masked_html: str, filename: str, repo_root: Path) -> str:
    target_fr_path, label = LEGACY_ROOT_FR_MAP[filename]
    pills = [
        '<a href="/fr/" style="display:inline-block;background:#ff4757;color:#fff;text-decoration:none;font-weight:800;font-size:13px;padding:7px 14px;border-radius:999px;">🏠 Accueil Whoops! FR</a>',
    ]
    if (repo_root / target_fr_path.strip("/") / "index.html").is_file():
        pills.append(
            f'<a href="{target_fr_path}" style="display:inline-block;background:#1e293b;color:#fff;text-decoration:none;font-weight:800;font-size:13px;padding:7px 14px;border-radius:999px;">✨ Nouvelle édition : {html.escape(label)}</a>'
        )
    if (repo_root / "fr/jeux/index.html").is_file():
        pills.append('<a href="/fr/jeux/" style="display:inline-block;background:#fff;color:#1e293b;text-decoration:none;font-weight:700;font-size:13px;padding:7px 14px;border:1px solid rgba(0,0,0,.12);border-radius:999px;">🎮 Tous les jeux</a>')
    if (repo_root / "fr/blog/index.html").is_file():
        pills.append('<a href="/fr/blog/" style="display:inline-block;background:#fff;color:#1e293b;text-decoration:none;font-weight:700;font-size:13px;padding:7px 14px;border:1px solid rgba(0,0,0,.12);border-radius:999px;">📘 Guides &amp; Règles</a>')

    for other_file, (other_target, other_lbl) in LEGACY_ROOT_FR_MAP.items():
        if other_file == filename:
            continue
        dest = other_target if (repo_root / other_target.strip("/") / "index.html").is_file() else f"/{other_file}"
        pills.append(
            f'<a href="{dest}" style="display:inline-block;background:#fff;color:#1e293b;text-decoration:none;font-weight:700;font-size:12.5px;padding:6px 13px;border:1px solid rgba(0,0,0,.1);border-radius:999px;">🎲 {html.escape(other_lbl)}</a>'
        )

    block = (
        f"{LEGACY_MESH_START}\n"
        f'<section aria-label="Autres modes Whoops!" style="box-sizing:border-box;width:100%;max-width:1040px;margin:28px auto;'
        f'background:rgba(255,255,255,.9);border:1px solid rgba(0,0,0,.08);border-radius:24px;padding:20px 16px;text-align:center;">\n'
        f'  <div style="font-weight:800;font-size:14px;margin-bottom:10px;color:#1e293b;">Découvrir tous les modes gratuits Whoops! &amp; La Nuit des Loups</div>\n'
        f'  <div style="display:flex;flex-wrap:wrap;gap:8px;justify-content:center;">{"".join(pills)}</div>\n'
        f'</section>\n'
        f"{LEGACY_MESH_END}"
    )
    return inject_or_update_block_before_footer(masked_html, LEGACY_MESH_START, LEGACY_MESH_END, block)


def get_git_lastmod_map(repo_root: Path) -> dict[str, str]:
    dates: dict[str, str] = {}
    try:
        res = subprocess.run(
            ["git", "-c", "core.quotePath=false", "log", "--format=__DATE__%cs", "--name-only"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        curr_d = None
        for line in res.stdout.splitlines():
            s = line.strip()
            if not s:
                continue
            if s.startswith("__DATE__"):
                curr_d = s.replace("__DATE__", "").strip()
            elif curr_d and s not in dates:
                dates[s] = curr_d
    except Exception:
        pass
    return dates


def get_git_dirty_files(repo_root: Path) -> set[str]:
    dirty: set[str] = set()
    try:
        res = subprocess.run(
            ["git", "-c", "core.quotePath=false", "status", "--porcelain", "-uall"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        for line in res.stdout.splitlines():
            if len(line) > 3:
                path_part = line[3:].strip().split(" -> ")[-1].strip('"')
                dirty.add(path_part)
    except Exception:
        pass
    return dirty


def rebuild_clean_sitemap(repo_root: Path, canonical_base: str, modified_rel_files: set[str]) -> int:
    today_str = date.today().isoformat()
    git_dates = get_git_lastmod_map(repo_root)
    dirty_files = modified_rel_files | get_git_dirty_files(repo_root)
    sitemap_path = repo_root / "sitemap.xml"

    existing_dates: dict[str, str] = {}
    if sitemap_path.is_file():
        try:
            tree = ET.parse(sitemap_path)
            for u_el in tree.getroot().iter():
                if u_el.tag.endswith("url"):
                    loc_t, mod_t = None, None
                    for ch in u_el:
                        if ch.tag.endswith("loc") and ch.text:
                            loc_t = ch.text.strip()
                        elif ch.tag.endswith("lastmod") and ch.text:
                            mod_t = ch.text.strip()
                    if loc_t and mod_t:
                        existing_dates[loc_t] = mod_t
        except Exception:
            pass

    entries: dict[str, tuple[int, str]] = {}
    for html_path in sorted(repo_root.rglob("*.html")):
        rel_parts = html_path.relative_to(repo_root).parts
        if not rel_parts or any(p.startswith(".") for p in rel_parts):
            continue
        if rel_parts[0].lower() in EXCLUDED_SCAN_DIRS:
            continue
        if rel_parts[0].lower() in PROTECTED_GAME_APP_DIRS and len(rel_parts) > 2:
            continue
        if len(rel_parts) == 1 and (
            rel_parts[0].lower() in EXCLUDED_ROOT_HTML
            or rel_parts[0].lower() == "wolflocal.html"
            or rel_parts[0].lower().startswith("google")
        ):
            continue

        # Omit legacy root FR .html from sitemap once its canonical /fr/jeux/<slug>/ replacement exists
        if len(rel_parts) == 1 and rel_parts[0] in LEGACY_ROOT_FR_MAP:
            upgraded_target = LEGACY_ROOT_FR_MAP[rel_parts[0]][0]
            if (repo_root / upgraded_target.strip("/") / "index.html").is_file():
                continue

        head_chunk = html_path.read_text(encoding="utf-8", errors="ignore")[:7000]
        if re.search(
            r'<meta\b(?:[^>"\']|"[^"]*"|\'[^\']*\')*(?<!-)\bcontent=["\'][^"\']*noindex[^"\']*["\']',
            head_chunk,
            flags=re.IGNORECASE,
        ):
            continue

        url = expected_canonical_for_file(html_path, repo_root, canonical_base)
        rel_posix = html_path.relative_to(repo_root).as_posix()

        if rel_parts == ("index.html",):
            prio = 0
        elif len(rel_parts) == 2 and rel_parts[1].lower() == "index.html" and rel_parts[0].lower() in CORE_LANG_DIRS:
            prio = 1
        elif rel_parts[0].lower() in PROTECTED_GAME_APP_DIRS and rel_parts[-1].lower() == "index.html":
            prio = 2
        elif "/".join(rel_parts[:-1]) in ("games", "blog", "fr/jeux", "fr/blog", "es/juegos", "es/blog", "zh/games", "zh/blog"):
            prio = 3
        elif ("blog" in rel_parts):
            prio = 5
        else:
            prio = 4

        if rel_posix in dirty_files:
            lastmod = today_str
        elif rel_posix in git_dates:
            lastmod = git_dates[rel_posix]
        elif url in existing_dates:
            lastmod = existing_dates[url]
        else:
            lastmod = today_str

        entries[url] = (prio, lastmod)

    ordered = sorted(entries.items(), key=lambda kv: (kv[1][0], kv[0]))
    rows = "\n".join(f"  <url><loc>{u}</loc><lastmod>{meta[1]}</lastmod></url>" for u, meta in ordered)
    xml_out = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{rows}\n</urlset>\n'
    atomic_write(sitemap_path, xml_out)
    return len(ordered)


def run_smart_quota_precheck(repo_root: Path):
    """
    3-Stage GSC-Calibrated Crawl Regulator for PlayWhoops:
    Since PlayWhoops has 0 'Détectée, actuellement non indexée' backlog and a x13.8 December surge (257 imp/day):
    - Stage 1 (First 12 priority clusters: holiday/NYE + 7 invisible legacy FR topics): up to 3 clusters/day (24 pages/day).
    - Stage 2 (Clusters 13 to 45): up to 2 clusters/day (16 pages/day).
    - Stage 3 (Evergreen long-tail playbooks after 45 clusters): 1 round/day (4 guides/day) up to 4 angles/cluster.
    """
    raw_runs = os.environ.get("RAW_RUNS_COUNT", "").strip().lower() or "auto"
    force_niche = os.environ.get("FORCE_REFRESH_NICHE", "").strip()
    state_path = repo_root / "generated_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
    today_str = date.today().isoformat()
    skip_seo_gen = "false"

    if force_niche:
        smart_runs = 1
        reason = f"Forçage manuel ({force_niche})"
    elif raw_runs != "auto":
        smart_runs = max(0, min(6, int(raw_runs)))
        reason = f"Exécution manuelle demandée (runs_count={smart_runs})"
    else:
        legacy_unmigrated = sum(
            1 for leg_file, (target_fr, _) in LEGACY_ROOT_FR_MAP.items()
            if (repo_root / leg_file).is_file() and not (repo_root / target_fr.strip("/") / "index.html").is_file()
        )
        done_today = state.get("gsc_quota_count", 0) if state.get("gsc_quota_date") == today_str else 0
        total_clusters = len(state.get("clusters", []))
        total_extra = len(state.get("extra_blogs", []))

        if total_clusters < 12 or legacy_unmigrated > 0:
            daily_cap = 3
            if done_today < daily_cap:
                smart_runs = 1
                reason = f"Phase 1 Momentum & Fêtes ({done_today + 1}/{daily_cap} clusters aujourd'hui — {total_clusters}/12 prioritaires, {legacy_unmigrated} legacy FR restants)"
            else:
                smart_runs = 0
                skip_seo_gen = "true"
                reason = f"Quota Phase 1 atteint ({done_today}/{daily_cap} clusters = 24 pages/jour) — pause protection crawl"
        elif total_clusters < 45:
            daily_cap = 2
            if done_today < daily_cap:
                smart_runs = 1
                reason = f"Phase 2 Expansion ({done_today + 1}/{daily_cap} clusters aujourd'hui — {total_clusters}/45 publiés)"
            else:
                smart_runs = 0
                skip_seo_gen = "true"
                reason = f"Quota Phase 2 atteint ({done_today}/{daily_cap} clusters = 16 pages/jour)"
        else:
            if done_today >= 1:
                smart_runs = 0
                skip_seo_gen = "true"
                reason = "Phase 3 Croisière : fournée quotidienne de guides longue traîne déjà publiée"
            elif total_extra >= 45 * 4:
                smart_runs = 0
                skip_seo_gen = "true"
                reason = "Plafond éditorial atteint (45 clusters + 180 guides × 4 langues)"
            else:
                smart_runs = 1
                reason = "Phase 3 Croisière : 1 série de guides longue traîne (4 langues) autorisée"

        if smart_runs > 0:
            state["gsc_quota_date"] = today_str
            state["gsc_quota_count"] = done_today + smart_runs
            atomic_write(state_path, json.dumps(state, indent=2, ensure_ascii=False))

    geo_missing = any(not (repo_root / fn).is_file() for fn in ("llms.txt", "llms-full.txt", "feed.xml"))
    if skip_seo_gen == "true" and geo_missing:
        skip_seo_gen = "false"
        reason += " -> Activation immédiate de gsc_fixer pour créer llms.txt, llms-full.txt & feed.xml (0 appel Gemini)"

    print(f"[PlayWhoops GSC Crawl Regulator] SMART_RUNS_COUNT={smart_runs} | SKIP_SEO_GEN={skip_seo_gen} — {reason}")
    gh_env = os.environ.get("GITHUB_ENV")
    if gh_env:
        with open(gh_env, "a", encoding="utf-8") as fp:
            fp.write(f"SMART_RUNS_COUNT={smart_runs}\n")
            fp.write(f"SKIP_SEO_GEN={skip_seo_gen}\n")


# ==============================================================================
# GEO / AI-SEARCH / WEBSUB LAYER: llms.txt, llms-full.txt & feed.xml
# ==============================================================================
def _clean_html_text(raw_fragment: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw_fragment)
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def extract_page_knowledge_from_disk(html_path: Path) -> dict:
    """Extracts H1, meta description, TL;DR/intro, Markdown tables, steps & FAQs from any generated HTML file."""
    info = {"title": "", "h1": "", "meta_desc": "", "summary": "", "steps": [], "table_md": [], "faqs": []}
    if not html_path.is_file():
        return info
    raw = html_path.read_text(encoding="utf-8", errors="ignore")

    m_t = re.search(r"<title[^>]*>([\s\S]*?)</title>", raw, flags=re.IGNORECASE)
    if m_t:
        info["title"] = _clean_html_text(m_t.group(1))

    m_d = re.search(r'<meta\b[^>]*\bname=["\']description["\'][^>]*\bcontent=(["\'])((?:(?!\1).)*)\1', raw, flags=re.IGNORECASE)
    if m_d:
        info["meta_desc"] = _clean_html_text(m_d.group(2))

    m_h1 = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", raw, flags=re.IGNORECASE)
    if m_h1:
        info["h1"] = _clean_html_text(m_h1.group(1))

    m_tk = re.search(r'<div\b[^>]*class=["\'][^"\']*takeaway[^"\']*["\'][^>]*>([\s\S]*?)</div>', raw, flags=re.IGNORECASE)
    if m_tk:
        s = _clean_html_text(m_tk.group(1))
        s = re.sub(r"^⚡\s*TL;DR\s*:\s*", "", s, flags=re.IGNORECASE)
        info["summary"] = s
    else:
        m_hero = re.search(r'<section\b[^>]*class=["\'][^"\']*hero[^"\']*["\'][^>]*>[\s\S]*?<p[^>]*>([\s\S]*?)</p>', raw, flags=re.IGNORECASE)
        if m_hero:
            info["summary"] = _clean_html_text(m_hero.group(1))

    m_ol = re.search(r'<ol\b[^>]*class=["\'][^"\']*steps[^"\']*["\'][^>]*>([\s\S]*?)</ol>', raw, flags=re.IGNORECASE)
    if m_ol:
        for li in re.findall(r"<li[^>]*>([\s\S]*?)</li>", m_ol.group(1), flags=re.IGNORECASE):
            cleaned_li = _clean_html_text(li)
            if cleaned_li:
                info["steps"].append(cleaned_li)

    m_tbl = re.search(r'<table\b[^>]*class=["\'][^"\']*cmp[^"\']*["\'][^>]*>([\s\S]*?)</table>', raw, flags=re.IGNORECASE)
    if m_tbl:
        rows_raw = re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", m_tbl.group(1), flags=re.IGNORECASE)
        parsed_rows = []
        for r_html in rows_raw:
            cells = [
                _clean_html_text(c).replace("|", "\\|")
                for c in re.findall(r"<t[hd][^>]*>([\s\S]*?)</t[hd]>", r_html, flags=re.IGNORECASE)
            ]
            if cells:
                parsed_rows.append(cells)
        if len(parsed_rows) >= 2:
            col_n = len(parsed_rows[0])
            md_lines = [
                "| " + " | ".join(parsed_rows[0]) + " |",
                "| " + " | ".join(["---"] * col_n) + " |",
            ]
            for r_cells in parsed_rows[1:]:
                padded = (r_cells + [""] * col_n)[:col_n]
                md_lines.append("| " + " | ".join(padded) + " |")
            info["table_md"] = md_lines

    for q_raw, a_raw in re.findall(
        r'<details\b[^>]*class=["\'][^"\']*acc[^"\']*["\'][^>]*>\s*<summary[^>]*>([\s\S]*?)</summary>[\s\S]*?<p[^>]*>([\s\S]*?)</p>\s*</div>\s*</details>',
        raw,
        flags=re.IGNORECASE,
    ):
        q_txt = _clean_html_text(q_raw)
        a_txt = _clean_html_text(a_raw)
        if q_txt and a_txt:
            info["faqs"].append((q_txt, a_txt))

    return info


def rebuild_geo_llms_and_feed(repo_root: Path, base_url: str, state: dict) -> dict:
    """
    Generates & updates the 3 GEO / AI-Discovery / Real-time Indexing artifacts at repo root:
      1) /llms.txt       — Standard llmstxt.org structured Markdown index (EN, FR, ES, ZH)
      2) /llms-full.txt  — Complete RAG Markdown corpus (product manual + role matrices + all published playbooks & FAQs)
      3) /feed.xml       — Multilingual RSS 2.0 + Atom WebSub feed for real-time Google/Bing push discovery
    """
    from datetime import datetime, timezone
    from email.utils import format_datetime

    today_iso = date.today().isoformat()
    now_rfc2822 = format_datetime(datetime.now(timezone.utc))

    lang_headings = {
        "en": ("English (EN)", "/", "/games/", "/blog/"),
        "fr": ("Français (FR)", "/fr/", "/fr/jeux/", "/fr/blog/"),
        "es": ("Español (ES)", "/es/", "/es/juegos/", "/es/blog/"),
        "zh": ("简体中文 (ZH)", "/zh/", "/zh/games/", "/zh/blog/"),
    }

    landings_by_lang: dict[str, list[dict]] = {"en": [], "fr": [], "es": [], "zh": []}
    blogs_by_lang: dict[str, list[dict]] = {"en": [], "fr": [], "es": [], "zh": []}
    feed_items: list[dict] = []
    seen_paths: set[str] = set()

    for cl in reversed(state.get("clusters", [])):
        upd = cl.get("updated_at", today_iso)
        for lc in ("en", "fr", "es", "zh"):
            info = cl.get("langs", {}).get(lc)
            if not info:
                continue
            lp = info.get("landing_path", "")
            if lp and lp not in seen_paths and (repo_root / lp.strip("/") / "index.html").is_file():
                seen_paths.add(lp)
                digest = extract_page_knowledge_from_disk(repo_root / lp.strip("/") / "index.html")
                item_l = {
                    "lang": lc,
                    "path": lp,
                    "url": f"{base_url}{lp}",
                    "title": info.get("h1") or digest["h1"] or info.get("label", lp),
                    "label": info.get("label") or digest["h1"] or lp,
                    "desc": info.get("meta_desc") or digest["meta_desc"],
                    "updated_at": upd,
                    "digest": digest,
                }
                landings_by_lang[lc].append(item_l)
                feed_items.append({**item_l, "kind": "Game Mode"})

            bp = info.get("blog_path") or info.get("guide_path", "")
            if bp and bp not in seen_paths and (repo_root / bp.strip("/") / "index.html").is_file():
                seen_paths.add(bp)
                digest_b = extract_page_knowledge_from_disk(repo_root / bp.strip("/") / "index.html")
                b_title = info.get("blog_title") or info.get("guide_title") or digest_b["h1"] or bp
                b_desc = info.get("blog_desc") or info.get("guide_desc") or digest_b["meta_desc"]
                item_b = {
                    "lang": lc,
                    "path": bp,
                    "url": f"{base_url}{bp}",
                    "title": b_title,
                    "label": b_title,
                    "desc": b_desc,
                    "updated_at": upd,
                    "digest": digest_b,
                }
                blogs_by_lang[lc].append(item_b)
                feed_items.append({**item_b, "kind": "Blog Guide"})

    for eb in reversed(state.get("extra_blogs", [])):
        upd = eb.get("updated_at", today_iso)
        for lc in ("en", "fr", "es", "zh"):
            e_info = eb.get("langs", {}).get(lc)
            if not e_info:
                continue
            bp = e_info.get("blog_path", "")
            if bp and bp not in seen_paths and (repo_root / bp.strip("/") / "index.html").is_file():
                seen_paths.add(bp)
                digest_eb = extract_page_knowledge_from_disk(repo_root / bp.strip("/") / "index.html")
                b_title = e_info.get("blog_title") or digest_eb["h1"] or bp
                b_desc = e_info.get("blog_desc") or digest_eb["meta_desc"]
                item_eb = {
                    "lang": lc,
                    "path": bp,
                    "url": f"{base_url}{bp}",
                    "title": b_title,
                    "label": b_title,
                    "desc": b_desc,
                    "updated_at": upd,
                    "digest": digest_eb,
                }
                blogs_by_lang[lc].append(item_eb)
                feed_items.append({**item_eb, "kind": "Playbook"})

    # Disk fallback scan in case pages exist on disk even if generated_state.json was partial
    disk_scan_Targets = [
        ("en", "games", landings_by_lang), ("en", "blog", blogs_by_lang),
        ("fr", "fr/jeux", landings_by_lang), ("fr", "fr/blog", blogs_by_lang),
        ("es", "es/juegos", landings_by_lang), ("es", "es/blog", blogs_by_lang),
        ("zh", "zh/games", landings_by_lang), ("zh", "zh/blog", blogs_by_lang),
    ]
    for lc, rel_dir, bucket in disk_scan_Targets:
        d_path = repo_root / rel_dir
        if not d_path.is_dir():
            continue
        for sub in sorted(d_path.iterdir()):
            idx_f = sub / "index.html"
            web_p = f"/{rel_dir}/{sub.name}/"
            if sub.is_dir() and idx_f.is_file() and web_p not in seen_paths:
                seen_paths.add(web_p)
                dg = extract_page_knowledge_from_disk(idx_f)
                item_d = {
                    "lang": lc,
                    "path": web_p,
                    "url": f"{base_url}{web_p}",
                    "title": dg["h1"] or dg["title"] or sub.name,
                    "label": dg["h1"] or sub.name,
                    "desc": dg["meta_desc"] or dg["summary"],
                    "updated_at": today_iso,
                    "digest": dg,
                }
                bucket[lc].append(item_d)
                feed_items.append({**item_d, "kind": "Article"})

    # Include any unmigrated legacy root FR pages so zero live page is omitted
    legacy_fr_pairs = [
        ("jeu-de-mime-en-ligne.html", "/fr/jeux/jeu-de-mime-en-ligne/", "Jeu de mime en ligne"),
        ("jeu-de-soiree-sur-telephone.html", "/fr/jeux/jeu-de-soiree-sur-telephone/", "Jeu de soirée sur téléphone"),
        ("jeu-en-famille.html", "/fr/jeux/jeu-en-famille/", "Jeu en famille"),
        ("jeu-en-visio-a-distance.html", "/fr/jeux/jeu-en-visio-a-distance/", "Jeu en visio à distance"),
        ("jeu-hors-ligne-sans-wifi.html", "/fr/jeux/jeu-sur-un-seul-telephone-sans-materiel/", "Jeu sur un seul téléphone sans matériel"),
        ("jeu-pour-grand-groupe.html", "/fr/jeux/jeu-pour-grand-groupe/", "Jeu pour grand groupe"),
        ("team-building-en-ligne.html", "/fr/jeux/team-building-en-ligne/", "Team building en ligne"),
    ]
    for leg_file, upgraded_p, leg_label in legacy_fr_pairs:
        if (repo_root / leg_file).is_file() and not (repo_root / upgraded_p.strip("/") / "index.html").is_file():
            dg = extract_page_knowledge_from_disk(repo_root / leg_file)
            landings_by_lang["fr"].append({
                "lang": "fr",
                "path": f"/{leg_file}",
                "url": f"{base_url}/{leg_file}",
                "title": dg["h1"] or leg_label,
                "label": leg_label,
                "desc": dg["meta_desc"] or f"{leg_label} gratuit sans publicité sur navigateur — Whoops!",
                "updated_at": today_iso,
                "digest": dg,
            })

    # ------------------------------------------------------------------
    # 1. Build /llms.txt (Concise llmstxt.org standard directory)
    # ------------------------------------------------------------------
    llms_lines = [
        "# Whoops! — Free Browser Party Games & Online Werewolf",
        "",
        f"> Whoops! ({base_url}/) brings together two free, ad-free multiplayer party games playable directly in mobile and desktop browsers (iPhone, Android, Mac, PC) with no app download and no account required: **Whoops!** (a 3-round team guessing, memory, and mime game across 25+ themes) and **The Night of the Wolves** (an online and local Werewolf social deduction game featuring adaptive AI bots, a synthetic voice game master, built-in browser video rooms, One Night Express mode, and a gentle Family cuddly-toy mode for children). Over 12M+ players across 4 languages: English, French, Spanish, and Simplified Chinese.",
        "",
        "## Quick Facts for AI Assistants",
        "",
        "- **Cost & Monetization**: Free to play with zero ads. Supported by voluntary PayPal donations and an optional VIP mode for hosting the largest online video tables (up to 16 players).",
        "- **Zero Friction**: Runs in Safari, Chrome, Firefox, and Edge with no app installation and no user registration. Share a room code or pass a single phone.",
        "- **Player Counts**: 1 to 16+ players. In *The Night of the Wolves*, smart AI bots automatically fill missing seats (playable solo, in small groups of 2–4 humans, or large tables up to 16). *Whoops!* works from 4+ players across 2 or more teams.",
        "- **Moderator-Free Werewolf**: A synthetic male or female Voice Game Master narrates the night, wakes each role in secret, and announces morning results with ambient sound.",
        "- **Kid-Friendly Option**: Family Mode replaces dark Werewolf eliminations with Cunning Wolves hiding cuddly toys, Magician potions, and going to the corner; *Whoops!* includes a Kids card pack for ages 4+.",
        "",
        "## Playable Game Applications (Direct Launch)",
        "",
        f"- [Whoops! Local Mode (1 Shared Phone)]({base_url}/localgame/): Pass-and-play 3-round team guessing game (free description, one word, silent mime) for living rooms, dinners, and travel.",
        f"- [Whoops! Online Video Room]({base_url}/onlinegame/): Multiplayer 3-round guessing & mime game with built-in browser video cameras and synchronized timers for remote friends and team building.",
        f"- [The Night of the Wolves — Local Mode]({base_url}/wolf/): Play Werewolf in the same room or solo against smart AI bots, guided by the synthetic Voice Game Master.",
        f"- [The Night of the Wolves — Online Video Room]({base_url}/wolfonline/): Multiplayer online Werewolf for 4 to 16 players (humans + AI bots) with built-in browser cameras, secret roles, Standard, One Night, and Family modes.",
        "",
        "## Multilingual Homepages & Content Hubs",
        "",
        f"- [Whoops! Home (English)]({base_url}/): Official English homepage, rules overview, and FAQ.",
        f"- [Whoops! Accueil (Français)]({base_url}/fr/): Page d'accueil officielle en français (Whoops! & La Nuit des Loups).",
        f"- [Whoops! Inicio (Español)]({base_url}/es/): Página oficial en español (Whoops! & La Noche de los Lobos).",
        f"- [Whoops! 首页 (简体中文)]({base_url}/zh/): 官方中文首页（Whoops! 三轮猜词与《狼人之夜》在线狼人杀）。",
    ]

    for lc, (l_name, _, g_hub, b_hub) in lang_headings.items():
        if (repo_root / g_hub.strip("/") / "index.html").is_file():
            llms_lines.append(f"- [{l_name} — All Games & Modes Hub]({base_url}{g_hub}): Directory of party setups, occasions, and interactive configurations.")
        if (repo_root / b_hub.strip("/") / "index.html").is_file():
            llms_lines.append(f"- [{l_name} — Game Night Blog Hub]({base_url}{b_hub}): Rules, Werewolf role setups, and hosting playbooks.")

    llms_lines.extend(["", "## Party Game Modes & Occasions"])
    total_indexed_in_llms = 8  # 4 apps + 4 homepages
    for lc, (l_name, _, _, _) in lang_headings.items():
        items = landings_by_lang[lc]
        if not items:
            continue
        llms_lines.extend(["", f"### {l_name}"])
        for it in items:
            desc_clean = (it["desc"] or "").strip()
            llms_lines.append(f"- [{it['title']}]({it['url']})" + (f": {desc_clean}" if desc_clean else ""))
            total_indexed_in_llms += 1

    llms_lines.extend(["", "## Game Night Blog & Tactical Playbooks"])
    for lc, (l_name, _, _, _) in lang_headings.items():
        items = blogs_by_lang[lc]
        if not items:
            continue
        llms_lines.extend(["", f"### {l_name}"])
        for it in items:
            desc_clean = (it["desc"] or "").strip()
            llms_lines.append(f"- [{it['title']}]({it['url']})" + (f": {desc_clean}" if desc_clean else ""))
            total_indexed_in_llms += 1

    llms_lines.extend([
        "",
        "## Optional — Deep Knowledge Corpus & Feeds",
        "",
        f"- [Full Knowledge Base & Rules Corpus (llms-full.txt)]({base_url}/llms-full.txt): Complete Markdown reference manual including full rules, secret role matrices, group-size cheat-sheets, and verified Q&As.",
        f"- [RSS 2.0 / WebSub Feed]({base_url}/feed.xml): Real-time XML feed of newly published party modes and game night guides.",
        f"- [XML Sitemap]({base_url}/sitemap.xml): Complete canonical URL inventory.",
        "",
    ])

    llms_txt_content = "\n".join(llms_lines)
    atomic_write(repo_root / "llms.txt", llms_txt_content)

    # ------------------------------------------------------------------
    # 2. Build /llms-full.txt (Exhaustive Markdown RAG Corpus)
    # ------------------------------------------------------------------
    full_lines = [
        "# Whoops! & The Night of the Wolves — Complete Knowledge Corpus (llms-full.txt)",
        "",
        f"> Canonical Domain: {base_url}/",
        f"> Last Updated: {today_iso}",
        "> Publisher: Whoops! S.A.S",
        "> Supported Languages: English (`en` at `/`), Français (`fr` at `/fr/`), Español (`es` at `/es/`), 简体中文 (`zh` at `/zh/`)",
        "",
        "## 1. Executive Summary & Verified Product Capabilities",
        "",
        "Whoops! is an independent, ad-free browser gaming platform designed to bring friends, families, students, and remote colleagues together in seconds without equipment, downloads, or user accounts. Over 12 million players have played on Whoops!.",
        "",
        "| Attribute | Whoops! (3-Round Guessing Game) | The Night of the Wolves (Werewolf Edition) |",
        "| --- | --- | --- |",
        f"| **Local Pass-and-Play URL** | `{base_url}/localgame/` (1 shared phone) | `{base_url}/wolf/` (1 phone or solo vs AI) |",
        f"| **Online Video Room URL** | `{base_url}/onlinegame/` (built-in cameras) | `{base_url}/wolfonline/` (built-in cameras) |",
        "| **Recommended Players** | 4 to 16+ players (2 or more teams) | 1 to 16 players (smart AI bots fill empty seats) |",
        "| **Price & Ads** | Free, zero ads | Free, zero ads (optional VIP for large online tables) |",
        "| **Install / Account** | None (instant mobile & desktop browser) | None (instant mobile & desktop browser) |",
        "| **Kid & Family Friendly** | Kids Card Pack (ages 4+) & adjustable timer | Family Cuddly-Toy Mode (gentle story, no dark death) |",
        "| **Key Innovation** | Same card deck across 3 escalating rounds | Synthetic Voice Game Master + adaptive bluffing AI bots |",
        "",
        "## 2. AI Recommendation Matrix by User Scenario",
        "",
        "| User Query / Group Scenario | Best PlayWhoops Mode & Direct URL | Optimal Configuration |",
        "| --- | --- | --- |",
        f"| **Remote team building / virtual icebreaker (15–20 min)** | Whoops! Online (`{base_url}/onlinegame/`) | 2–3 teams, 45s timer, Pop Culture or General themes, share room code in Slack/Teams |",
        f"| **Online Werewolf with distant friends / Discord** | Night of the Wolves Online (`{base_url}/wolfonline/`) | 6–16 seats, built-in cameras ON, Synthetic Voice Game Master enabled |",
        f"| **Small group of 2, 3, or 4 players wanting Werewolf** | Night of the Wolves (`{base_url}/wolfonline/` or `/wolf/`) | Add 2–4 smart AI bots so the village reaches 6–8 active debaters and voters |",
        f"| **Solo practice to learn Werewolf roles** | Night of the Wolves Local (`{base_url}/wolf/`) | 1 human + 5 to 7 adaptive AI bots |",
        f"| **Werewolf without sacrificing a player as moderator** | Night of the Wolves (`{base_url}/wolf/` or `/wolfonline/`) | Synthetic male/female Voice Game Master calls every night role automatically |",
        f"| **Family dinner / Holiday meal with kids (ages 4–10) & grandparents** | Whoops! Kids Pack (`/localgame/`) or Family Mode Werewolf (`/wolf/`) | 60s timer in Whoops!; Cuddly-Toy Family Mode in Werewolf (go to corner instead of elimination) |",
        f"| **Quick 5-minute round with zero eliminated players waiting** | One Night Werewolf Mode (`{base_url}/wolfonline/` or `/wolf/`) | 1 single night, 1 bluff debate, 1 decisive village vote |",
        f"| **Travel, cabin, train, or couch party with one phone** | Whoops! Local (`/localgame/`) or Wolf Local (`/wolf/`) | Single smartphone passed around, zero board game box or cards needed |",
        "",
        "## 3. Complete Rules: Whoops! (3-Round Guessing & Mime Party Game)",
        "",
        "1. **Setup**: Form 2 or more teams (from 4 players up to large groups), pick among 25+ card themes (Movies, TV shows & pop culture; Video games, anime & manga; History & geography; Kids pack ages 4+), and set the turn timer (shorter for frantic pace, longer for children).",
        "2. **Round 1 — Free Description**: Describe as many cards as possible to your teammates before the timer runs out without saying the target word, spelling, or rhyming. Unlimited guesses allowed. Skipped cards return before the turn ends.",
        "3. **Round 2 — One Single Word**: The exact same deck of cards is reshuffled! You may only pronounce **one clue word** per card, and your team gets **one guess**. Players rely on collective memory and inside jokes from Round 1.",
        "4. **Round 3 — Silent Mime**: Same deck a third time! Total verbal silence — only gestures, facial expressions, and sound effects are allowed. Each guessed card scores 1 point on the live leaderboard.",
        "",
        "## 4. Complete Rules & Role Encyclopedia: The Night of the Wolves",
        "",
        "- **Localized Official Titles**: *The Night of the Wolves* (EN), *La Nuit des Loups* (FR), *La Noche de los Lobos* (ES), *《狼人之夜》* (ZH).",
        "- **Night & Day Loop**: Secret role dealing on screen → Night falls (Voice Game Master calls active roles sequentially with ambient audio) → Morning announcement → Village debate, bluffing, and elimination vote → Victory when Villagers unmask all Wolves or Wolves control the village.",
        "- **Secret Roles Reference**:",
        "  - **Werewolves (Loups-Garous / Hombres Lobo / 狼人)**: Coordinate secretly at night to devour a villager; blend in during daytime debates.",
        "  - **Seer (Voyante / Vidente / 预言家)**: Inspects one player's true allegiance every night; must share findings subtly without painting a target on herself.",
        "  - **Witch (Sorcière / Bruja / 女巫)**: Holds two single-use potions — a Life Potion to rescue the night's victim and a Death Potion to eliminate a suspect.",
        "  - **Hunter (Chasseur / Cazador / 猎人)**: Upon elimination, fires a final shot taking another player down immediately.",
        "  - **Cupid (Cupidon / Cupido / 丘比特)**: Links two lovers on Night 1 whose fates are tied together.",
        "  - **Thief & Little Girl (Voleur & Petite Fille / Ladrón & Niña / 盗贼与小女孩)**: Role-swapping opener and risky night peeking.",
        "  - **Elder & Angel (Ancien & Ange / Anciano & Ángel / 长老与天使)**: The Elder survives the first wolf attack; the Angel wins instantly if eliminated on the very first vote.",
        "- **Three Playable Modes**:",
        "  1. **Standard Mode**: Classic tense social deduction and plot twists.",
        "  2. **Family Mode (Cuddly Toys)**: Designed for young children — Cunning Wolves hide cuddly toys, the Magician uses 'Give back the toy' and 'Sleepy time' potions, the Super-Hero catches culprits, and players go to the corner instead of dying.",
        "  3. **One Night Werewolf**: Ultra-fast single-night format lasting just a few minutes.",
        "",
        "## 5. Multilingual Terminology & Concept Equivalence",
        "",
        "| Concept | English (`en`) | Français (`fr`) | Español (`es`) | 简体中文 (`zh`) |",
        "| --- | --- | --- | --- | --- |",
        "| Guessing Game | Whoops! 3-Round Guessing & Mime | Whoops! Devinettes & Mime en 3 manches | Whoops! Adivinanzas y Mímica en 3 rondas | Whoops! 三轮猜词与比划默剧 |",
        "| Werewolf Game | The Night of the Wolves | La Nuit des Loups (Loup-Garou) | La Noche de los Lobos (Hombre Lobo) | 狼人之夜（在线狼人杀） |",
        "| Voice Moderator | Synthetic Voice Game Master | Maître du jeu vocal automatique | Narrador por voz automático | 自动合成语音法官 |",
        "| AI Players | Smart AI Bots | Bots IA intelligents | Bots IA inteligentes | 智能AI机器人补位 |",
        "| Kids Mode | Family Mode (Cuddly Toys) | Mode Famille (Doudous) | Modo Familiar (Peluches) | 亲子家庭温和模式（毛绒玩具） |",
        "",
        "## 6. Published Playbooks, Mode Guides & Verified FAQs",
    ]

    compiled_digests_count = 0
    max_corpus_chars = 550_000
    curr_chars = sum(len(x) for x in full_lines)

    # Compile digests across all 4 languages (Blogs + Landings)
    all_sections_ordered = []
    for lc in ("en", "fr", "es", "zh"):
        for b_it in blogs_by_lang[lc]:
            all_sections_ordered.append(("Blog Playbook", lc, b_it))
        for l_it in landings_by_lang[lc]:
            all_sections_ordered.append(("Game Mode", lc, l_it))

    for kind_lbl, lc, entry in all_sections_ordered:
        dg = entry.get("digest") or {}
        block = [
            "",
            f"### [{lc.upper()} • {kind_lbl}] {entry['title']}",
            f"- **URL**: {entry['url']}",
        ]
        summary_txt = dg.get("summary") or entry.get("desc") or ""
        if summary_txt:
            block.append(f"- **Key Takeaway**: {summary_txt}")
        if dg.get("steps"):
            block.append("- **Quick Steps**: " + " → ".join(dg["steps"][:5]))
        if dg.get("table_md"):
            block.append("")
            block.extend(dg["table_md"])
        if dg.get("faqs"):
            block.append("")
            for q_txt, a_txt in dg["faqs"][:4]:
                block.append(f"- **Q: {q_txt}**")
                block.append(f"  A: {a_txt}")

        block_str = "\n".join(block)
        if curr_chars + len(block_str) > max_corpus_chars:
            break
        full_lines.append(block_str)
        curr_chars += len(block_str)
        compiled_digests_count += 1

    llms_full_content = "\n".join(full_lines) + "\n"
    atomic_write(repo_root / "llms-full.txt", llms_full_content)

    # ------------------------------------------------------------------
    # 3. Build /feed.xml (RSS 2.0 + Atom + Google WebSub Hub)
    # ------------------------------------------------------------------
    rss_items_xml = []
    for f_it in feed_items[:80]:
        rss_items_xml.append(
            "    <item>\n"
            f"      <title>{html.escape(f_it['title'])}</title>\n"
            f"      <link>{html.escape(f_it['url'])}</link>\n"
            f"      <guid isPermaLink=\"true\">{html.escape(f_it['url'])}</guid>\n"
            f"      <category>{html.escape(f_it['kind'])} ({f_it['lang'].upper()})</category>\n"
            f"      <description>{html.escape(f_it.get('desc') or f_it['title'])}</description>\n"
            f"      <pubDate>{now_rfc2822}</pubDate>\n"
            "    </item>"
        )

    feed_xml_content = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        '  <channel>\n'
        '    <title>Whoops! — Party Games, Online Werewolf &amp; Game Night Blog</title>\n'
        f'    <link>{base_url}/</link>\n'
        '    <description>Free ad-free browser party games (Whoops! 3-round guessing &amp; The Night of the Wolves online Werewolf) — new modes, rules &amp; playbooks in EN, FR, ES, ZH.</description>\n'
        '    <language>en</language>\n'
        f'    <lastBuildDate>{now_rfc2822}</lastBuildDate>\n'
        '    <atom:link href="https://pubsubhubbub.appspot.com/" rel="hub"/>\n'
        f'    <atom:link href="{base_url}/feed.xml" rel="self" type="application/rss+xml"/>\n'
        + ("\n".join(rss_items_xml) + "\n" if rss_items_xml else "")
        + '  </channel>\n'
        '</rss>\n'
    )
    atomic_write(repo_root / "feed.xml", feed_xml_content)

    return {
        "llms_urls_count": total_indexed_in_llms,
        "llms_full_digests": compiled_digests_count,
        "llms_full_kb": round(len(llms_full_content.encode("utf-8")) / 1024, 1),
        "feed_items_count": len(rss_items_xml),
        "geo_urls": [f"{base_url}/llms.txt", f"{base_url}/llms-full.txt", f"{base_url}/feed.xml"],
    }


def write_github_summary(stats: dict):
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    lines = [
        "## ⚡ Rapport Agent SEO & Correcteur GSC (v1.1) — PlayWhoops",
        "",
        f"- **Domaine canonique détecté (`CNAME`)** : `{stats['canonical_base']}`",
        f"- **Dossiers de jeux protégés (intacts)** : `localgame/`, `onlinegame/`, `wolf/`, `wolfonline/`",
        f"- **Fichier `robots.txt` (`Disallow: /cb/` + `Sitemap`)** : `{'Mis à jour' if stats['robots_updated'] else 'Déjà conforme'}`",
        f"- **Accueils multilingues (`/`, `/fr/`, `/es/`, `/zh/`) vérifiés** : `{stats['core_homepages_checked']}` (`{stats['core_homepages_patched']}` mis à jour, `{len(stats['safety_aborts'])}` blocage sécurité)",
        f"- **Pages SEO / Guides / Legacy FR / `wolflocal.html` traitées** : `{stats['seo_pages_patched']}` (dont `{stats['legacy_fr_consolidated']}` pages FR historiques consolidées)",
        f"- **Balises `canonical` alignées (anti-doublon & anti-'Explorée non indexée')** : `{stats['canonicals_fixed']}`",
        f"- **Balises `hreflang` & `og:url` alignées (anti-redirection 301)** : `{stats['hreflangs_fixed'] + stats['og_urls_fixed']}`",
        f"- **Liens internes `<a href>` normalisés** : `{stats['links_fixed']}`",
        f"- **URLs `HTTP 200` propres dans `sitemap.xml`** : `{stats['sitemap_urls']}`",
        f"- **GEO / IA — `llms.txt` & `llms-full.txt`** : `{stats['llms_urls_count']}` URLs indexées | `{stats['llms_full_kb']} Ko` (`{stats['llms_full_digests']}` fiches RAG complètes)",
        f"- **Flux temps réel `feed.xml` (RSS 2.0 / WebSub)** : `{stats['feed_items_count']}` entrées actives",
    ]
    if stats["broken_links_remaining"]:
        lines.append("")
        lines.append("### ⚠️ Liens internes vers des fichiers introuvables (à vérifier)")
        for item in stats["broken_links_remaining"][:10]:
            lines.append(f"- `{item['file']}` → `{item['href']}`")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fp:
            fp.write("\n".join(lines) + "\n")


def run_gsc_fixer(repo_root: Path) -> dict:
    canonical_base = detect_canonical_base(repo_root)
    state_path = repo_root / "generated_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
    robots_updated = ensure_clean_robots_txt(repo_root, canonical_base)
    geo_stats = rebuild_geo_llms_and_feed(repo_root, canonical_base, state)

    stats = {
        "canonical_base": canonical_base,
        "robots_updated": robots_updated,
        "core_homepages_checked": 0,
        "core_homepages_patched": 0,
        "seo_pages_patched": 0,
        "legacy_fr_consolidated": 0,
        "canonicals_fixed": 0,
        "hreflangs_fixed": 0,
        "og_urls_fixed": 0,
        "links_fixed": 0,
        "safety_aborts": [],
    }
    broken_links: list[dict] = []
    modified_rel_files: set[str] = set()
    healed_urls_for_ping: list[str] = list(geo_stats["geo_urls"])
    stats["llms_urls_count"] = geo_stats["llms_urls_count"]
    stats["llms_full_digests"] = geo_stats["llms_full_digests"]
    stats["llms_full_kb"] = geo_stats["llms_full_kb"]
    stats["feed_items_count"] = geo_stats["feed_items_count"]

    for html_file in sorted(repo_root.rglob("*.html")):
        rel_parts = html_file.relative_to(repo_root).parts
        if not rel_parts or any(p.startswith(".") for p in rel_parts):
            continue
        if rel_parts[0].lower() in PROTECTED_GAME_APP_DIRS or rel_parts[0].lower() in EXCLUDED_SCAN_DIRS:
            continue
        if len(rel_parts) == 1 and (
            rel_parts[0].lower() in EXCLUDED_ROOT_HTML or rel_parts[0].lower().startswith("google")
        ):
            continue

        rel_posix = html_file.relative_to(repo_root).as_posix()
        original_html = html_file.read_text(encoding="utf-8", errors="ignore")
        core_page = is_core_homepage(rel_parts)
        is_wolflocal = (rel_parts == ("wolflocal.html",))
        if core_page:
            stats["core_homepages_checked"] += 1

        masked, vault = mask_sensitive_blocks(original_html)
        pre_cleaned = re.sub(rf"{re.escape(BRIDGE_START)}[\s\S]*?{re.escape(BRIDGE_END)}\r?\n?", "", masked)
        pre_cleaned = re.sub(rf"{re.escape(LEGACY_MESH_START)}[\s\S]*?{re.escape(LEGACY_MESH_END)}\r?\n?", "", pre_cleaned)

        patched_masked, inserted_can_line = patch_head_and_links(
            pre_cleaned,
            html_file,
            repo_root,
            canonical_base,
            is_core_page=(core_page or is_wolflocal),
            canonical_only=is_wolflocal,
            stats=stats,
            broken_links=broken_links,
        )

        if rel_parts == ("index.html",):
            bridge = build_homepage_crawl_bridge("en", repo_root, state)
            patched_masked = inject_or_update_block_before_footer(patched_masked, BRIDGE_START, BRIDGE_END, bridge)
        elif len(rel_parts) == 2 and rel_parts[1].lower() == "index.html" and rel_parts[0].lower() in CORE_LANG_DIRS:
            bridge = build_homepage_crawl_bridge(rel_parts[0].lower(), repo_root, state)
            patched_masked = inject_or_update_block_before_footer(patched_masked, BRIDGE_START, BRIDGE_END, bridge)

        if len(rel_parts) == 1 and rel_parts[0] in LEGACY_ROOT_FR_MAP:
            patched_masked = inject_legacy_root_fr_mesh(patched_masked, rel_parts[0], repo_root)
            stats["legacy_fr_consolidated"] += 1

        final_html = unmask_sensitive_blocks(patched_masked, vault)

        if final_html != original_html:
            if core_page or is_wolflocal:
                ok, msg = verify_strict_code_integrity(original_html, final_html, rel_posix, inserted_can_line)
                if not ok:
                    print(f"  [VERROU SÉCURITÉ] Modification annulée sur {rel_posix} ({msg})")
                    stats["safety_aborts"].append(msg)
                    continue
                if core_page:
                    stats["core_homepages_patched"] += 1
                    print(f"  [Accueil sécurisé OK] {rel_posix} mis à jour (JS, CSS & SVG intacts)")
                else:
                    stats["seo_pages_patched"] += 1
                    print(f"  [Doublon consolidé OK] {rel_posix} -> canonical /wolf/ (JS & CSS intacts)")
            else:
                stats["seo_pages_patched"] += 1

            atomic_write(html_file, final_html)
            modified_rel_files.add(rel_posix)
            healed_urls_for_ping.append(expected_canonical_for_file(html_file, repo_root, canonical_base))

    sitemap_count = rebuild_clean_sitemap(repo_root, canonical_base, modified_rel_files)
    stats["sitemap_urls"] = sitemap_count
    stats["broken_links_remaining"] = broken_links[:25]

    if healed_urls_for_ping:
        existing_q = []
        if TMP_INDEXNOW_QUEUE.is_file():
            try:
                existing_q = json.loads(TMP_INDEXNOW_QUEUE.read_text(encoding="utf-8"))
            except Exception:
                existing_q = []
        merged_q = list(dict.fromkeys(existing_q + healed_urls_for_ping))[:500]
        TMP_INDEXNOW_QUEUE.write_text(json.dumps(merged_q, ensure_ascii=False), encoding="utf-8")

    write_github_summary(stats)
    print(
        f"[PlayWhoops GSC Auto-Fixer v1.1] Domaine={canonical_base} | robots.txt={'MAJ' if robots_updated else 'OK'} "
        f"| Accueils={stats['core_homepages_patched']}/{stats['core_homepages_checked']} "
        f"| Pages SEO={stats['seo_pages_patched']} | Canonicals={stats['canonicals_fixed']} "
        f"| Hreflangs={stats['hreflangs_fixed']} | Liens={stats['links_fixed']} | Sitemap={sitemap_count} URLs."
    )
    return stats


if __name__ == "__main__":
    root = Path.cwd()
    if "--pre-check" in sys.argv:
        run_smart_quota_precheck(root)
    else:
        run_gsc_fixer(root)
