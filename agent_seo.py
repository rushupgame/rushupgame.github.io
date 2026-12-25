#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PlayWhoops Multilingual SEO & GEO Autonomous Agent (v1.1 - Calibrated on GSC Dec 2026 Export)
Target site: https://www.playwhoops.com (GitHub Pages: rushupgame/rushupgame.github.io)
Languages: EN (root /), FR (/fr/), ES (/es/), ZH (/zh/)
Generates:
  - High-converting SEO/GEO Landing Pages with Interactive Party & Role Planner (#whoops-party-planner)
  - Deep Tactical Playbooks & Party Guides (Blog articles)
  - Automatic 8 Localized Hub Pages (/games/, /guides/, /fr/jeux/, /fr/guides/, /es/juegos/, /es/guias/, /zh/games/, /zh/guides/)
  - Bidirectional hreflang (en, fr, es, zh, x-default) + JSON-LD (SoftwareApplication, Article, FAQPage, BreadcrumbList)
  - IndexNow ownership key + live HTTP 200 verification + IndexNow & WebSub pings
"""

import os
import re
import sys
import time
import json
import html
import hashlib
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path
from datetime import date
from typing import Literal
from pydantic import BaseModel, Field

DEFAULT_HOST = "www.playwhoops.com"
STATE_FILE = Path("generated_state.json")
TMP_INDEXNOW_QUEUE = Path("/tmp/playwhoops_indexnow_urls.json")

MODEL_WATERFALL = [
    m.strip()
    for m in os.environ.get(
        "GEMINI_MODELS",
        "gemini-2.5-flash,gemini-2.5-flash-lite",
    ).split(",")
    if m.strip()
]

# Language architecture aligned with playwhoops.com
LANG_CONFIG = {
    "en": {
        "html_lang": "en",
        "og_locale": "en_US",
        "lang_label": "English",
        "home_path": "/",
        "landing_prefix": "/games",
        "guide_prefix": "/guides",
        "hub_landing_title": "Free Phone Party Games & Online Werewolf Modes | Whoops!",
        "hub_landing_h1": "All Party Games, Modes & Group Setups",
        "hub_landing_desc": "Explore every way to play Whoops! (3-round guessing & mime game) and The Night of the Wolves (online & local Werewolf with smart bots and voice narrator).",
        "hub_guide_title": "Game Night Playbooks, Rules & Party Guides | Whoops!",
        "hub_guide_h1": "Game Night Playbooks, Rules & Group Ideas",
        "hub_guide_desc": "Practical rules, role combinations, remote team-building formats and party game ideas for 2 to 16+ players — free, browser-based and ad-free.",
        "nav_whoops": "🎯 Whoops!",
        "nav_wolves": "🐺 Night of the Wolves",
        "nav_games_hub": "🎮 All Modes",
        "nav_guides_hub": "📘 Guides",
        "cta_whoops_local": "📱 Play Whoops! Local",
        "cta_whoops_online": "🎥 Play Whoops! Online (Video)",
        "cta_wolf_local": "🌙 Play Werewolf Local",
        "cta_wolf_online": "🎥 Play Werewolf Online (Video)",
        "badges": ["Free to play", "Zero ads", "No app, no account", "1 to 16+ players"],
        "planner_title": "⚡ Instant Party & Role Setup Calculator",
        "planner_sub": "Pick your group size and setting to get the optimal Whoops! or Werewolf configuration in one click.",
        "planner_players": "Number of players",
        "planner_setting": "Where are you playing?",
        "planner_same_room": "📱 Same room (1 phone)",
        "planner_video": "🎥 Remote / Video room",
        "planner_vibe": "Group vibe",
        "planner_adults": "🔥 Friends / Colleagues",
        "planner_family": "🧸 Kids & Family (gentle)",
        "breadcrumb_home": "Home",
        "breadcrumb_games": "Games & Modes",
        "breadcrumb_guides": "Guides",
        "related_heading": "Explore More Ways to Play & Guides",
        "read_guide_cta": "📘 Read the complete tactical guide:",
        "play_banner_cta": "🎮 Ready to test this setup? Launch a free game room:",
        "faq_heading": "Frequently Asked Questions",
        "footer_tagline": "Free browser party games: 3-round guessing game and online Werewolf with smart bots & voice narrator.",
    },
    "fr": {
        "html_lang": "fr",
        "og_locale": "fr_FR",
        "lang_label": "Français",
        "home_path": "/fr/",
        "landing_prefix": "/fr/jeux",
        "guide_prefix": "/fr/guides",
        "hub_landing_title": "Jeux de Soirée Gratuits sur Téléphone & Loup-Garou en Ligne | Whoops!",
        "hub_landing_h1": "Tous nos Jeux de Soirée, Modes & Configurations",
        "hub_landing_desc": "Découvrez toutes les façons de jouer à Whoops! (jeu de devinettes et mime en 3 manches) et à La Nuit des Loups (Loup-Garou en ligne ou local avec bots intelligents et maître du jeu vocal).",
        "hub_guide_title": "Guides Jeux de Soirée, Règles Loup-Garou & Idées d'Animation | Whoops!",
        "hub_guide_h1": "Guides Pratiques, Règles & Astuces de Soirée",
        "hub_guide_desc": "Règles complètes, compositions de rôles Loup-Garou, idées de team building en visio et animations en famille de 2 à 16+ joueurs sans application ni publicité.",
        "nav_whoops": "🎯 Whoops!",
        "nav_wolves": "🐺 La Nuit des Loups",
        "nav_games_hub": "🎮 Tous les jeux",
        "nav_guides_hub": "📘 Guides",
        "cta_whoops_local": "📱 Jouer à Whoops! en local",
        "cta_whoops_online": "🎥 Whoops! en ligne (visio)",
        "cta_wolf_local": "🌙 Loup-Garou en local",
        "cta_wolf_online": "🎥 Loup-Garou en ligne (visio)",
        "badges": ["Gratuit", "Zéro publicité", "Sans appli ni compte", "De 1 à 16+ joueurs"],
        "planner_title": "⚡ Configurateur Express de Partie & Rôles",
        "planner_sub": "Choisissez le nombre de joueurs et l'ambiance pour obtenir la configuration idéale et lancer la salle en un clic.",
        "planner_players": "Nombre de joueurs",
        "planner_setting": "Comment jouez-vous ?",
        "planner_same_room": "📱 Même pièce (1 téléphone)",
        "planner_video": "🎥 À distance (salle visio)",
        "planner_vibe": "Ambiance du groupe",
        "planner_adults": "🔥 Amis / Collègues",
        "planner_family": "🧸 Enfants & Famille (doux)",
        "breadcrumb_home": "Accueil",
        "breadcrumb_games": "Jeux & Modes",
        "breadcrumb_guides": "Guides",
        "related_heading": "Découvrir d'autres modes de jeu & guides pratiques",
        "read_guide_cta": "📘 Lire le guide complet associé :",
        "play_banner_cta": "🎮 Prêt à lancer la partie ? Ouvrez une salle gratuite sans inscription :",
        "faq_heading": "Questions fréquentes",
        "footer_tagline": "Jeux d'ambiance gratuits sur navigateur : devinettes en 3 manches et Loup-Garou avec bots intelligents et voix narrateur.",
    },
    "es": {
        "html_lang": "es",
        "og_locale": "es_ES",
        "lang_label": "Español",
        "home_path": "/es/",
        "landing_prefix": "/es/juegos",
        "guide_prefix": "/es/guias",
        "hub_landing_title": "Juegos para Fiestas Gratis en Celular y Hombre Lobo Online | Whoops!",
        "hub_landing_h1": "Todos los Juegos de Fiesta, Modos y Ocasiones",
        "hub_landing_desc": "Explora todas las formas de jugar a Whoops! (adivinanzas y mímica en 3 rondas) y La Noche de los Lobos (Hombre Lobo online o local con bots inteligentes y narrador por voz).",
        "hub_guide_title": "Guías de Juegos de Mesa Digitales, Reglas y Dinámicas | Whoops!",
        "hub_guide_h1": "Guías, Reglas de Hombre Lobo e Ideas para Grupos",
        "hub_guide_desc": "Reglas claras, combinaciones de roles, dinámicas de team building remoto y juegos familiares sin anuncios, sin descargas y sin crear cuenta.",
        "nav_whoops": "🎯 Whoops!",
        "nav_wolves": "🐺 La Noche de los Lobos",
        "nav_games_hub": "🎮 Juegos",
        "nav_guides_hub": "📘 Guías",
        "cta_whoops_local": "📱 Jugar Whoops! local",
        "cta_whoops_online": "🎥 Whoops! online (vídeo)",
        "cta_wolf_local": "🌙 Hombre Lobo local",
        "cta_wolf_online": "🎥 Hombre Lobo online (vídeo)",
        "badges": ["Gratis", "Cero anuncios", "Sin app ni registro", "1 a 16+ jugadores"],
        "planner_title": "⚡ Calculador Rápido de Partida y Roles",
        "planner_sub": "Ajusta cuántos jugadores sois y el modo para ver la configuración recomendada y abrir sala al instante.",
        "planner_players": "Número de jugadores",
        "planner_setting": "¿Dónde jugáis?",
        "planner_same_room": "📱 Misma sala (1 móvil)",
        "planner_video": "🎥 A distancia (sala de vídeo)",
        "planner_vibe": "Tipo de grupo",
        "planner_adults": "🔥 Amigos / Trabajo",
        "planner_family": "🧸 Niños y Familia (suave)",
        "breadcrumb_home": "Inicio",
        "breadcrumb_games": "Juegos y Modos",
        "breadcrumb_guides": "Guías",
        "related_heading": "Más modos de juego y guías recomendadas",
        "read_guide_cta": "📘 Leer la guía práctica completa:",
        "play_banner_cta": "🎮 ¿Listos para jugar? Abre una sala gratuita en tu navegador:",
        "faq_heading": "Preguntas frecuentes",
        "footer_tagline": "Juegos de fiesta gratuitos en navegador: adivinanzas en 3 rondas y Hombre Lobo con bots y narrador de voz.",
    },
    "zh": {
        "html_lang": "zh",
        "og_locale": "zh_CN",
        "lang_label": "简体中文 (Simplified Chinese)",
        "home_path": "/zh/",
        "landing_prefix": "/zh/games",
        "guide_prefix": "/zh/guides",
        "hub_landing_title": "免费手机派对游戏与在线狼人杀合集（无广告免下载）| Whoops!",
        "hub_landing_h1": "所有派对游戏模式与多人玩法专区",
        "hub_landing_desc": "探索 Whoops!（三轮猜词与比划默剧游戏）和《狼人之夜》（自带AI机器人与语音法官的在线/本地狼人杀）的全部玩法。",
        "hub_guide_title": "聚会游戏攻略、狼人杀角色配置与远程团建指南 | Whoops!",
        "hub_guide_h1": "狼人杀规则攻略与多人聚会游戏指南",
        "hub_guide_desc": "涵盖2至16人狼人杀板子配置、远程视频破冰团建、家庭亲子温和模式与三轮猜词技巧，网页即开即玩，零广告免注册。",
        "nav_whoops": "🎯 Whoops! 猜词",
        "nav_wolves": "🐺 狼人之夜",
        "nav_games_hub": "🎮 全部玩法",
        "nav_guides_hub": "📘 攻略指南",
        "cta_whoops_local": "📱 Whoops! 同屏本地玩",
        "cta_whoops_online": "🎥 Whoops! 在线视频房",
        "cta_wolf_local": "🌙 狼人之夜 本地单机/同屏",
        "cta_wolf_online": "🎥 狼人之夜 在线视频房",
        "badges": ["完全免费", "零广告干扰", "免下载免注册", "支持1至16+人"],
        "planner_title": "⚡ 一键局数与狼人杀板子配置器",
        "planner_sub": "选择人数与聚会场景，立即获取最佳角色板子或分队建议，一键开房。",
        "planner_players": "玩家人数",
        "planner_setting": "游玩场景",
        "planner_same_room": "📱 线下同处一室（单部手机）",
        "planner_video": "🎥 异地远程连线（内置视频房）",
        "planner_vibe": "聚会氛围",
        "planner_adults": "🔥 朋友聚会 / 团队破冰",
        "planner_family": "🧸 亲子家庭（毛绒玩具温和版）",
        "breadcrumb_home": "首页",
        "breadcrumb_games": "玩法专区",
        "breadcrumb_guides": "攻略指南",
        "related_heading": "探索更多派对玩法与实用攻略",
        "read_guide_cta": "📘 阅读配套深度攻略：",
        "play_banner_cta": "🎮 准备好开局了吗？无需下载，点击直接创建免费房间：",
        "faq_heading": "常见问题解答",
        "footer_tagline": "免费无广告网页派对游戏：三轮猜词默剧与自带AI机器人及语音法官的在线狼人杀。",
    },
}

# 45 High-Intent Clusters (First 7 map directly to the 7 legacy root .html files for smooth canonical consolidation!)
CLUSTERS_ROADMAP = [
    {
        "id": "new-years-eve-party-countdown-games",
        "theme": "night",
        "focus": "both",
        "slugs": {
            "en": "new-years-eve-party-games-for-groups",
            "fr": "jeux-soiree-nouvel-an-reveillon",
            "es": "juegos-nochevieja-ano-nuevo-amigos",
            "zh": "kuanian-paidui-daojishi-youxi"
        },
        "topic": "High-energy New Year's Eve party games before midnight for 4 to 16 guests — instant browser launch, zero cleanup"
    },
    {
        "id": "christmas-holiday-dinner-family-games",
        "theme": "day",
        "focus": "both",
        "slugs": {
            "en": "christmas-holiday-dinner-family-phone-games",
            "fr": "jeux-repas-noel-fetes-en-famille",
            "es": "juegos-cena-navidad-fiestas-familia",
            "zh": "jieri-jiating-jucan-hudong-youxi"
        },
        "topic": "Intergenerational holiday and Christmas dinner table games where 6-year-olds, parents and grandparents play together on one phone"
    },
    {
        "id": "family-kids-party-game",
        "theme": "day",
        "focus": "both",
        "legacy_fr_html": "jeu-en-famille.html",
        "slugs": {
            "en": "family-party-games-kids-adults",
            "fr": "jeu-en-famille",
            "es": "juegos-en-familia-ninos-adultos",
            "zh": "jiating-qinzi-paidui-youxi"
        },
        "topic": "Family game night for kids (ages 4+) and grandparents: Whoops! Kids pack and Family Mode Werewolf with cuddly toys (no dark elimination)"
    },
    {
        "id": "phone-party-game-friends",
        "theme": "day",
        "focus": "both",
        "legacy_fr_html": "jeu-de-soiree-sur-telephone.html",
        "slugs": {
            "en": "phone-party-games-with-friends",
            "fr": "jeu-de-soiree-sur-telephone",
            "es": "juegos-para-fiestas-en-celular",
            "zh": "shouji-paidui-youxi"
        },
        "topic": "Best free party games to play on a single phone or mobile browser with friends (no app download, zero ads)"
    },
    {
        "id": "werewolf-online-free-browser",
        "theme": "night",
        "focus": "wolves",
        "slugs": {
            "en": "werewolf-online-free-browser",
            "fr": "loup-garou-en-ligne-gratuit",
            "es": "hombre-lobo-online-gratis-navegador",
            "zh": "zaixian-langrensha-mianfei-wangyeban"
        },
        "topic": "Play Werewolf (Mafia) online free in browser with built-in video rooms, secret roles, voice narrator and zero ads"
    },
    {
        "id": "large-group-party-games",
        "theme": "night",
        "focus": "both",
        "legacy_fr_html": "jeu-pour-grand-groupe.html",
        "slugs": {
            "en": "party-games-for-large-groups",
            "fr": "jeu-pour-grand-groupe",
            "es": "juegos-para-grupos-grandes",
            "zh": "duoren-dabaotuan-juhui-youxi"
        },
        "topic": "Party games for large groups (8, 10, 12 to 16+ players): multi-team 3-round guessing and big-table online/local Werewolf"
    },
    {
        "id": "video-call-games-long-distance",
        "theme": "night",
        "focus": "both",
        "legacy_fr_html": "jeu-en-visio-a-distance.html",
        "slugs": {
            "en": "games-to-play-on-video-call",
            "fr": "jeu-en-visio-a-distance",
            "es": "juegos-por-videollamada-a-distancia",
            "zh": "yuancheng-shipin-lianxian-youxi"
        },
        "topic": "Multiplayer games to play on video call with long-distance friends and family (built-in browser cameras, synced timers, secret roles)"
    },
    {
        "id": "online-charades-mime-game",
        "theme": "day",
        "focus": "whoops",
        "legacy_fr_html": "jeu-de-mime-en-ligne.html",
        "slugs": {
            "en": "online-charades-mime-game",
            "fr": "jeu-de-mime-en-ligne",
            "es": "juego-de-mimica-online",
            "zh": "zaixian-bihua-caici"
        },
        "topic": "Online charades and 3-round mime party game on browser (local single phone or built-in video room)"
    },
    {
        "id": "single-phone-no-equipment-game",
        "theme": "day",
        "focus": "both",
        "legacy_fr_html": "jeu-hors-ligne-sans-wifi.html",
        "slugs": {
            "en": "pass-and-play-single-phone-games",
            "fr": "jeu-sur-un-seul-telephone-sans-materiel",
            "es": "juegos-un-solo-movil-sin-material",
            "zh": "danbu-shouji-chuanwan-youxi"
        },
        "topic": "Pass-and-play party games around a single phone without board game boxes, cards, or extra equipment (travel, cabin, camping, holidays)"
    },
    {
        "id": "remote-team-building-games",
        "theme": "day",
        "focus": "both",
        "legacy_fr_html": "team-building-en-ligne.html",
        "slugs": {
            "en": "remote-team-building-games-online",
            "fr": "team-building-en-ligne",
            "es": "juegos-team-building-remoto-online",
            "zh": "yuancheng-tuandui-pobing-youxi"
        },
        "topic": "20-minute remote team building and virtual icebreaker games for distributed teams (no software license, no account, instant link in Slack/Teams)"
    },
    {
        "id": "werewolf-with-smart-bots",
        "theme": "night",
        "focus": "wolves",
        "slugs": {
            "en": "werewolf-online-with-bots-small-groups",
            "fr": "loup-garou-avec-bots-intelligents",
            "es": "hombre-lobo-con-bots-inteligentes",
            "zh": "langrensha-ai-jiqiren-peilian"
        },
        "topic": "Playing Werewolf with 1, 2, 3 or 4 players thanks to smart AI bots that debate, bluff, accuse and fill missing seats"
    },
    {
        "id": "werewolf-voice-game-master",
        "theme": "night",
        "focus": "wolves",
        "slugs": {
            "en": "werewolf-without-moderator-voice-narrator",
            "fr": "loup-garou-sans-maitre-du-jeu-voix",
            "es": "hombre-lobo-sin-narrador-voz-automatica",
            "zh": "langrensha-zidong-yuyin-faguan"
        },
        "topic": "Play Werewolf without sacrificing a player as moderator: automatic synthetic male/female voice game master & ambient night audio"
    },
    {
        "id": "one-night-werewolf-online",
        "theme": "night",
        "focus": "wolves",
        "slugs": {
            "en": "one-night-werewolf-online-quick-mode",
            "fr": "loup-garou-une-nuit-express",
            "es": "hombre-lobo-una-noche-partida-rapida",
            "zh": "yiye-langrensha-kuaisu-moshi"
        },
        "topic": "One Night Werewolf fast 5-minute mode: single night, intense bluff debate, one decisive vote, zero player waiting out eliminated"
    },
    {
        "id": "werewolf-kids-cuddly-toys-mode",
        "theme": "night",
        "focus": "wolves",
        "slugs": {
            "en": "werewolf-for-kids-gentle-family-mode",
            "fr": "loup-garou-pour-enfants-mode-famille",
            "es": "hombre-lobo-para-ninos-modo-familiar",
            "zh": "ertong-qinzi-langrensha-wenhe-moshi"
        },
        "topic": "Child-friendly Werewolf without scary deaths: Cunning Wolves hide cuddly toys, Magician potions, Super-Hero and going to the corner"
    },
    {
        "id": "werewolf-roles-guide-combinations",
        "theme": "night",
        "focus": "wolves",
        "slugs": {
            "en": "werewolf-roles-guide-best-setups",
            "fr": "roles-loup-garou-regles-compositions",
            "es": "roles-hombre-lobo-guia-combinaciones",
            "zh": "langrensha-juese-jineng-banzi-peizhi"
        },
        "topic": "Complete Werewolf roles & balanced setups (Seer, Witch, Hunter, Cupid, Thief, Little Girl, Elder, Angel) for 5 to 16 players"
    },
    {
        "id": "social-deduction-games-browser",
        "theme": "night",
        "focus": "wolves",
        "slugs": {
            "en": "best-social-deduction-games-online-free",
            "fr": "meilleurs-jeux-deduction-sociale-bluff",
            "es": "mejores-juegos-deduccion-social-bluff",
            "zh": "shejiao-tuili-qipian-wangye-youxi"
        },
        "topic": "Best free browser social deduction and hidden-role bluffing games for fans of Mafia, Werewolf, Among Us and Secret Hitler"
    },
    {
        "id": "werewolf-discord-zoom-friends",
        "theme": "night",
        "focus": "wolves",
        "slugs": {
            "en": "play-werewolf-on-discord-or-browser-video",
            "fr": "jouer-loup-garou-discord-visio-navigateur",
            "es": "jugar-hombre-lobo-discord-videollamada",
            "zh": "discord-shipin-zaixian-langrensha"
        },
        "topic": "How to host a seamless online Werewolf night for Discord communities, Twitch viewers or friend groups with zero bot commands"
    },
    {
        "id": "werewolf-bluff-strategy-tips",
        "theme": "night",
        "focus": "wolves",
        "slugs": {
            "en": "werewolf-strategy-how-to-bluff-and-win",
            "fr": "strategie-loup-garou-bluffer-gagner",
            "es": "estrategia-hombre-lobo-como-enganar-ganar",
            "zh": "langrensha-fayan-pianren-jiqiao"
        },
        "topic": "Werewolf winning tactics: Seer timing, Witch potion discipline, Hunter mindgames and spotting wolf voting patterns"
    },
    {
        "id": "three-round-guessing-game-times-up-style",
        "theme": "day",
        "focus": "whoops",
        "slugs": {
            "en": "3-round-guessing-game-describe-word-mime",
            "fr": "jeu-devinette-3-manches-decrire-mot-mime",
            "es": "juego-adivinar-3-rondas-describir-palabra-mimica",
            "zh": "sanlun-caici-miaoshu-danci-bihua"
        },
        "topic": "The 3-round memory & guessing party game mechanic (Round 1 free description, Round 2 single word, Round 3 silent mime with the same deck)"
    },
    {
        "id": "heads-up-charades-free-alternative",
        "theme": "day",
        "focus": "whoops",
        "slugs": {
            "en": "free-ad-free-charades-heads-up-alternative",
            "fr": "alternative-gratuite-sans-pub-jeu-devinettes",
            "es": "alternativa-gratis-sin-anuncios-charadas-movil",
            "zh": "mianfei-wuguanggao-shouji-caici-tidai"
        },
        "topic": "Free ad-free browser alternative to paid charades and guessing apps — no subscription paywalls, works on iPhone & Android"
    },
    {
        "id": "movies-tv-pop-culture-party-game",
        "theme": "day",
        "focus": "whoops",
        "slugs": {
            "en": "movie-tv-pop-culture-guessing-party-game",
            "fr": "jeu-devinette-films-series-pop-culture",
            "es": "juego-adivinar-peliculas-series-cultura-pop",
            "zh": "dianying-juji-liuxing-wenhua-caici"
        },
        "topic": "Movies, TV series, celebrities and pop-culture guessing & mime card deck for lively dinner parties and movie buffs"
    },
    {
        "id": "anime-manga-video-games-party-deck",
        "theme": "day",
        "focus": "whoops",
        "slugs": {
            "en": "anime-manga-video-game-party-guessing-game",
            "fr": "jeu-soiree-anime-manga-jeux-video",
            "es": "juego-fiesta-anime-manga-videojuegos",
            "zh": "dongman-youxi-erciyuan-caici-paidui"
        },
        "topic": "Video games, anime and manga guessing party game deck: retro classics, shonen icons and gaming characters to describe and mime"
    },
    {
        "id": "history-geography-quiz-guessing-game",
        "theme": "day",
        "focus": "whoops",
        "slugs": {
            "en": "history-geography-landmarks-guessing-game",
            "fr": "jeu-culture-generale-histoire-geographie",
            "es": "juego-historia-geografia-cultura-general",
            "zh": "lishi-dili-mingren-baike-caici"
        },
        "topic": "History, world capitals, landmarks and famous figures 3-round team guessing game for trivia lovers and family dinners"
    },
    {
        "id": "taboo-forbidden-word-alternative",
        "theme": "day",
        "focus": "whoops",
        "slugs": {
            "en": "word-guessing-team-game-online-local",
            "fr": "jeu-faire-deviner-des-mots-en-equipe",
            "es": "juego-adivinar-palabras-por-equipos",
            "zh": "tuandui-miaoshu-caici-duizhan"
        },
        "topic": "Fast-paced team word-description game online or in the living room with customizable turn timers and live scoreboard"
    },
    {
        "id": "5-minute-meeting-icebreaker-games",
        "theme": "day",
        "focus": "whoops",
        "slugs": {
            "en": "5-minute-virtual-meeting-icebreaker-games",
            "fr": "icebreaker-reunion-visio-5-minutes",
            "es": "rompehielos-reuniones-virtuales-5-minutos",
            "zh": "wufenzhong-yuancheng-huiyi-pobing"
        },
        "topic": "Quick 5-to-15 minute virtual icebreaker games to energize Monday standups, workshops and remote onboarding"
    },
    {
        "id": "birthday-party-games-adults-teens",
        "theme": "day",
        "focus": "both",
        "slugs": {
            "en": "birthday-party-games-teens-adults-phone",
            "fr": "jeux-anniversaire-ados-adultes-telephone",
            "es": "juegos-cumpleanos-adolescentes-adultos-movil",
            "zh": "shengri-paidui-hudong-youxi"
        },
        "topic": "Zero-prep birthday party games for teens and adults: start with high-energy 3-round mime, finish late night with Werewolf"
    },
    {
        "id": "sleepover-slumber-party-games",
        "theme": "night",
        "focus": "both",
        "slugs": {
            "en": "sleepover-games-to-play-in-the-dark",
            "fr": "jeux-soiree-pyjama-entre-amis",
            "es": "juegos-pijamada-fiesta-de-pijamas",
            "zh": "shuiyi-paidui-yejian-youxi"
        },
        "topic": "Best sleepover and late-night games: atmospheric Night of the Wolves narrated in the dark + hilarious silent mime rounds"
    },
    {
        "id": "halloween-spooky-werewolf-party",
        "theme": "night",
        "focus": "wolves",
        "slugs": {
            "en": "halloween-party-werewolf-mystery-game",
            "fr": "jeu-soiree-halloween-loup-garou",
            "es": "juego-fiesta-halloween-hombre-lobo",
            "zh": "wanshengjie-paidui-langrensha"
        },
        "topic": "Atmospheric Halloween party game: dim the lights and let the synthetic Voice Game Master run The Night of the Wolves"
    },
    {
        "id": "bachelor-bachelorette-party-games",
        "theme": "day",
        "focus": "both",
        "slugs": {
            "en": "bachelorette-bachelor-party-icebreaker-games",
            "fr": "jeux-evjf-evg-animation-groupe",
            "es": "juegos-despedida-soltera-soltero",
            "zh": "danshen-paidui-haoyou-hudong-youxi"
        },
        "topic": "Icebreaker games for bachelor and bachelorette weekends (EVJF/EVG) when guests from different friend circles meet for the first time"
    },
    {
        "id": "student-dorm-pregame-party-games",
        "theme": "day",
        "focus": "both",
        "slugs": {
            "en": "college-dorm-student-party-games-free",
            "fr": "jeux-soiree-etudiante-apero-gratuit",
            "es": "juegos-fiesta-universitaria-previa-gratis",
            "zh": "daxuesheng-sushe-juhui-mianfei-youxi"
        },
        "topic": "100% free, zero-ad college dorm and student night party games that run on any smartphone browser without eating storage"
    },
    {
        "id": "road-trip-train-travel-phone-games",
        "theme": "day",
        "focus": "both",
        "slugs": {
            "en": "road-trip-train-airport-games-one-phone",
            "fr": "jeux-trajet-voiture-train-voyage",
            "es": "juegos-viaje-coche-tren-aeropuerto",
            "zh": "lvxing-gaotie-houche-shouji-youxi"
        },
        "topic": "Travel-friendly games for train rides, airport layovers and road-trip passengers using a single phone"
    },
    {
        "id": "camping-cabin-bonfire-night-games",
        "theme": "night",
        "focus": "wolves",
        "slugs": {
            "en": "camping-campfire-werewolf-story-game",
            "fr": "jeu-camping-feu-de-camp-loup-garou",
            "es": "juego-camping-fogata-hombre-lobo",
            "zh": "luying-gouhuo-yejian-langrensha"
        },
        "topic": "Campfire and cabin night social deduction: play Werewolf around the fire with one phone and an atmospheric voice narrator"
    },
    {
        "id": "language-learning-esl-classroom-game",
        "theme": "day",
        "focus": "whoops",
        "slugs": {
            "en": "classroom-language-learning-guessing-game",
            "fr": "jeu-classe-apprendre-langues-vocabulaire",
            "es": "juego-aula-aprender-idiomas-vocabulario",
            "zh": "waiyu-ketang-cihui-hudong-caici"
        },
        "topic": "Ad-free classroom vocabulary & speaking game in English, French, Spanish and Chinese using Whoops! 3-round description & mime"
    },
    {
        "id": "virtual-happy-hour-friday-afterwork",
        "theme": "night",
        "focus": "both",
        "slugs": {
            "en": "virtual-happy-hour-friday-team-games",
            "fr": "jeux-apero-visio-afterwork-equipe",
            "es": "juegos-afterwork-virtual-viernes-equipo",
            "zh": "xuni-xiaban-juhui-tuandui-youxi"
        },
        "topic": "Friday virtual happy hour games that remote colleagues actually enjoy: zero corporate cringe, instant video room, laughs & bluffing"
    },
    {
        "id": "jackbox-free-browser-alternative",
        "theme": "day",
        "focus": "both",
        "slugs": {
            "en": "free-jackbox-style-party-games-no-console",
            "fr": "alternative-gratuite-jackbox-navigateur",
            "es": "alternativa-gratis-jackbox-en-espanol",
            "zh": "mianfei-wangye-paidui-youxi-tidai"
        },
        "topic": "Free browser party games in 4 languages when you don't have a console, Steam install or screen-sharing setup"
    },
    {
        "id": "gartic-skribbl-codenames-game-night-mix",
        "theme": "night",
        "focus": "both",
        "slugs": {
            "en": "browser-party-games-like-codenames-gartic",
            "fr": "jeux-navigateur-entre-amis-sans-inscription",
            "es": "juegos-navegador-con-amigos-sin-registro",
            "zh": "haoyou-lianji-wangye-xiaoyouxi"
        },
        "topic": "Building the ultimate free browser game night playlist: pairing word association, live camera mime and voice-narrated Werewolf"
    },
    {
        "id": "small-group-2-3-4-players-games",
        "theme": "night",
        "focus": "both",
        "slugs": {
            "en": "party-games-for-small-groups-2-3-4-players",
            "fr": "jeux-soiree-petit-groupe-2-3-4-joueurs",
            "es": "juegos-grupos-pequenos-2-3-4-jugadores",
            "zh": "xiaorenshu-2-4-ren-juhui-youxi"
        },
        "topic": "How to play great party & deduction games when you only have 2, 3 or 4 people (2v2 Whoops! + Werewolf filled with smart AI bots)"
    },
    {
        "id": "solo-werewolf-practice-against-ai",
        "theme": "night",
        "focus": "wolves",
        "slugs": {
            "en": "play-werewolf-solo-against-smart-ai-bots",
            "fr": "jouer-loup-garou-solo-contre-ia",
            "es": "jugar-hombre-lobo-solitario-contra-ia",
            "zh": "danren-langrensha-ai-duizhan"
        },
        "topic": "Play Werewolf solo in your browser against adaptive AI bots to master every secret role before game night with friends"
    },
    {
        "id": "couples-double-date-party-games",
        "theme": "day",
        "focus": "both",
        "slugs": {
            "en": "double-date-couples-game-night-ideas",
            "fr": "jeux-soiree-couples-double-date",
            "es": "juegos-noche-de-parejas-amigos",
            "zh": "qinglv-shuangren-haoyou-paidui-youxi"
        },
        "topic": "Couple vs couple 3-round guessing showdowns (where inside jokes shine in Round 2 & 3) and 4-player + bots Werewolf"
    },
    {
        "id": "long-distance-family-grandparents-video",
        "theme": "day",
        "focus": "both",
        "slugs": {
            "en": "video-games-for-grandparents-and-grandkids",
            "fr": "jeux-visio-grands-parents-petits-enfants",
            "es": "juegos-videollamada-abuelos-y-nietos",
            "zh": "yusun-jiating-shipin-hudong-youxi"
        },
        "topic": "Zero-tech-friction video games for distant grandparents and grandkids: tap one room link, cameras open, gentle Family mode"
    },
    {
        "id": "dinner-party-between-courses-games",
        "theme": "day",
        "focus": "whoops",
        "slugs": {
            "en": "15-minute-dinner-table-party-games",
            "fr": "jeux-table-diner-entre-amis-15-minutes",
            "es": "juegos-sobremesa-cena-con-amigos",
            "zh": "wancan-canzhuo-15fenzhong-hudong"
        },
        "topic": "15-minute dinner table and after-dinner games that spark conversation without clearing the dishes"
    },
    {
        "id": "youth-group-camp-counselor-games",
        "theme": "day",
        "focus": "both",
        "slugs": {
            "en": "youth-group-summer-camp-party-games",
            "fr": "jeux-animation-colonie-centre-aere-ados",
            "es": "juegos-campamento-monitores-jovenes",
            "zh": "xialingying-qingshaonian-tuanti-youxi"
        },
        "topic": "Safe, ad-free group games for camp counselors, youth clubs and school trips — works for both 6-year-olds and teenagers"
    },
    {
        "id": "rainy-sunday-cozy-indoor-games",
        "theme": "day",
        "focus": "both",
        "slugs": {
            "en": "rainy-day-indoor-family-games-no-prep",
            "fr": "jeux-dimanche-pluvieux-maison-sans-materiel",
            "es": "juegos-dia-lluvioso-en-casa-familia",
            "zh": "yutian-shinei-jiating-hudong-youxi"
        },
        "topic": "Instant rainy-afternoon indoor games on the couch when kids are bored and board games are missing pieces"
    },
    {
        "id": "no-account-no-download-browser-multiplayer",
        "theme": "night",
        "focus": "both",
        "slugs": {
            "en": "multiplayer-browser-games-no-account-no-install",
            "fr": "jeux-multijoueur-navigateur-sans-compte-sans-installation",
            "es": "juegos-multijugador-navegador-sin-cuenta-ni-descarga",
            "zh": "mianzhuce-mianxiazai-duoren-wangye-youxi"
        },
        "topic": "Why zero-login, zero-install progressive web party games convert 100% of your group into playing within 15 seconds"
    },
    {
        "id": "multilingual-international-friends-game",
        "theme": "day",
        "focus": "both",
        "slugs": {
            "en": "multilingual-party-games-international-friends",
            "fr": "jeux-soiree-multilingues-amis-internationaux",
            "es": "juegos-fiesta-multilingues-amigos-internacionales",
            "zh": "duoyuyan-kuaguo-haoyou-paidui-youxi"
        },
        "topic": "Hosting game night for international, Erasmus or bilingual friend groups across English, French, Spanish and Chinese"
    }
]

CONTINUOUS_GUIDE_ANGLES = [
    ("common-mistakes-and-pro-tips", "7 mistakes that kill the vibe (and exact fixes to keep everyone laughing)"),
    ("step-by-step-host-checklist", "The 10-minute host playbook: balanced teams, timers and room setup"),
    ("best-role-and-theme-combinations", "Best card themes & secret role combinations by player personality"),
    ("icebreaker-to-late-night-schedule", "Complete 90-minute game night run-of-show from icebreaker to finale"),
]


class FeatureCard(BaseModel):
    emoji: str = Field(description="Single expressive emoji")
    title: str = Field(description="Short punchy card title (3-7 words)")
    body: str = Field(description="Concrete explanation (25-45 words)")


class ComparisonRow(BaseModel):
    criterion: str = Field(description="Comparison criterion (e.g. Setup time, Ads & paywalls, Missing players, Remote video)")
    whoops_advantage: str = Field(description="How Whoops! / The Night of the Wolves handles it")
    classic_alternative: str = Field(description="How physical boxes or ad-heavy apps fall short")


class FAQItem(BaseModel):
    question: str = Field(description="Natural search question users ask Google or AI")
    answer: str = Field(description="Direct, factual, self-contained answer (40-75 words)")


class GuideSection(BaseModel):
    heading: str = Field(description="Clear H2 heading")
    paragraphs: list[str] = Field(description="2 or 3 rich, actionable paragraphs (50-90 words each)")
    bullet_tips: list[str] = Field(description="3 concrete bullet tips or rules")


class LocalizedClusterPayload(BaseModel):
    # Landing Page fields
    landing_meta_title: str = Field(description="SEO title (50-62 chars) ending with | Whoops!")
    landing_meta_desc: str = Field(description="High-CTR meta description (135-158 chars)")
    landing_h1: str = Field(description="Compelling H1 matching search intent")
    landing_slogan: str = Field(description="Short punchy pill tagline (5-10 words)")
    landing_intro: str = Field(description="Direct 2-3 sentence answer-first intro (55-85 words)")
    how_it_works_h2: str = Field(description="H2 for how to start & play")
    how_it_works_steps: list[str] = Field(description="4 crisp sequential steps from opening browser to victory")
    features_h2: str = Field(description="H2 for key strengths tailored to this audience")
    feature_cards: list[FeatureCard] = Field(description="4 feature cards")
    comparison_h2: str = Field(description="H2 comparing Whoops! vs physical boxes / typical apps")
    comparison_rows: list[ComparisonRow] = Field(description="4 comparison table rows")
    landing_faqs: list[FAQItem] = Field(description="5 specific FAQs for this landing page")
    card_summary_label: str = Field(description="Short 2-5 word label for hub cards & navigation pills")

    # Companion Guide / Blog Article fields
    guide_slug_suffix: str = Field(description="Clean lowercase ASCII hyphenated slug for the guide (3-7 words, a-z0-9- only, even for zh use pinyin/ascii)")
    guide_meta_title: str = Field(description="Guide SEO title (50-62 chars)")
    guide_meta_desc: str = Field(description="Guide meta description (135-158 chars)")
    guide_h1: str = Field(description="Editorial guide H1 title")
    guide_key_takeaway: str = Field(description="GEO concise summary box answering the core query in 45-70 words")
    guide_sections: list[GuideSection] = Field(description="4 detailed tactical sections")
    guide_faqs: list[FAQItem] = Field(description="3 specific FAQs for the guide")


class ExtraGuidePayload(BaseModel):
    guide_slug: str = Field(description="Clean lowercase ASCII hyphenated slug (a-z0-9- only)")
    guide_meta_title: str = Field(description="SEO title (50-62 chars)")
    guide_meta_desc: str = Field(description="Meta description (135-158 chars)")
    guide_h1: str = Field(description="Editorial guide H1")
    guide_key_takeaway: str = Field(description="Concise summary box (45-70 words)")
    guide_sections: list[GuideSection] = Field(description="4 detailed sections")
    guide_faqs: list[FAQItem] = Field(description="4 FAQs")


def detect_canonical_base(repo_root: Path) -> str:
    cname = repo_root / "CNAME"
    if cname.is_file():
        for line in cname.read_text(encoding="utf-8", errors="ignore").splitlines():
            h = line.strip().lower().replace("https://", "").replace("http://", "").strip("/")
            if h and "playwhoops.com" in h:
                return f"https://{h}"
    return f"https://{DEFAULT_HOST}"


def sanitize_ascii_slug(raw: str, fallback: str) -> str:
    s = re.sub(r"[^a-z0-9-]+", "-", raw.lower().strip())
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s[:68].strip("-") or fallback


def atomic_write(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)


def ensure_indexnow_key_file(repo_root: Path, base_url: str) -> str:
    key = hashlib.sha256(f"playwhoops-indexnow-{base_url}".encode("utf-8")).hexdigest()[:32]
    key_file = repo_root / f"{key}.txt"
    if not key_file.is_file() or key_file.read_text(encoding="utf-8", errors="ignore").strip() != key:
        atomic_write(key_file, key + "\n")
    return key


def call_gemini_structured(prompt: str, schema_cls):
    from google import genai
    from google.genai import types

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY manquant dans les variables d'environnement.")

    client = genai.Client(api_key=api_key)
    last_err = None

    for model_name in MODEL_WATERFALL:
        for attempt in range(2):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=schema_cls,
                        temperature=0.55,
                    ),
                )
                if resp.parsed is not None:
                    return resp.parsed
                data = json.loads(resp.text)
                return schema_cls.model_validate(data)
            except Exception as exc:
                last_err = exc
                msg = str(exc).lower()
                if "404" in msg or "not found" in msg:
                    print(f"  [Gemini] Modèle {model_name} indisponible (404), bascule immédiate...")
                    break
                if attempt == 0:
                    print(f"  [Gemini] Tentative 1 échouée sur {model_name} ({exc}), nouvel essai dans 4s...")
                    time.sleep(4)
                else:
                    print(f"  [Gemini] Bascule depuis {model_name} vers le modèle suivant...")
    raise RuntimeError(f"Échec sur tous les modèles Gemini ({MODEL_WATERFALL}) : {last_err}")


def build_shared_css() -> str:
    """Exact PlayWhoops Glassmorphic Day & Night Design System from index.html."""
    return """
:root{--bg:#f4f5f7;--grad:linear-gradient(135deg,#0f172a 0%,#1e1b4b 50%,#311042 100%);--card:rgba(255,255,255,.88);--bd:rgba(0,0,0,.07);--primary:#ff4757;--primary-h:#ff6b81;--blue:#3b82f6;--warn:#f59e0b;--txt:#1e293b;--mut:#475569;--night:#0e0a1d;--violet:#7c3aed;--gold:#f5b942;--r-lg:30px;--r-md:22px}
html{scroll-behavior:smooth;scroll-padding-top:100px}
*{box-sizing:border-box;margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'PingFang SC','Microsoft YaHei','Noto Sans SC',Helvetica,Arial,sans-serif;-webkit-tap-highlight-color:transparent}
body{background:var(--bg);color:var(--txt);display:flex;flex-direction:column;align-items:center;min-height:100vh;padding:12px 12px 92px;overflow-x:hidden}
body.theme-night{background:radial-gradient(130% 90% at 80% 0%,#26134f 0%,#0b0818 60%);color:#ece8ff}
body.theme-night p,body.theme-night li{color:#c5bddf}
.gt{background:var(--grad);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;color:#1e1b4b}
body.theme-night .gt{background:linear-gradient(135deg,#ffffff 0%,#fde68a 55%,#f5b942 100%);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;color:#fff}
header,main,footer{width:100%;max-width:1080px}
header{position:sticky;top:10px;z-index:1000;margin-bottom:24px}
.nav{background:rgba(255,255,255,.88);backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);border:1px solid var(--bd);border-radius:50px;padding:8px 16px;display:flex;justify-content:space-between;align-items:center;gap:10px;box-shadow:0 10px 30px rgba(0,0,0,.06)}
body.theme-night .nav{background:rgba(20,14,42,.88);border-color:rgba(255,255,255,.14)}
.logo{font-size:1.3rem;font-weight:900;background:linear-gradient(270deg,#ff4757,#ffa502,#ff6b81);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;text-decoration:none}
.nav-r{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.links{display:flex;gap:4px;list-style:none;flex-wrap:wrap}
.links a{color:var(--txt);text-decoration:none;font-size:.82rem;font-weight:700;padding:7px 11px;border-radius:16px;transition:background .2s}
body.theme-night .links a{color:#ece8ff}
.links a:hover{background:rgba(124,58,237,.12)}
.lang{background:rgba(0,0,0,.05);color:var(--txt);border:1px solid var(--bd);padding:5px 9px;border-radius:20px;font-size:.78rem;font-weight:700;cursor:pointer}
body.theme-night .lang{background:rgba(255,255,255,.1);color:#fff;border-color:rgba(255,255,255,.2)}
body.theme-night .lang option{color:#1e293b;background:#fff}
.crumbs{font-size:.83rem;margin-bottom:14px;display:flex;flex-wrap:wrap;gap:6px;align-items:center;opacity:.85}
.crumbs a{color:inherit;text-decoration:none;font-weight:700}.crumbs a:hover{text-decoration:underline}
main{display:flex;flex-direction:column;gap:28px}
.sec{background:var(--card);backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);border:1px solid var(--bd);border-radius:var(--r-lg);padding:clamp(22px,4vw,40px);box-shadow:0 10px 36px rgba(0,0,0,.04)}
body.theme-night .sec{background:rgba(24,17,48,.82);border-color:rgba(255,255,255,.12);box-shadow:0 18px 46px rgba(0,0,0,.35)}
.hero{text-align:center;display:flex;flex-direction:column;align-items:center;gap:16px}
.slogan{background:rgba(255,71,87,.1);border:1px solid rgba(255,71,87,.25);padding:7px 18px;border-radius:999px;font-weight:800;font-size:.86rem;color:var(--primary)}
body.theme-night .slogan{background:rgba(245,185,66,.14);border-color:rgba(245,185,66,.35);color:var(--gold)}
h1{font-size:clamp(1.75rem,4.2vw,2.65rem);font-weight:900;line-height:1.18}
h2{font-size:clamp(1.32rem,3vw,1.8rem);font-weight:800;margin-bottom:12px;line-height:1.25}
h3{font-size:1.12rem;font-weight:800;margin:16px 0 8px}
p{font-size:1.01rem;line-height:1.72;margin-bottom:12px;max-width:78ch}
.hero p{text-align:center;max-width:740px}
.trust{list-style:none;display:flex;flex-wrap:wrap;gap:8px;justify-content:center}
.trust li{background:#fff;border:1px solid var(--bd);border-radius:50px;padding:6px 14px;font-size:.81rem;font-weight:700;color:var(--txt)}
body.theme-night .trust li{background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.15);color:#fff}
.trust li::before{content:'✓ ';color:#16a34a;font-weight:900}
.cta-row{display:flex;flex-wrap:wrap;gap:12px;justify-content:center;margin-top:10px;width:100%}
.btn{background:var(--primary);color:#fff;padding:14px 22px;font-size:.98rem;font-weight:800;border-radius:50px;text-decoration:none;display:inline-flex;align-items:center;justify-content:center;min-height:50px;transition:transform .2s,box-shadow .2s}
.btn:hover{transform:translateY(-2px);box-shadow:0 10px 24px rgba(255,71,87,.3)}
.btn.blue{background:rgba(59,130,246,.12);color:var(--blue);border:1px solid rgba(59,130,246,.35)}
body.theme-night .btn.blue{background:rgba(59,130,246,.22);color:#bfdbfe}
.btn.gold{background:linear-gradient(135deg,#f5b942,#e8932c);color:#221042}
.btn.vio{background:rgba(124,58,237,.2);color:#5b21b6;border:1px solid rgba(124,58,237,.4)}
body.theme-night .btn.vio{color:#e9d5ff;background:rgba(124,58,237,.28);border-color:rgba(167,139,250,.5)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:16px;margin-top:14px}
.cell{background:rgba(255,255,255,.72);border:1px solid var(--bd);border-radius:var(--r-md);padding:20px}
body.theme-night .cell{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.12)}
.cell .ico{font-size:1.75rem;display:block;margin-bottom:8px}
.steps{margin:10px 0 8px 22px;line-height:1.75}.steps li{margin-bottom:8px}
.planner{border:2px solid rgba(255,71,87,.32);background:linear-gradient(180deg,rgba(255,255,255,.95),rgba(248,250,252,.92))}
body.theme-night .planner{border-color:rgba(245,185,66,.4);background:linear-gradient(180deg,rgba(36,22,74,.92),rgba(17,12,36,.94))}
.p-controls{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px;margin:16px 0}
.p-box{background:rgba(0,0,0,.03);border:1px solid var(--bd);border-radius:18px;padding:14px}
body.theme-night .p-box{background:rgba(255,255,255,.05);border-color:rgba(255,255,255,.12)}
.p-box label{display:block;font-weight:800;font-size:.86rem;margin-bottom:8px}
.p-pills{display:flex;gap:6px;flex-wrap:wrap}
.p-pill{flex:1;padding:8px 10px;border-radius:12px;border:1px solid var(--bd);background:#fff;color:var(--txt);font-weight:700;font-size:.81rem;cursor:pointer}
.p-pill.active{background:var(--txt);color:#fff;border-color:var(--txt)}
body.theme-night .p-pill{background:rgba(255,255,255,.08);color:#ece8ff;border-color:rgba(255,255,255,.16)}
body.theme-night .p-pill.active{background:var(--gold);color:#1e1338;border-color:var(--gold)}
.p-out{background:rgba(59,130,246,.07);border:1px solid rgba(59,130,246,.25);border-radius:20px;padding:18px;margin-top:10px;display:flex;flex-direction:column;gap:10px}
body.theme-night .p-out{background:rgba(245,185,66,.09);border-color:rgba(245,185,66,.3)}
.cmp-wrap{overflow-x:auto;margin-top:12px}
table.cmp{width:100%;border-collapse:collapse;font-size:.93rem}
table.cmp th,table.cmp td{padding:12px 14px;border-bottom:1px solid var(--bd);text-align:left}
body.theme-night table.cmp th,body.theme-night table.cmp td{border-color:rgba(255,255,255,.12)}
table.cmp th{font-weight:800;background:rgba(0,0,0,.03)}
body.theme-night table.cmp th{background:rgba(255,255,255,.06)}
.takeaway{background:rgba(245,158,11,.1);border-left:4px solid var(--warn);border-radius:16px;padding:16px 20px;margin:10px 0}
.acc{background:rgba(255,255,255,.65);border:1px solid var(--bd);border-radius:18px;margin-top:10px;overflow:hidden}
body.theme-night .acc{background:rgba(255,255,255,.05);border-color:rgba(255,255,255,.12)}
.acc summary{cursor:pointer;list-style:none;padding:14px 18px;font-weight:800;display:flex;justify-content:space-between;align-items:center}
.acc summary::-webkit-details-marker{display:none}
.acc summary::after{content:'+';font-size:1.3rem;color:var(--primary)}
body.theme-night .acc summary::after{color:var(--gold)}
.acc[open] summary::after{content:'−'}
.acc-b{padding:0 18px 14px}
.mesh-pills{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.mesh-pill{display:inline-block;padding:8px 14px;border-radius:999px;text-decoration:none;font-weight:700;font-size:.84rem;background:#fff;color:var(--txt);border:1px solid var(--bd);transition:transform .15s}
body.theme-night .mesh-pill{background:rgba(255,255,255,.08);color:#fff;border-color:rgba(255,255,255,.18)}
.mesh-pill:hover{transform:translateY(-2px)}
footer{background:var(--card);border:1px solid var(--bd);border-radius:var(--r-lg);padding:28px;margin-top:36px;font-size:.88rem}
body.theme-night footer{background:rgba(20,14,42,.88);border-color:rgba(255,255,255,.12)}
.ft-links{display:flex;flex-wrap:wrap;gap:14px;margin-top:12px}
.ft-links a{color:inherit;opacity:.85;text-decoration:none;font-weight:600}.ft-links a:hover{text-decoration:underline;opacity:1}
@media(max-width:720px){.links{display:none}.cta-row .btn{width:100%}}
"""


def build_lang_switcher(lang_map: dict[str, str], current_lang: str) -> str:
    flags = {"en": "🇬🇧 EN", "fr": "🇫🇷 FR", "es": "🇪🇸 ES", "zh": "🇨🇳 ZH"}
    opts = []
    for lc in ("en", "fr", "es", "zh"):
        target = lang_map.get(lc, LANG_CONFIG[lc]["home_path"])
        sel = " selected" if lc == current_lang else ""
        opts.append(f'<option value="{html.escape(target)}"{sel}>{flags[lc]}</option>')
    return f'<select class="lang" aria-label="Language" onchange="window.location.href=this.value">{"".join(opts)}</select>'


def build_favicon_tags(repo_root: Path | None = None) -> str:
    root = repo_root or Path.cwd()
    tags = []
    if (root / "favicon.ico").is_file():
        tags.append('<link rel="icon" href="/favicon.ico" sizes="48x48">')
    if (root / "favicon.svg").is_file():
        tags.append('<link rel="icon" type="image/svg+xml" href="/favicon.svg">')
    if (root / "android-chrome-192x192.png").is_file():
        tags.append('<link rel="icon" type="image/png" sizes="192x192" href="/android-chrome-192x192.png">')
    if (root / "apple-touch-icon.png").is_file():
        tags.append('<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">')
    if not tags:
        tags.append('{build_favicon_tags()}')
    return "\n".join(tags)


def build_hreflang_tags(base_url: str, lang_paths: dict[str, str]) -> str:
    lines = []
    for lc in ("en", "fr", "es", "zh"):
        if lc in lang_paths:
            lines.append(f'<link rel="alternate" hreflang="{lc}" href="{base_url}{lang_paths[lc]}">')
    x_def = lang_paths.get("en", "/")
    lines.append(f'<link rel="alternate" hreflang="x-default" href="{base_url}{x_def}">')
    return "\n".join(lines)


def build_interactive_planner_html(lang: str, focus: str) -> str:
    cfg = LANG_CONFIG[lang]
    i18n_js = {
        "en": {
            "w_title": "Recommended Whoops! 3-Round Setup:",
            "l_title": "Recommended Night of the Wolves Deck:",
            "teams": "teams",
            "timer": "s timer per turn • 3 rounds (Describe → 1 Word → Mime)",
            "bots": "smart AI bots auto-fill the village so debates stay rich!",
            "family_note": "🧸 Family Cuddly-Toy Mode ON (gentle vocabulary, no dark elimination) + Kids Card Pack (ages 4+).",
            "voice_note": "🎙️ Synthetic Voice Game Master narrates the night automatically — nobody sits out.",
        },
        "fr": {
            "w_title": "Configuration Whoops! (3 manches) recommandée :",
            "l_title": "Composition La Nuit des Loups recommandée :",
            "teams": "équipes",
            "timer": "s par tour • 3 manches (Décrire → 1 Mot → Mime)",
            "bots": "bots IA intelligents complètent le village pour garder du bluff !",
            "family_note": "🧸 Mode Famille Doudous activé (zéro élimination punitive, coin rigolo) + Pack Enfants dès 4 ans.",
            "voice_note": "🎙️ Le Maître du Jeu Vocal anime la nuit automatiquement : tout le monde joue.",
        },
        "es": {
            "w_title": "Configuración recomendada para Whoops! (3 rondas):",
            "l_title": "Roles recomendados para La Noche de los Lobos:",
            "teams": "equipos",
            "timer": "s por turno • 3 rondas (Describir → 1 Palabra → Mímica)",
            "bots": "bots IA inteligentes completan la mesa para mantener el suspense.",
            "family_note": "🧸 Modo Familiar de Peluches activo (tono suave para niños, sin eliminaciones oscuras).",
            "voice_note": "🎙️ El Narrador por Voz dirige las noches automáticamente: nadie se queda fuera.",
        },
        "zh": {
            "w_title": "Whoops! 三轮猜词推荐配置：",
            "l_title": "《狼人之夜》推荐角色板子：",
            "teams": "支队伍",
            "timer": "秒/回合 • 同牌堆三轮递进（自由描述 → 单字提示 → 无声比划）",
            "bots": "名智能AI机器人自动补位，照样发言推理与投票！",
            "family_note": "🧸 已开启亲子毛绒玩具温和模式（无恐怖淘汰，老少咸宜）+ 4岁以上儿童词库。",
            "voice_note": "🎙️ 内置合成语音法官自动主持天黑闭眼，无需真人牺牲游戏体验当裁判。",
        },
    }[lang]

    return f"""
<section id="whoops-party-planner" class="sec planner" aria-labelledby="h-planner">
  <h2 id="h-planner">{html.escape(cfg["planner_title"])}</h2>
  <p>{html.escape(cfg["planner_sub"])}</p>
  <div class="p-controls">
    <div class="p-box">
      <label for="pw-count">{html.escape(cfg["planner_players"])} : <strong id="pw-count-val">6</strong></label>
      <input type="range" id="pw-count" min="1" max="16" value="6" style="width:100%;accent-color:#ff4757;cursor:pointer">
    </div>
    <div class="p-box">
      <label>{html.escape(cfg["planner_setting"])}</label>
      <div class="p-pills" id="pw-mode-grp">
        <button type="button" class="p-pill active" data-mode="local">{html.escape(cfg["planner_same_room"])}</button>
        <button type="button" class="p-pill" data-mode="online">{html.escape(cfg["planner_video"])}</button>
      </div>
    </div>
    <div class="p-box">
      <label>{html.escape(cfg["planner_vibe"])}</label>
      <div class="p-pills" id="pw-vibe-grp">
        <button type="button" class="p-pill active" data-vibe="adults">{html.escape(cfg["planner_adults"])}</button>
        <button type="button" class="p-pill" data-vibe="family">{html.escape(cfg["planner_family"])}</button>
      </div>
    </div>
  </div>
  <div class="p-out" id="pw-result" aria-live="polite"></div>
  <div class="cta-row" style="margin-top:14px">
    <a id="pw-cta-whoops" class="btn" href="/localgame/">{html.escape(cfg["cta_whoops_local"])}</a>
    <a id="pw-cta-wolf" class="btn gold" href="/wolf/">{html.escape(cfg["cta_wolf_local"])}</a>
  </div>
</section>
<script>
(function(){{
  var T={json.dumps(i18n_js, ensure_ascii=False)};
  var cEl=document.getElementById('pw-count'),cVal=document.getElementById('pw-count-val'),out=document.getElementById('pw-result');
  var btnW=document.getElementById('pw-cta-whoops'),btnL=document.getElementById('pw-cta-wolf');
  var mode='local',vibe='adults';
  function upd(){{
    var n=parseInt(cEl.value,10)||6;cVal.textContent=n>=16?'16+':String(n);
    var teams=n<4?2:(n>=10?3:2);var timer=vibe==='family'?60:45;
    var bots=n<5?(6-n):0;
    var roles=n<=5?'1-2 🐺 + 🔮 + 🧙‍♀️':(n<=8?'2 🐺 + 🔮 + 🧙‍♀️ + 🏹':(n<=11?'3 🐺 + 🔮 + 🧙‍♀️ + 🏹 + 💘':'4 🐺 + 🔮 + 🧙‍♀️ + 🏹 + 💘 + 👑 + 👼'));
    var wLine='<strong>🎯 '+T.w_title+'</strong> '+(n<4?'2v2 / solo warmup • ':teams+' '+T.teams+' • ')+timer+T.timer;
    var lLine='<strong>🐺 '+T.l_title+'</strong> '+roles+(bots>0?' (+ '+bots+' '+T.bots+')':'');
    var note=vibe==='family'?T.family_note:T.voice_note;
    out.innerHTML='<div>'+wLine+'</div><div>'+lLine+'</div><div style="font-size:.88rem;opacity:.92">'+note+'</div>';
    btnW.href=mode==='online'?'/onlinegame/':'/localgame/';
    btnL.href=mode==='online'?'/wolfonline/':'/wolf/';
  }}
  cEl.addEventListener('input',upd);
  document.getElementById('pw-mode-grp').addEventListener('click',function(e){{
    var b=e.target.closest('button[data-mode]');if(!b)return;
    mode=b.getAttribute('data-mode');
    this.querySelectorAll('.p-pill').forEach(function(x){{x.classList.toggle('active',x===b)}});upd();
  }});
  document.getElementById('pw-vibe-grp').addEventListener('click',function(e){{
    var b=e.target.closest('button[data-vibe]');if(!b)return;
    vibe=b.getAttribute('data-vibe');
    this.querySelectorAll('.p-pill').forEach(function(x){{x.classList.toggle('active',x===b)}});upd();
  }});
  upd();
}})();
</script>
"""


def render_landing_html(
    base_url: str,
    cluster_meta: dict,
    lang: str,
    payload: LocalizedClusterPayload,
    landing_paths: dict[str, str],
    guide_path: str,
    neighbor_links: list[tuple[str, str]],
) -> str:
    cfg = LANG_CONFIG[lang]
    page_path = landing_paths[lang]
    canonical_url = f"{base_url}{page_path}"
    body_cls = ' class="theme-night"' if cluster_meta["theme"] == "night" else ""
    focus = cluster_meta["focus"]

    if focus == "wolves":
        primary_ctas = (
            f'<a class="btn gold" href="/wolfonline/">{html.escape(cfg["cta_wolf_online"])}</a>'
            f'<a class="btn vio" href="/wolf/">{html.escape(cfg["cta_wolf_local"])}</a>'
            f'<a class="btn blue" href="/onlinegame/">{html.escape(cfg["cta_whoops_online"])}</a>'
        )
    elif focus == "whoops":
        primary_ctas = (
            f'<a class="btn" href="/localgame/">{html.escape(cfg["cta_whoops_local"])}</a>'
            f'<a class="btn blue" href="/onlinegame/">{html.escape(cfg["cta_whoops_online"])}</a>'
            f'<a class="btn gold" href="/wolfonline/">{html.escape(cfg["cta_wolf_online"])}</a>'
        )
    else:
        primary_ctas = (
            f'<a class="btn" href="/localgame/">{html.escape(cfg["cta_whoops_local"])}</a>'
            f'<a class="btn blue" href="/onlinegame/">{html.escape(cfg["cta_whoops_online"])}</a>'
            f'<a class="btn gold" href="/wolf/">{html.escape(cfg["cta_wolf_local"])}</a>'
            f'<a class="btn vio" href="/wolfonline/">{html.escape(cfg["cta_wolf_online"])}</a>'
        )

    badges_html = "".join(f"<li>{html.escape(b)}</li>" for b in cfg["badges"])
    steps_html = "".join(f"<li>{html.escape(st)}</li>" for st in payload.how_it_works_steps)
    cards_html = "".join(
        f'<article class="cell"><span class="ico">{html.escape(c.emoji)}</span>'
        f'<h3>{html.escape(c.title)}</h3><p>{html.escape(c.body)}</p></article>'
        for c in payload.feature_cards
    )
    cmp_rows_html = "".join(
        f"<tr><td><strong>{html.escape(r.criterion)}</strong></td>"
        f"<td>✅ {html.escape(r.whoops_advantage)}</td>"
        f"<td>{html.escape(r.classic_alternative)}</td></tr>"
        for r in payload.comparison_rows
    )
    faqs_html = "".join(
        f'<details class="acc"><summary>{html.escape(f.question)}</summary>'
        f'<div class="acc-b"><p>{html.escape(f.answer)}</p></div></details>'
        for f in payload.landing_faqs
    )

    mesh_items = [
        (f"📂 {cfg['breadcrumb_games']}", f"{cfg['landing_prefix']}/"),
        (f"📘 {cfg['breadcrumb_guides']}", f"{cfg['guide_prefix']}/"),
        (f"📖 {payload.guide_h1[:52]}", guide_path),
    ] + neighbor_links
    mesh_html = "".join(
        f'<a class="mesh-pill" href="{html.escape(href)}">{html.escape(lbl)}</a>'
        for lbl, href in mesh_items
    )

    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "SoftwareApplication",
                "name": "Whoops! & The Night of the Wolves",
                "url": canonical_url,
                "operatingSystem": "Web, iOS, Android, Windows, macOS",
                "applicationCategory": "GameApplication",
                "genre": "Party Game & Social Deduction",
                "inLanguage": cfg["html_lang"],
                "offers": {"@type": "Offer", "price": "0.00", "priceCurrency": "USD"},
                "description": payload.landing_meta_desc,
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": cfg["breadcrumb_home"], "item": f"{base_url}{cfg['home_path']}"},
                    {"@type": "ListItem", "position": 2, "name": cfg["breadcrumb_games"], "item": f"{base_url}{cfg['landing_prefix']}/"},
                    {"@type": "ListItem", "position": 3, "name": payload.card_summary_label, "item": canonical_url},
                ],
            },
            {
                "@type": "FAQPage",
                "inLanguage": cfg["html_lang"],
                "mainEntity": [
                    {"@type": "Question", "name": f.question, "acceptedAnswer": {"@type": "Answer", "text": f.answer}}
                    for f in payload.landing_faqs
                ],
            },
        ],
    }

    return f"""<!DOCTYPE html>
<html lang="{cfg['html_lang']}" dir="ltr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(payload.landing_meta_title)}</title>
<meta name="description" content="{html.escape(payload.landing_meta_desc)}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{canonical_url}">
{build_hreflang_tags(base_url, landing_paths)}
{build_favicon_tags()}
<meta property="og:type" content="website">
<meta property="og:url" content="{canonical_url}">
<meta property="og:title" content="{html.escape(payload.landing_meta_title)}">
<meta property="og:description" content="{html.escape(payload.landing_meta_desc)}">
<meta property="og:image" content="{base_url}/og-image.jpg">
<meta property="og:locale" content="{cfg['og_locale']}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(payload.landing_meta_title)}">
<meta name="twitter:description" content="{html.escape(payload.landing_meta_desc)}">
<script type="application/ld+json">{json.dumps(json_ld, ensure_ascii=False)}</script>
<style>{build_shared_css()}</style>
</head>
<body{body_cls}>
<header>
  <nav class="nav" aria-label="Main navigation">
    <a href="{cfg['home_path']}" class="logo">Whoops!</a>
    <div class="nav-r">
      <ul class="links">
        <li><a href="{cfg['home_path']}#whoops">{html.escape(cfg['nav_whoops'])}</a></li>
        <li><a href="{cfg['home_path']}#loups">{html.escape(cfg['nav_wolves'])}</a></li>
        <li><a href="{cfg['landing_prefix']}/">{html.escape(cfg['nav_games_hub'])}</a></li>
        <li><a href="{cfg['guide_prefix']}/">{html.escape(cfg['nav_guides_hub'])}</a></li>
      </ul>
      {build_lang_switcher(landing_paths, lang)}
    </div>
  </nav>
</header>
<main>
  <nav class="crumbs" aria-label="Breadcrumb">
    <a href="{cfg['home_path']}">{html.escape(cfg['breadcrumb_home'])}</a> <span>›</span>
    <a href="{cfg['landing_prefix']}/">{html.escape(cfg['breadcrumb_games'])}</a> <span>›</span>
    <span>{html.escape(payload.card_summary_label)}</span>
  </nav>

  <section class="sec hero">
    <span class="slogan">{html.escape(payload.landing_slogan)}</span>
    <h1 class="gt">{html.escape(payload.landing_h1)}</h1>
    <p>{html.escape(payload.landing_intro)}</p>
    <ul class="trust">{badges_html}</ul>
    <div class="cta-row">{primary_ctas}</div>
  </section>

  {build_interactive_planner_html(lang, focus)}

  <section class="sec">
    <h2 class="gt">{html.escape(payload.how_it_works_h2)}</h2>
    <ol class="steps">{steps_html}</ol>
    <p style="margin-top:14px"><strong>{html.escape(cfg['read_guide_cta'])}</strong> <a href="{html.escape(guide_path)}" style="color:inherit;font-weight:800">{html.escape(payload.guide_h1)}</a></p>
  </section>

  <section class="sec">
    <h2 class="gt">{html.escape(payload.features_h2)}</h2>
    <div class="grid">{cards_html}</div>
  </section>

  <section class="sec">
    <h2 class="gt">{html.escape(payload.comparison_h2)}</h2>
    <div class="cmp-wrap">
      <table class="cmp">
        <thead><tr><th>#</th><th>Whoops! &amp; Night of the Wolves</th><th>Classic Apps / Boxes</th></tr></thead>
        <tbody>{cmp_rows_html}</tbody>
      </table>
    </div>
  </section>

  <section class="sec">
    <h2 class="gt">{html.escape(cfg['faq_heading'])}</h2>
    {faqs_html}
  </section>

  <!-- MESH-START -->
  <section class="sec" aria-label="Internal navigation">
    <h2>{html.escape(cfg['related_heading'])}</h2>
    <div class="mesh-pills">{mesh_html}</div>
  </section>
  <!-- MESH-END -->
</main>
<footer>
  <div><strong>Whoops!</strong> — {html.escape(cfg['footer_tagline'])}</div>
  <div class="ft-links">
    <a href="{cfg['home_path']}">{html.escape(cfg['breadcrumb_home'])}</a>
    <a href="{cfg['landing_prefix']}/">{html.escape(cfg['breadcrumb_games'])}</a>
    <a href="{cfg['guide_prefix']}/">{html.escape(cfg['breadcrumb_guides'])}</a>
    <a href="/localgame/">Whoops! Local</a>
    <a href="/onlinegame/">Whoops! Online</a>
    <a href="/wolf/">Werewolf Local</a>
    <a href="/wolfonline/">Werewolf Online</a>
  </div>
</footer>
</body>
</html>
"""


def render_guide_html(
    base_url: str,
    theme: str,
    lang: str,
    meta_title: str,
    meta_desc: str,
    h1_title: str,
    key_takeaway: str,
    sections: list[GuideSection],
    faqs: list[FAQItem],
    guide_paths: dict[str, str],
    parent_landing_path: str,
    parent_landing_label: str,
    neighbor_links: list[tuple[str, str]],
) -> str:
    cfg = LANG_CONFIG[lang]
    page_path = guide_paths[lang]
    canonical_url = f"{base_url}{page_path}"
    body_cls = ' class="theme-night"' if theme == "night" else ""
    today_iso = date.today().isoformat()

    sections_html = []
    for sec in sections:
        paras = "".join(f"<p>{html.escape(p)}</p>" for p in sec.paragraphs)
        tips = "".join(f"<li>{html.escape(t)}</li>" for t in sec.bullet_tips)
        sections_html.append(
            f'<section class="sec"><h2 class="gt">{html.escape(sec.heading)}</h2>'
            f'{paras}<ul class="steps">{tips}</ul></section>'
        )

    faqs_html = "".join(
        f'<details class="acc"><summary>{html.escape(f.question)}</summary>'
        f'<div class="acc-b"><p>{html.escape(f.answer)}</p></div></details>'
        for f in faqs
    )

    mesh_items = [
        (f"🎮 {parent_landing_label}", parent_landing_path),
        (f"📂 {cfg['breadcrumb_games']}", f"{cfg['landing_prefix']}/"),
        (f"📘 {cfg['breadcrumb_guides']}", f"{cfg['guide_prefix']}/"),
    ] + neighbor_links
    mesh_html = "".join(
        f'<a class="mesh-pill" href="{html.escape(href)}">{html.escape(lbl)}</a>'
        for lbl, href in mesh_items
    )

    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Article",
                "headline": h1_title,
                "description": meta_desc,
                "datePublished": today_iso,
                "dateModified": today_iso,
                "inLanguage": cfg["html_lang"],
                "author": {"@type": "Organization", "name": "Whoops!", "url": base_url},
                "publisher": {"@type": "Organization", "name": "Whoops!", "url": base_url},
                "mainEntityOfPage": canonical_url,
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": cfg["breadcrumb_home"], "item": f"{base_url}{cfg['home_path']}"},
                    {"@type": "ListItem", "position": 2, "name": cfg["breadcrumb_guides"], "item": f"{base_url}{cfg['guide_prefix']}/"},
                    {"@type": "ListItem", "position": 3, "name": h1_title[:55], "item": canonical_url},
                ],
            },
            {
                "@type": "FAQPage",
                "inLanguage": cfg["html_lang"],
                "mainEntity": [
                    {"@type": "Question", "name": f.question, "acceptedAnswer": {"@type": "Answer", "text": f.answer}}
                    for f in faqs
                ],
            },
        ],
    }

    return f"""<!DOCTYPE html>
<html lang="{cfg['html_lang']}" dir="ltr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(meta_title)}</title>
<meta name="description" content="{html.escape(meta_desc)}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{canonical_url}">
{build_hreflang_tags(base_url, guide_paths)}
{build_favicon_tags()}
<meta property="og:type" content="article">
<meta property="og:url" content="{canonical_url}">
<meta property="og:title" content="{html.escape(meta_title)}">
<meta property="og:description" content="{html.escape(meta_desc)}">
<meta property="og:image" content="{base_url}/og-image.jpg">
<meta property="og:locale" content="{cfg['og_locale']}">
<script type="application/ld+json">{json.dumps(json_ld, ensure_ascii=False)}</script>
<style>{build_shared_css()}</style>
</head>
<body{body_cls}>
<header>
  <nav class="nav" aria-label="Main navigation">
    <a href="{cfg['home_path']}" class="logo">Whoops!</a>
    <div class="nav-r">
      <ul class="links">
        <li><a href="{cfg['home_path']}#whoops">{html.escape(cfg['nav_whoops'])}</a></li>
        <li><a href="{cfg['home_path']}#loups">{html.escape(cfg['nav_wolves'])}</a></li>
        <li><a href="{cfg['landing_prefix']}/">{html.escape(cfg['nav_games_hub'])}</a></li>
        <li><a href="{cfg['guide_prefix']}/">{html.escape(cfg['nav_guides_hub'])}</a></li>
      </ul>
      {build_lang_switcher(guide_paths, lang)}
    </div>
  </nav>
</header>
<main>
  <nav class="crumbs" aria-label="Breadcrumb">
    <a href="{cfg['home_path']}">{html.escape(cfg['breadcrumb_home'])}</a> <span>›</span>
    <a href="{cfg['guide_prefix']}/">{html.escape(cfg['breadcrumb_guides'])}</a> <span>›</span>
    <span>{html.escape(h1_title[:48])}</span>
  </nav>

  <article class="sec">
    <h1 class="gt">{html.escape(h1_title)}</h1>
    <div class="takeaway"><strong>⚡ TL;DR :</strong> {html.escape(key_takeaway)}</div>
    <p style="margin-top:14px"><strong>{html.escape(cfg['play_banner_cta'])}</strong></p>
    <div class="cta-row" style="justify-content:flex-start">
      <a class="btn" href="/localgame/">{html.escape(cfg['cta_whoops_local'])}</a>
      <a class="btn blue" href="/onlinegame/">{html.escape(cfg['cta_whoops_online'])}</a>
      <a class="btn gold" href="/wolfonline/">{html.escape(cfg['cta_wolf_online'])}</a>
      <a class="btn vio" href="{html.escape(parent_landing_path)}">🎮 {html.escape(parent_landing_label)}</a>
    </div>
  </article>

  {"".join(sections_html)}

  <section class="sec">
    <h2 class="gt">{html.escape(cfg['faq_heading'])}</h2>
    {faqs_html}
  </section>

  <!-- MESH-START -->
  <section class="sec" aria-label="Internal navigation">
    <h2>{html.escape(cfg['related_heading'])}</h2>
    <div class="mesh-pills">{mesh_html}</div>
  </section>
  <!-- MESH-END -->
</main>
<footer>
  <div><strong>Whoops!</strong> — {html.escape(cfg['footer_tagline'])}</div>
  <div class="ft-links">
    <a href="{cfg['home_path']}">{html.escape(cfg['breadcrumb_home'])}</a>
    <a href="{cfg['landing_prefix']}/">{html.escape(cfg['breadcrumb_games'])}</a>
    <a href="{cfg['guide_prefix']}/">{html.escape(cfg['breadcrumb_guides'])}</a>
    <a href="/localgame/">Whoops! Local</a>
    <a href="/onlinegame/">Whoops! Online</a>
    <a href="/wolf/">Werewolf Local</a>
    <a href="/wolfonline/">Werewolf Online</a>
  </div>
</footer>
</body>
</html>
"""


def rebuild_all_hubs(repo_root: Path, base_url: str, state: dict) -> list[str]:
    """Rebuilds the 8 localized hub directories (/games/, /guides/, /fr/jeux/, /fr/guides/, /es/juegos/, /es/guias/, /zh/games/, /zh/guides/)."""
    landing_hub_paths = {lc: f"{LANG_CONFIG[lc]['landing_prefix']}/" for lc in ("en", "fr", "es", "zh")}
    guide_hub_paths = {lc: f"{LANG_CONFIG[lc]['guide_prefix']}/" for lc in ("en", "fr", "es", "zh")}
    touched_urls: list[str] = []

    for lc in ("en", "fr", "es", "zh"):
        cfg = LANG_CONFIG[lc]

        # 1. Landing Hub
        l_cards = []
        for cl in reversed(state.get("clusters", [])):
            info = cl.get("langs", {}).get(lc)
            if not info:
                continue
            icon = "🐺" if cl.get("theme") == "night" else "🎯"
            l_cards.append(
                f'<article class="cell"><span class="ico">{icon}</span>'
                f'<h3><a href="{html.escape(info["landing_path"])}" style="color:inherit;text-decoration:none">{html.escape(info["label"])}</a></h3>'
                f'<p style="font-size:.92rem">{html.escape(info["meta_desc"])}</p>'
                f'<p style="margin-top:10px;margin-bottom:0"><a href="{html.escape(info["landing_path"])}" style="font-weight:800;color:var(--primary)">→ {html.escape(info["h1"][:46])}</a></p></article>'
            )
        l_hub_url = f"{base_url}{landing_hub_paths[lc]}"
        l_html = f"""<!DOCTYPE html>
<html lang="{cfg['html_lang']}" dir="ltr">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(cfg['hub_landing_title'])}</title>
<meta name="description" content="{html.escape(cfg['hub_landing_desc'])}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{l_hub_url}">
{build_hreflang_tags(base_url, landing_hub_paths)}
{build_favicon_tags(repo_root)}
<style>{build_shared_css()}</style>
</head>
<body>
<header><nav class="nav"><a href="{cfg['home_path']}" class="logo">Whoops!</a>
<div class="nav-r"><ul class="links">
<li><a href="{cfg['home_path']}">{html.escape(cfg['breadcrumb_home'])}</a></li>
<li><a href="{cfg['landing_prefix']}/">{html.escape(cfg['nav_games_hub'])}</a></li>
<li><a href="{cfg['guide_prefix']}/">{html.escape(cfg['nav_guides_hub'])}</a></li>
</ul>{build_lang_switcher(landing_hub_paths, lc)}</div></nav></header>
<main>
  <section class="sec hero">
    <h1 class="gt">{html.escape(cfg['hub_landing_h1'])}</h1>
    <p>{html.escape(cfg['hub_landing_desc'])}</p>
    <div class="cta-row">
      <a class="btn" href="/localgame/">{html.escape(cfg['cta_whoops_local'])}</a>
      <a class="btn blue" href="/onlinegame/">{html.escape(cfg['cta_whoops_online'])}</a>
      <a class="btn gold" href="/wolf/">{html.escape(cfg['cta_wolf_local'])}</a>
      <a class="btn vio" href="/wolfonline/">{html.escape(cfg['cta_wolf_online'])}</a>
    </div>
  </section>
  <section class="sec">
    <div class="grid">{"".join(l_cards) if l_cards else "<p>Loading modes...</p>"}</div>
  </section>
</main>
<footer><div><strong>Whoops!</strong> — {html.escape(cfg['footer_tagline'])}</div></footer>
</body></html>
"""
        atomic_write(repo_root / landing_hub_paths[lc].strip("/") / "index.html", l_html)
        touched_urls.append(l_hub_url)

        # 2. Guides Hub
        g_cards = []
        for cl in reversed(state.get("clusters", [])):
            info = cl.get("langs", {}).get(lc)
            if not info:
                continue
            g_cards.append(
                f'<article class="cell"><span class="ico">📘</span>'
                f'<h3><a href="{html.escape(info["guide_path"])}" style="color:inherit;text-decoration:none">{html.escape(info["guide_title"])}</a></h3>'
                f'<p style="font-size:.92rem">{html.escape(info.get("guide_desc", ""))}</p></article>'
            )
        for eb in reversed(state.get("extra_guides", [])):
            e_info = eb.get("langs", {}).get(lc)
            if not e_info:
                continue
            g_cards.append(
                f'<article class="cell"><span class="ico">⚡</span>'
                f'<h3><a href="{html.escape(e_info["guide_path"])}" style="color:inherit;text-decoration:none">{html.escape(e_info["guide_title"])}</a></h3>'
                f'<p style="font-size:.92rem">{html.escape(e_info.get("guide_desc", ""))}</p></article>'
            )

        g_hub_url = f"{base_url}{guide_hub_paths[lc]}"
        g_html = f"""<!DOCTYPE html>
<html lang="{cfg['html_lang']}" dir="ltr">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(cfg['hub_guide_title'])}</title>
<meta name="description" content="{html.escape(cfg['hub_guide_desc'])}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{g_hub_url}">
{build_hreflang_tags(base_url, guide_hub_paths)}
{build_favicon_tags(repo_root)}
<style>{build_shared_css()}</style>
</head>
<body>
<header><nav class="nav"><a href="{cfg['home_path']}" class="logo">Whoops!</a>
<div class="nav-r"><ul class="links">
<li><a href="{cfg['home_path']}">{html.escape(cfg['breadcrumb_home'])}</a></li>
<li><a href="{cfg['landing_prefix']}/">{html.escape(cfg['nav_games_hub'])}</a></li>
<li><a href="{cfg['guide_prefix']}/">{html.escape(cfg['nav_guides_hub'])}</a></li>
</ul>{build_lang_switcher(guide_hub_paths, lc)}</div></nav></header>
<main>
  <section class="sec hero">
    <h1 class="gt">{html.escape(cfg['hub_guide_h1'])}</h1>
    <p>{html.escape(cfg['hub_guide_desc'])}</p>
    <div class="cta-row">
      <a class="btn" href="{cfg['landing_prefix']}/">{html.escape(cfg['nav_games_hub'])}</a>
      <a class="btn gold" href="/wolfonline/">{html.escape(cfg['cta_wolf_online'])}</a>
    </div>
  </section>
  <section class="sec">
    <div class="grid">{"".join(g_cards) if g_cards else "<p>Loading playbooks...</p>"}</div>
  </section>
</main>
<footer><div><strong>Whoops!</strong> — {html.escape(cfg['footer_tagline'])}</div></footer>
</body></html>
"""
        atomic_write(repo_root / guide_hub_paths[lc].strip("/") / "index.html", g_html)
        touched_urls.append(g_hub_url)

    return touched_urls


def build_cluster_prompt(cluster: dict, lang: str) -> str:
    cfg = LANG_CONFIG[lang]
    return f"""You are a senior gaming SEO & GEO strategist writing native, engaging, accurate content in {cfg['lang_label']} for Whoops! (https://www.playwhoops.com).

VERIFIED PRODUCT FACTS ABOUT WHOOPS! (DO NOT INVENT FAKE FEATURES):
- Two free, ad-free browser games playable on iPhone, Android, Mac & PC with zero app download and zero account creation (12M+ players, 4 languages: EN, FR, ES, ZH):
  1) "Whoops!" (Guessing & Mime Party Game): 1 card deck played across 3 hilarious rounds — Round 1: free description, Round 2: single clue word, Round 3: silent mime & sound effects. 25+ card themes (Movies/TV/Pop culture, Video games/Anime/Manga, History & Geography, Kids pack ages 4+). Playable in Local mode on 1 shared phone (/localgame/) or Online mode with built-in browser video cameras (/onlinegame/).
  2) "The Night of the Wolves" (Français: "La Nuit des Loups", Español: "La Noche de los Lobos", 中文: "狼人之夜"): Online (/wolfonline/) and local (/wolf/) Werewolf social deduction game featuring:
     - Synthetic Voice Game Master (male/female voice narrator + ambient night sound, so nobody sacrifices their game to moderate).
     - Smart AI Bots that debate, accuse, defend and vote (play solo or fill missing seats from 1 to 16 players; VIP mode for the largest online tables).
     - Rich customizable roles: Seer, Witch (life & death potions), Hunter, Cupid, Thief, Little Girl, Elder, Angel.
     - 3 game modes: Standard Werewolf, One Night Werewolf (fast 5-min single-night bluff), and Family Mode (gentle cuddly-toy story for children: Cunning Wolves hide toys, Magician potions, go to the corner instead of dark elimination).

TARGET CLUSTER TOPIC:
- Cluster ID: {cluster['id']}
- Focus game(s): {cluster['focus']}
- Core search intent & scenario: {cluster['topic']}
- Target language: {cfg['lang_label']} (write 100% naturally in {cfg['lang_label']}; for guide_slug_suffix ONLY, use clean lowercase ASCII a-z0-9- words/pinyin).

ANTI-THIN-CONTENT & GSC INDEXATION REQUIREMENT: Google flags generic pages as 'Crawled - currently not indexed'. Make both the Landing Page and Companion Guide unmistakably distinct and information-dense: include exact player-count thresholds, specific round-by-round timer recommendations (e.g. 45s vs 60s), concrete Werewolf role combinations (Seer/Witch/Hunter/Cupid/Bots), and scenario-specific hosting tips tailored strictly to this cluster's audience.
"""


def generate_one_cluster(repo_root: Path, base_url: str, cluster: dict, state: dict) -> list[str]:
    print(f"\n=== Génération Cluster 4 langues : {cluster['id']} ({cluster['theme']}) ===")
    payloads: dict[str, LocalizedClusterPayload] = {}
    landing_paths: dict[str, str] = {}
    guide_paths: dict[str, str] = {}

    for lc in ("en", "fr", "es", "zh"):
        print(f"  -> Appel Gemini [{lc.upper()}]...")
        p = call_gemini_structured(build_cluster_prompt(cluster, lc), LocalizedClusterPayload)
        payloads[lc] = p
        l_slug = cluster["slugs"][lc]
        g_slug = sanitize_ascii_slug(p.guide_slug_suffix, f"{l_slug}-guide")
        landing_paths[lc] = f"{LANG_CONFIG[lc]['landing_prefix']}/{l_slug}/"
        guide_paths[lc] = f"{LANG_CONFIG[lc]['guide_prefix']}/{g_slug}/"

    existing_clusters = state.get("clusters", [])
    created_urls: list[str] = []

    for lc in ("en", "fr", "es", "zh"):
        neighbors: list[tuple[str, str]] = []
        for prev in reversed(existing_clusters[-4:]):
            p_info = prev.get("langs", {}).get(lc)
            if p_info and p_info["landing_path"] != landing_paths[lc]:
                neighbors.append((f"🎮 {p_info['label']}", p_info["landing_path"]))

        l_html = render_landing_html(
            base_url=base_url,
            cluster_meta=cluster,
            lang=lc,
            payload=payloads[lc],
            landing_paths=landing_paths,
            guide_path=guide_paths[lc],
            neighbor_links=neighbors,
        )
        g_html = render_guide_html(
            base_url=base_url,
            theme=cluster["theme"],
            lang=lc,
            meta_title=payloads[lc].guide_meta_title,
            meta_desc=payloads[lc].guide_meta_desc,
            h1_title=payloads[lc].guide_h1,
            key_takeaway=payloads[lc].guide_key_takeaway,
            sections=payloads[lc].guide_sections,
            faqs=payloads[lc].guide_faqs,
            guide_paths=guide_paths,
            parent_landing_path=landing_paths[lc],
            parent_landing_label=payloads[lc].card_summary_label,
            neighbor_links=neighbors,
        )

        atomic_write(repo_root / landing_paths[lc].strip("/") / "index.html", l_html)
        atomic_write(repo_root / guide_paths[lc].strip("/") / "index.html", g_html)
        created_urls.append(f"{base_url}{landing_paths[lc]}")
        created_urls.append(f"{base_url}{guide_paths[lc]}")

    record = {
        "id": cluster["id"],
        "theme": cluster["theme"],
        "focus": cluster["focus"],
        "legacy_fr_html": cluster.get("legacy_fr_html", ""),
        "updated_at": date.today().isoformat(),
        "langs": {
            lc: {
                "label": payloads[lc].card_summary_label,
                "h1": payloads[lc].landing_h1,
                "meta_desc": payloads[lc].landing_meta_desc,
                "landing_path": landing_paths[lc],
                "landing_url": f"{base_url}{landing_paths[lc]}",
                "guide_title": payloads[lc].guide_h1,
                "guide_desc": payloads[lc].guide_meta_desc,
                "guide_path": guide_paths[lc],
                "guide_url": f"{base_url}{guide_paths[lc]}",
            }
            for lc in ("en", "fr", "es", "zh")
        },
    }

    state["clusters"] = [c for c in existing_clusters if c.get("id") != cluster["id"]] + [record]
    return created_urls


def generate_one_extra_guide_round(repo_root: Path, base_url: str, state: dict) -> list[str]:
    done_keys = {e.get("key") for e in state.get("extra_guides", [])}
    target_cluster = None
    target_angle = None

    for angle_id, angle_desc in CONTINUOUS_GUIDE_ANGLES:
        for cl in state.get("clusters", []):
            k = f"{cl['id']}::{angle_id}"
            if k not in done_keys:
                target_cluster = cl
                target_angle = (angle_id, angle_desc)
                break
        if target_cluster:
            break

    if not target_cluster or not target_angle:
        print("[Mode Croisière] Tous les angles éditoriaux longue traîne ont été publiés.")
        return []

    angle_id, angle_desc = target_angle
    roadmap_item = next((x for x in CLUSTERS_ROADMAP if x["id"] == target_cluster["id"]), CLUSTERS_ROADMAP[0])
    print(f"\n=== Guide Longue Traîne 4 langues : {target_cluster['id']} [{angle_id}] ===")

    payloads: dict[str, ExtraGuidePayload] = {}
    guide_paths: dict[str, str] = {}

    for lc in ("en", "fr", "es", "zh"):
        cfg = LANG_CONFIG[lc]
        prompt = f"""Write an advanced, non-duplicative long-tail party game guide in {cfg['lang_label']} for Whoops! (https://www.playwhoops.com).
Base topic: {roadmap_item['topic']}
Specific editorial angle to cover deeply: {angle_desc}
Include concrete role setups, round pacing, or remote video facilitation tips. For guide_slug ONLY, output lowercase ASCII a-z0-9- (use pinyin for Chinese)."""
        p = call_gemini_structured(prompt, ExtraGuidePayload)
        payloads[lc] = p
        slug = sanitize_ascii_slug(p.guide_slug, f"{target_cluster['id']}-{angle_id}")
        guide_paths[lc] = f"{cfg['guide_prefix']}/{slug}/"

    created_urls: list[str] = []
    for lc in ("en", "fr", "es", "zh"):
        p_info = target_cluster["langs"][lc]
        g_html = render_guide_html(
            base_url=base_url,
            theme=target_cluster.get("theme", "day"),
            lang=lc,
            meta_title=payloads[lc].guide_meta_title,
            meta_desc=payloads[lc].guide_meta_desc,
            h1_title=payloads[lc].guide_h1,
            key_takeaway=payloads[lc].guide_key_takeaway,
            sections=payloads[lc].guide_sections,
            faqs=payloads[lc].guide_faqs,
            guide_paths=guide_paths,
            parent_landing_path=p_info["landing_path"],
            parent_landing_label=p_info["label"],
            neighbor_links=[],
        )
        atomic_write(repo_root / guide_paths[lc].strip("/") / "index.html", g_html)
        created_urls.append(f"{base_url}{guide_paths[lc]}")

    state.setdefault("extra_guides", []).append({
        "key": f"{target_cluster['id']}::{angle_id}",
        "cluster_id": target_cluster["id"],
        "updated_at": date.today().isoformat(),
        "langs": {
            lc: {
                "guide_title": payloads[lc].guide_h1,
                "guide_desc": payloads[lc].guide_meta_desc,
                "guide_path": guide_paths[lc],
                "guide_url": f"{base_url}{guide_paths[lc]}",
            }
            for lc in ("en", "fr", "es", "zh")
        },
    })
    return created_urls


def run_pings_only(repo_root: Path):
    base_url = detect_canonical_base(repo_root)
    host = urllib.parse.urlsplit(base_url).netloc
    key = hashlib.sha256(f"playwhoops-indexnow-{base_url}".encode("utf-8")).hexdigest()[:32]
    urls = []
    if TMP_INDEXNOW_QUEUE.is_file():
        try:
            urls = json.loads(TMP_INDEXNOW_QUEUE.read_text(encoding="utf-8"))
        except Exception:
            urls = []

    if urls:
        check_url = urls[0]
        print(f"[Ping] Vérification mise en ligne HTTP 200 sur {check_url}...")
        for _ in range(12):
            try:
                req = urllib.request.Request(check_url, headers={"User-Agent": "PlayWhoops-SEO-Bot/1.0"})
                with urllib.request.urlopen(req, timeout=10) as r:
                    if r.status == 200:
                        break
            except Exception:
                pass
            time.sleep(6)

        body = json.dumps({
            "host": host,
            "key": key,
            "keyLocation": f"{base_url}/{key}.txt",
            "urlList": urls[:500],
        }).encode("utf-8")
        try:
            req = urllib.request.Request(
                "https://api.indexnow.org/indexnow",
                data=body,
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as r:
                print(f"[IndexNow] {len(urls[:500])} URLs notifiées -> HTTP {r.status}")
        except Exception as exc:
            print(f"[IndexNow] Info: {exc}")

    # WebSub notification for sitemap
    try:
        data = urllib.parse.urlencode({"hub.mode": "publish", "hub.url": f"{base_url}/sitemap.xml"}).encode("utf-8")
        req = urllib.request.Request("https://pubsubhubbub.appspot.com/", data=data, method="POST")
        with urllib.request.urlopen(req, timeout=12) as r:
            print(f"[WebSub Google Hub] Sitemap notifié -> HTTP {r.status}")
    except Exception as exc:
        print(f"[WebSub] Info: {exc}")


def main():
    repo_root = Path.cwd()
    if "--ping-only" in sys.argv:
        run_pings_only(repo_root)
        return

    base_url = detect_canonical_base(repo_root)
    ensure_indexnow_key_file(repo_root, base_url)

    state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.is_file() else {"clusters": [], "extra_guides": []}
    runs_count = int(os.environ.get("RUNS_COUNT", "1") or "1")
    force_ids = [s.strip() for s in os.environ.get("FORCE_REFRESH_NICHE", "").split(",") if s.strip()]

    done_ids = {c.get("id") for c in state.get("clusters", [])}
    queue_Urls: list[str] = []

    if force_ids:
        targets = [c for c in CLUSTERS_ROADMAP if c["id"] in force_ids or any(s in force_ids for s in c["slugs"].values())]
        for cl in targets:
            queue_Urls.extend(generate_one_cluster(repo_root, base_url, cl, state))
    else:
        pending = [c for c in CLUSTERS_ROADMAP if c["id"] not in done_ids]
        for _ in range(max(0, runs_count)):
            if pending:
                nxt = pending.pop(0)
                queue_Urls.extend(generate_one_cluster(repo_root, base_url, nxt, state))
            else:
                queue_Urls.extend(generate_one_extra_guide_round(repo_root, base_url, state))

    hub_urls = rebuild_all_hubs(repo_root, base_url, state)
    queue_Urls.extend(hub_urls)

    state["last_run_date"] = date.today().isoformat()
    atomic_write(STATE_FILE, json.dumps(state, indent=2, ensure_ascii=False))

    merged = list(dict.fromkeys(queue_Urls))
    TMP_INDEXNOW_QUEUE.write_text(json.dumps(merged, ensure_ascii=False), encoding="utf-8")
    print(f"\n[PlayWhoops SEO Agent] Terminé : {len(merged)} URLs générées/mises à jour.")


if __name__ == "__main__":
    main()
