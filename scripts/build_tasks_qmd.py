#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "pyyaml>=6.0",
# ]
# ///
"""Generate tasks/glam-tasks.qmd from tasks/glam-tasks.yml.

Produces a Quarto chapter (`page-layout: full`, `toc: false`) that blends
directly into the book's Cosmo theme:
  - Screen: interactive visual card grid with inline SVG diagrams, modality/licence
    filters, search, URL hash deep-linking (#task-id), and an accessible slide-over
    detail drawer.
  - Print / PDF & book search: clean static Markdown tables rendered in a
    `.glam-print-only` block so Quarto's Fuse.js search indexes every task/model
    and `scripts/build_pdf.mjs` prints crisp static tables.

Usage:
    uv run scripts/build_tasks_qmd.py
    uv run scripts/build_tasks_qmd.py --check
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
from pathlib import Path
import re
import sys
import urllib.parse
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_YAML = REPO_ROOT / "tasks" / "glam-tasks.yml"
DEFAULT_QMD = REPO_ROOT / "tasks" / "glam-tasks.qmd"

REQUIRED_TASK_FIELDS = [
    "id",
    "title",
    "modality",
    "hf_task_slugs",
    "summary",
    "glam_use_cases",
    "recommended_models",
    "watch_outs",
    "agent_training_hint",
]
REQUIRED_MODEL_FIELDS = ["repo_id", "size", "license", "why", "verified_date"]

# Crisp inline SVG diagrams styled to harmonize with Quarto Cosmo (#2761e3 accent)
# while preserving warm archival paper artefacts inside the illustrations.
TASK_SVGS: dict[str, str] = {
    "ocr-and-layout": """<svg viewBox="0 0 280 112" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <rect x="14" y="14" width="96" height="84" rx="4" fill="#F5F1E8" stroke="#C8BFA9" stroke-width="1.5"/>
  <rect x="24" y="24" width="76" height="8" rx="2" fill="#8C7E66"/>
  <rect x="24" y="39" width="34" height="5" rx="1.5" fill="#B5AA95"/>
  <rect x="24" y="48" width="34" height="5" rx="1.5" fill="#B5AA95"/>
  <rect x="24" y="57" width="28" height="5" rx="1.5" fill="#B5AA95"/>
  <rect x="24" y="68" width="34" height="19" rx="2" fill="#DDD4C3" stroke="#B5AA95"/>
  <rect x="64" y="39" width="36" height="5" rx="1.5" fill="#B5AA95"/>
  <rect x="64" y="48" width="36" height="5" rx="1.5" fill="#B5AA95"/>
  <rect x="64" y="57" width="30" height="5" rx="1.5" fill="#B5AA95"/>
  <rect x="64" y="68" width="36" height="5" rx="1.5" fill="#B5AA95"/>
  <rect x="64" y="77" width="26" height="5" rx="1.5" fill="#B5AA95"/>
  <path d="M122 56H152M146 50L153 56L146 62" stroke="#2761E3" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
  <rect x="166" y="14" width="100" height="84" rx="4" fill="#FFFFFF" stroke="#2761E3" stroke-width="1.5"/>
  <text x="176" y="33" font-family="ui-monospace, monospace" font-size="10" font-weight="700" fill="#2761E3"># Heading</text>
  <text x="176" y="49" font-family="ui-monospace, monospace" font-size="8.5" fill="#343A40">Column 1 text...</text>
  <text x="176" y="62" font-family="ui-monospace, monospace" font-size="8.5" fill="#343A40">Column 2 text...</text>
  <rect x="176" y="71" width="78" height="17" rx="2" fill="#EFF4FF" stroke="#BFDBFE"/>
  <text x="181" y="83" font-family="ui-monospace, monospace" font-size="8" fill="#1D4ED8">| Year | Count |</text>
</svg>""",
    "structured-extraction": """<svg viewBox="0 0 280 112" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <rect x="14" y="20" width="98" height="72" rx="4" fill="#FDF8EE" stroke="#C8BFA9" stroke-width="1.5"/>
  <line x1="14" y1="36" x2="112" y2="36" stroke="#E2B4A8" stroke-width="1.2"/>
  <circle cx="63" cy="82" r="4" fill="#FFFFFF" stroke="#C8BFA9" stroke-width="1.2"/>
  <text x="22" y="31" font-family="Georgia, serif" font-size="8.5" font-weight="700" fill="#343A40">MS. Sloane 3972</text>
  <text x="22" y="49" font-family="Georgia, serif" font-size="8" font-style="italic" fill="#6C757D">Catalogue of Sir</text>
  <text x="22" y="61" font-family="Georgia, serif" font-size="8" font-style="italic" fill="#6C757D">Hans Sloane, 1753</text>
  <path d="M122 56H152M146 50L153 56L146 62" stroke="#2761E3" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
  <rect x="164" y="14" width="102" height="84" rx="4" fill="#1F2937"/>
  <text x="173" y="31" font-family="ui-monospace, monospace" font-size="8.5" fill="#9CA3AF">{</text>
  <text x="179" y="45" font-family="ui-monospace, monospace" font-size="8" fill="#93C5FD">"ms_no":</text>
  <text x="221" y="45" font-family="ui-monospace, monospace" font-size="8" fill="#FDE68A">"3972",</text>
  <text x="179" y="59" font-family="ui-monospace, monospace" font-size="8" fill="#93C5FD">"name":</text>
  <text x="216" y="59" font-family="ui-monospace, monospace" font-size="8" fill="#FDE68A">"Sloane",</text>
  <text x="179" y="73" font-family="ui-monospace, monospace" font-size="8" fill="#93C5FD">"year":</text>
  <text x="216" y="73" font-family="ui-monospace, monospace" font-size="8" fill="#A5F3FC">1753</text>
  <text x="173" y="87" font-family="ui-monospace, monospace" font-size="8.5" fill="#9CA3AF">}</text>
</svg>""",
    "decision-and-routing": """<svg viewBox="0 0 280 112" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <rect x="12" y="34" width="66" height="44" rx="4" fill="#F5F1E8" stroke="#C8BFA9" stroke-width="1.5"/>
  <rect x="20" y="44" width="48" height="4.5" rx="1.5" fill="#8C7E66"/>
  <rect x="20" y="53" width="42" height="4" rx="1.5" fill="#B5AA95"/>
  <rect x="20" y="61" width="34" height="4" rx="1.5" fill="#B5AA95"/>
  <path d="M80 56H98" stroke="#2761E3" stroke-width="1.8" stroke-linecap="round"/>
  <polygon points="128,28 158,56 128,84 98,56" fill="#EFF4FF" stroke="#2761E3" stroke-width="1.8"/>
  <text x="128" y="53" text-anchor="middle" font-family="system-ui, sans-serif" font-size="8" font-weight="700" fill="#1D4ED8">0.8B</text>
  <text x="128" y="64" text-anchor="middle" font-family="system-ui, sans-serif" font-size="7.5" fill="#1D4ED8">router</text>
  <path d="M158 56H172V30H186M181 26L187 30L181 34" stroke="#047857" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M158 56H172V82H186M181 78L187 82L181 86" stroke="#B45309" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
  <rect x="190" y="16" width="78" height="28" rx="4" fill="#ECFDF5" stroke="#6EE7B7" stroke-width="1.4"/>
  <text x="229" y="29" text-anchor="middle" font-family="system-ui, sans-serif" font-size="8" font-weight="700" fill="#065F46">fast path</text>
  <text x="229" y="39" text-anchor="middle" font-family="system-ui, sans-serif" font-size="7" fill="#047857">cheap / CPU</text>
  <rect x="190" y="68" width="78" height="28" rx="4" fill="#FFFBEB" stroke="#FCD34D" stroke-width="1.4"/>
  <text x="229" y="81" text-anchor="middle" font-family="system-ui, sans-serif" font-size="8" font-weight="700" fill="#92400E">escalate</text>
  <text x="229" y="91" text-anchor="middle" font-family="system-ui, sans-serif" font-size="7" fill="#B45309">VLM / human</text>
</svg>""",
    "image-classification": """<svg viewBox="0 0 280 112" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <rect x="20" y="16" width="104" height="64" rx="4" fill="#FAF5E9" stroke="#CBD5E1" stroke-width="1.5"/>
  <circle cx="72" cy="69" r="4.5" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.2"/>
  <rect x="40" y="86" width="64" height="18" rx="4" fill="#F1F5F9" stroke="#CBD5E1"/>
  <text x="72" y="98" text-anchor="middle" font-family="system-ui, sans-serif" font-size="8.5" font-weight="600" fill="#64748B">blank · skip</text>
  <rect x="156" y="16" width="104" height="64" rx="4" fill="#FFFDF8" stroke="#2761E3" stroke-width="1.5"/>
  <line x1="156" y1="30" x2="260" y2="30" stroke="#93C5FD" stroke-width="1"/>
  <rect x="166" y="38" width="62" height="5" rx="1.5" fill="#343A40"/>
  <rect x="166" y="48" width="80" height="4" rx="1.5" fill="#94A3B8"/>
  <rect x="166" y="56" width="52" height="4" rx="1.5" fill="#94A3B8"/>
  <circle cx="208" cy="69" r="4.5" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.2"/>
  <rect x="168" y="86" width="80" height="18" rx="4" fill="#EFF4FF" stroke="#93C5FD"/>
  <text x="208" y="98" text-anchor="middle" font-family="system-ui, sans-serif" font-size="8.5" font-weight="600" fill="#1D4ED8">content · keep</text>
</svg>""",
    "object-detection-and-segmentation": """<svg viewBox="0 0 280 112" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <rect x="34" y="10" width="212" height="92" rx="4" fill="#FAF6EE" stroke="#C8BFA9" stroke-width="1.5"/>
  <rect x="46" y="20" width="76" height="5" rx="1.5" fill="#B5AA95"/>
  <rect x="46" y="29" width="70" height="5" rx="1.5" fill="#B5AA95"/>
  <rect x="46" y="38" width="74" height="5" rx="1.5" fill="#B5AA95"/>
  <rect x="46" y="50" width="76" height="42" rx="2" fill="#E6DEC8"/>
  <path d="M54 84L70 64L84 76L96 62L114 84H54Z" fill="#A6977B"/>
  <circle cx="67" cy="60" r="5" fill="#C4B59B"/>
  <rect x="43" y="47" width="82" height="48" rx="2" stroke="#2761E3" stroke-width="2" stroke-dasharray="4 3"/>
  <rect x="43" y="34" width="66" height="14" rx="2" fill="#2761E3"/>
  <text x="48" y="44" font-family="ui-monospace, monospace" font-size="8" font-weight="700" fill="#FFFFFF">plate 0.96</text>
  <rect x="138" y="20" width="94" height="5" rx="1.5" fill="#B5AA95"/>
  <rect x="138" y="29" width="84" height="5" rx="1.5" fill="#B5AA95"/>
  <rect x="138" y="41" width="92" height="45" rx="2" fill="#E6DEC8"/>
  <ellipse cx="184" cy="63" rx="26" ry="15" stroke="#8C7E66" stroke-width="1.5" fill="#F5EFE2"/>
  <path d="M164 64C174 56 194 56 204 64" stroke="#8C7E66" stroke-width="1.2"/>
  <rect x="135" y="38" width="98" height="51" rx="2" stroke="#0F766E" stroke-width="2" stroke-dasharray="4 3"/>
  <rect x="172" y="25" width="61" height="14" rx="2" fill="#0F766E"/>
  <text x="177" y="35" font-family="ui-monospace, monospace" font-size="8" font-weight="700" fill="#FFFFFF">map 0.92</text>
</svg>""",
    "text-and-zero-shot-classification": """<svg viewBox="0 0 280 112" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <rect x="14" y="18" width="130" height="76" rx="4" fill="#FFFFFF" stroke="#CED4DA" stroke-width="1.5"/>
  <text x="24" y="36" font-family="Georgia, serif" font-size="8.5" fill="#343A40">“An elderly man seated</text>
  <text x="24" y="49" font-family="Georgia, serif" font-size="8.5" fill="#343A40">before a dramatic sunlit</text>
  <text x="24" y="62" font-family="Georgia, serif" font-size="8.5" fill="#343A40">landscape with rich</text>
  <text x="24" y="75" font-family="Georgia, serif" font-size="8.5" fill="#343A40">chiaroscuro drapery…”</text>
  <path d="M150 56H172M167 51L173 56L167 61" stroke="#2761E3" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
  <rect x="180" y="22" width="86" height="20" rx="4" fill="#EFF4FF" stroke="#2761E3" stroke-width="1.4"/>
  <text x="223" y="35" text-anchor="middle" font-family="system-ui, sans-serif" font-size="9" font-weight="600" fill="#1D4ED8">Baroque · 0.89</text>
  <rect x="180" y="48" width="86" height="20" rx="4" fill="#F8F9FA" stroke="#CED4DA"/>
  <text x="223" y="61" text-anchor="middle" font-family="system-ui, sans-serif" font-size="9" fill="#495057">Portrait · 0.74</text>
  <rect x="180" y="74" width="86" height="20" rx="4" fill="#F8F9FA" stroke="#E9ECEF"/>
  <text x="223" y="87" text-anchor="middle" font-family="system-ui, sans-serif" font-size="9" fill="#ADB5BD">Gothic · 0.04</text>
</svg>""",
    "ner-and-pii": """<svg viewBox="0 0 280 112" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <rect x="16" y="14" width="248" height="84" rx="4" fill="#FFFFFF" stroke="#CED4DA" stroke-width="1.5"/>
  <text x="28" y="38" font-family="Georgia, serif" font-size="10" fill="#343A40">Letter from</text>
  <rect x="86" y="25" width="78" height="18" rx="3" fill="#DBEAFE"/>
  <text x="91" y="38" font-family="Georgia, serif" font-size="10" font-weight="600" fill="#1E40AF">Mary Grant</text>
  <text x="169" y="38" font-family="Georgia, serif" font-size="10" fill="#343A40">in</text>
  <rect x="182" y="25" width="66" height="18" rx="3" fill="#DCFCE7"/>
  <text x="188" y="38" font-family="Georgia, serif" font-size="10" font-weight="600" fill="#166534">Edinburgh</text>
  <text x="28" y="64" font-family="Georgia, serif" font-size="10" fill="#343A40">on</text>
  <rect x="44" y="51" width="64" height="18" rx="3" fill="#FEF3C7"/>
  <text x="49" y="64" font-family="Georgia, serif" font-size="10" font-weight="600" fill="#92400E">14 May 1984</text>
  <text x="113" y="64" font-family="Georgia, serif" font-size="10" fill="#343A40">· tel</text>
  <rect x="138" y="51" width="96" height="18" rx="3" fill="#FEE2E2"/>
  <text x="144" y="64" font-family="ui-monospace, monospace" font-size="9" font-weight="600" fill="#991B1B">[PII: phone]</text>
  <rect x="28" y="76" width="38" height="14" rx="3" fill="#DBEAFE"/>
  <text x="47" y="86" text-anchor="middle" font-family="ui-monospace, monospace" font-size="7.5" font-weight="700" fill="#1E40AF">PER</text>
  <rect x="72" y="76" width="38" height="14" rx="3" fill="#DCFCE7"/>
  <text x="91" y="86" text-anchor="middle" font-family="ui-monospace, monospace" font-size="7.5" font-weight="700" fill="#166534">LOC</text>
  <rect x="116" y="76" width="42" height="14" rx="3" fill="#FEF3C7"/>
  <text x="137" y="86" text-anchor="middle" font-family="ui-monospace, monospace" font-size="7.5" font-weight="700" fill="#92400E">DATE</text>
  <rect x="164" y="76" width="40" height="14" rx="3" fill="#FEE2E2"/>
  <text x="184" y="86" text-anchor="middle" font-family="ui-monospace, monospace" font-size="7.5" font-weight="700" fill="#991B1B">PII</text>
</svg>""",
    "embeddings-and-semantic-search": """<svg viewBox="0 0 280 112" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <rect x="16" y="12" width="248" height="88" rx="4" fill="#FFFFFF" stroke="#CED4DA" stroke-width="1.5"/>
  <circle cx="96" cy="54" r="34" fill="#EFF4FF" stroke="#93C5FD" stroke-dasharray="3 3"/>
  <line x1="92" y1="52" x2="72" y2="38" stroke="#2761E3" stroke-width="1.2"/>
  <line x1="92" y1="52" x2="116" y2="42" stroke="#2761E3" stroke-width="1.2"/>
  <line x1="92" y1="52" x2="86" y2="74" stroke="#2761E3" stroke-width="1.2"/>
  <circle cx="92" cy="52" r="5" fill="#2761E3"/>
  <circle cx="72" cy="38" r="4" fill="#60A5FA"/>
  <circle cx="116" cy="42" r="4" fill="#60A5FA"/>
  <circle cx="86" cy="74" r="4" fill="#60A5FA"/>
  <circle cx="212" cy="34" r="4" fill="#CED4DA"/>
  <circle cx="228" cy="72" r="4" fill="#CED4DA"/>
  <circle cx="192" cy="78" r="4" fill="#CED4DA"/>
  <text x="28" y="30" font-family="system-ui, sans-serif" font-size="8" font-weight="600" fill="#1D4ED8">“whaling logs”</text>
  <text x="124" y="45" font-family="system-ui, sans-serif" font-size="7.5" fill="#2761E3">Arctic voyages</text>
  <text x="100" y="79" font-family="system-ui, sans-serif" font-size="7.5" fill="#2761E3">journaux de baleiniers</text>
  <text x="200" y="26" font-family="system-ui, sans-serif" font-size="7.5" fill="#868E96">botany</text>
</svg>""",
    "audio-transcription": """<svg viewBox="0 0 280 112" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <rect x="14" y="22" width="98" height="68" rx="4" fill="#EFF4FF" stroke="#93C5FD" stroke-width="1.5"/>
  <g stroke="#2761E3" stroke-width="3" stroke-linecap="round">
    <line x1="26" y1="50" x2="26" y2="62"/>
    <line x1="34" y1="42" x2="34" y2="70"/>
    <line x1="42" y1="34" x2="42" y2="78"/>
    <line x1="50" y1="46" x2="50" y2="66"/>
    <line x1="58" y1="30" x2="58" y2="82"/>
    <line x1="66" y1="40" x2="66" y2="72"/>
    <line x1="74" y1="48" x2="74" y2="64"/>
    <line x1="82" y1="36" x2="82" y2="76"/>
    <line x1="90" y1="44" x2="90" y2="68"/>
    <line x1="98" y1="51" x2="98" y2="61"/>
  </g>
  <path d="M122 56H148M142 50L149 56L142 62" stroke="#2761E3" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
  <rect x="158" y="16" width="108" height="80" rx="4" fill="#FFFFFF" stroke="#CED4DA" stroke-width="1.5"/>
  <text x="167" y="34" font-family="ui-monospace, monospace" font-size="7.5" font-weight="700" fill="#2761E3">00:14</text>
  <text x="196" y="34" font-family="system-ui, sans-serif" font-size="8" fill="#343A40">We started</text>
  <text x="167" y="47" font-family="system-ui, sans-serif" font-size="8" fill="#343A40">recording oral histories</text>
  <text x="167" y="64" font-family="ui-monospace, monospace" font-size="7.5" font-weight="700" fill="#2761E3">00:21</text>
  <text x="196" y="64" font-family="system-ui, sans-serif" font-size="8" fill="#343A40">in the north</text>
  <text x="167" y="77" font-family="system-ui, sans-serif" font-size="8" fill="#343A40">harbour in 1978…</text>
</svg>""",
}


REPO_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
UNSAFE_QMD_RE = re.compile(r"```|\{\{<|:::|<[a-zA-Z/!]")


def _check_safe_text(value: object, ctx: str, *, single_line: bool = False, no_brackets: bool = False) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{ctx} must be a non-empty string.")
    if single_line and ("\n" in value or "\r" in value):
        raise ValueError(f"{ctx} must be a single line.")
    if UNSAFE_QMD_RE.search(value):
        raise ValueError(f"{ctx} contains disallowed Markdown/Quarto/HTML syntax: {value!r}")
    if no_brackets and ("[" in value or "]" in value):
        raise ValueError(f"{ctx} must not contain '[' or ']': {value!r}")
    return value


def _check_safe_https_url(value: object, ctx: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{ctx} must be a string.")
    url = value.strip()
    if any(ch in url for ch in (" ", "\t", "\n", "\r", "(", ")", "<", ">", '"', "'", "`")):
        raise ValueError(f"{ctx} contains disallowed URL characters: {url!r}")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(f"{ctx} must be a valid https:// URL (got {url!r})")
    return url


def validate(data: dict) -> None:
    if not isinstance(data, dict) or "tasks" not in data or not isinstance(data["tasks"], list):
        raise ValueError("Top-level YAML must contain a 'tasks' list.")
    if "last_reviewed" in data and data["last_reviewed"] is not None:
        lr = str(data["last_reviewed"]).strip()
        if not DATE_RE.match(lr):
            raise ValueError(f"Top-level last_reviewed must be YYYY-MM-DD (got {lr!r})")
    seen_ids: set[str] = set()
    for idx, task in enumerate(data["tasks"], 1):
        if not isinstance(task, dict):
            raise ValueError(f"Task #{idx} must be a mapping.")
        for field in REQUIRED_TASK_FIELDS:
            if field not in task or task[field] in (None, "", []):
                raise ValueError(f"Task #{idx} ({task.get('id', '?')}) missing required field: {field}")
        tid = str(task["id"]).strip()
        if not SLUG_RE.match(tid):
            raise ValueError(f"Task #{idx} invalid id slug: {tid!r}")
        if tid in seen_ids:
            raise ValueError(f"Duplicate task id: {tid}")
        seen_ids.add(tid)
        _check_safe_text(task["title"], f"Task '{tid}' title", single_line=True)
        _check_safe_text(task["modality"], f"Task '{tid}' modality", single_line=True)
        _check_safe_text(task["summary"], f"Task '{tid}' summary")
        _check_safe_text(task["watch_outs"], f"Task '{tid}' watch_outs")
        _check_safe_text(task["agent_training_hint"], f"Task '{tid}' agent_training_hint")
        for list_field in ("hf_task_slugs", "glam_use_cases", "recommended_models"):
            if not isinstance(task[list_field], list):
                raise ValueError(f"Task '{tid}' field '{list_field}' must be a list.")
        for sidx, slug in enumerate(task["hf_task_slugs"], 1):
            if not isinstance(slug, str) or not SLUG_RE.match(slug.strip()):
                raise ValueError(f"Task '{tid}' hf_task_slugs #{sidx} invalid slug: {slug!r}")
        for uidx, uc in enumerate(task["glam_use_cases"], 1):
            _check_safe_text(uc, f"Task '{tid}' glam_use_cases #{uidx}", single_line=True)
        for midx, model in enumerate(task["recommended_models"], 1):
            if not isinstance(model, dict):
                raise ValueError(f"Task '{tid}' model #{midx} must be a mapping.")
            for mfield in REQUIRED_MODEL_FIELDS:
                if mfield not in model or not str(model[mfield]).strip():
                    raise ValueError(f"Task '{tid}' model #{midx} missing required field: {mfield}")
            repo_id = str(model["repo_id"]).strip()
            if not REPO_ID_RE.match(repo_id):
                raise ValueError(f"Task '{tid}' model #{midx} invalid repo_id: {repo_id!r}")
            _check_safe_text(str(model["size"]), f"Task '{tid}' model #{midx} size", single_line=True)
            _check_safe_text(str(model["license"]), f"Task '{tid}' model #{midx} license", single_line=True)
            _check_safe_text(str(model["why"]), f"Task '{tid}' model #{midx} why", single_line=True)
            vdate = str(model["verified_date"]).strip()
            if not DATE_RE.match(vdate):
                raise ValueError(f"Task '{tid}' model #{midx} verified_date must be YYYY-MM-DD (got {vdate!r})")
        resources = task.get("glam_resources")
        if resources is not None and not isinstance(resources, list):
            raise ValueError(f"Task '{tid}' glam_resources must be a list.")
        for ridx, res in enumerate(resources or [], 1):
            if not isinstance(res, dict):
                raise ValueError(f"Task '{tid}' resource #{ridx} must be a mapping.")
            _check_safe_text(res.get("label"), f"Task '{tid}' resource #{ridx} label", single_line=True, no_brackets=True)
            _check_safe_https_url(res.get("url"), f"Task '{tid}' resource #{ridx} url")
        ch = task.get("book_chapter")
        if ch is not None:
            if not isinstance(ch, dict):
                raise ValueError(f"Task '{tid}' book_chapter must be a mapping.")
            _check_safe_text(ch.get("label"), f"Task '{tid}' book_chapter label", single_line=True, no_brackets=True)
            raw_path = ch.get("path")
            if not isinstance(raw_path, str) or not raw_path.strip():
                raise ValueError(f"Task '{tid}' book_chapter missing path.")
            ch_path = (REPO_ROOT / "tasks" / raw_path).resolve()
            if not ch_path.is_relative_to(REPO_ROOT.resolve()) or ch_path.suffix != ".qmd":
                raise ValueError(f"Task '{tid}' book_chapter path must resolve to a .qmd inside repo: {raw_path!r}")
            if not ch_path.exists():
                raise ValueError(f"Task '{tid}' book_chapter path not found: {raw_path} ({ch_path})")
        if tid not in TASK_SVGS:
            print(f"WARNING: Task '{tid}' has no inline SVG in TASK_SVGS; rendering empty visual.", file=sys.stderr)


def modality_bucket(modality: str) -> str:
    m = modality.lower()
    if "document" in m:
        return "Documents"
    if "image" in m:
        return "Images"
    if "audio" in m:
        return "Audio"
    return "Text"


def md_escape(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def licence_summary(models: list[dict]) -> str:
    lics = list(dict.fromkeys(m["license"] for m in models))
    return ", ".join(lics) if len(lics) <= 2 else f"{lics[0]}, +{len(lics) - 1} more"


def render_ssr_cards(tasks_js: list[dict]) -> str:
    cards: list[str] = []
    for t in tasks_js:
        models = t["recommended_models"]
        n = len(models)
        e = html_lib.escape
        cards.append(
            f"""    <article class="glam-card" tabindex="0" role="button" aria-label="Inspect {e(t['title'])} ({n} candidate models)" data-task-id="{e(t['id'])}">
      <div class="glam-card-visual">{t['svg']}</div>
      <div class="glam-card-body">
        <div class="glam-card-meta">
          <span class="glam-badge glam-badge-{e(t['bucket'])}">{e(t['modality'])}</span>
          <span class="glam-slug">{e(t['hf_task_slugs'][0])}</span>
        </div>
        <div class="glam-card-title">{e(t['title'])}</div>
        <p class="glam-card-summary">{e(t['summary'])}</p>
        <div class="glam-card-footer">
          <span class="glam-count-summary">{n} candidate{'' if n == 1 else 's'} &middot; {e(licence_summary(models))}</span>
          <span class="glam-open-hint">Inspect &rarr;</span>
        </div>
      </div>
    </article>"""
        )
    return "\n".join(cards)


def render_json_ld(data: dict) -> str:
    item_list = {
        "@context": "https://schema.org",
        "@type": ["ItemList", "CreativeWork"],
        "name": "AI Tasks for GLAM",
        "description": "Practical guide mapping Hugging Face ML tasks to cultural heritage (GLAM) collection workflows with small open-weights candidate models.",
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "dateModified": str(data.get("last_reviewed", "")),
        "numberOfItems": len(data["tasks"]),
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": idx,
                "name": t["title"],
                "description": t["summary"],
                "url": f"https://danielvanstrien.xyz/ai-patterns-for-glam/tasks/glam-tasks.html#{t['id']}",
            }
            for idx, t in enumerate(data["tasks"], 1)
        ],
    }
    raw = json.dumps(item_list, ensure_ascii=False, default=str).replace("</", "<\\/")
    return f'<script type="application/ld+json">{raw}</script>'


def build_explorer_block(data: dict) -> str:
    tasks_js = []
    for t in data["tasks"]:
        item = dict(t)
        item["bucket"] = modality_bucket(t["modality"])
        item["svg"] = TASK_SVGS.get(t["id"], "")
        if item.get("book_chapter"):
            # Resolve relative to tasks/glam-tasks.html -> ../patterns/foo.html
            p = item["book_chapter"]["path"].replace(".qmd", ".html")
            item["book_chapter"] = {"label": item["book_chapter"]["label"], "href": p}
        tasks_js.append(item)

    payload = json.dumps(
        {
            "last_reviewed": str(data.get("last_reviewed", "")),
            "tasks": tasks_js,
        },
        ensure_ascii=False,
        default=str,
    ).replace("</", "<\\/")

    ssr_cards_html = render_ssr_cards(tasks_js)
    json_ld_html = render_json_ld(data)
    total_models = sum(len(t["recommended_models"]) for t in tasks_js)

    return f"""```{{=html}}
{json_ld_html}
<style>
  .glam-explorer,
  .glam-drawer {{
    --g-bg: #ffffff;
    --g-stage: #f8f9fa;
    --g-border: #dee2e6;
    --g-border-strong: #adb5bd;
    --g-ink: var(--bs-body-color, #343a40);
    --g-muted: #5c636a;
    --g-accent: #2761e3;
    --g-accent-soft: #eff4ff;
    --g-radius: 4px;
    font-family: inherit;
    color: var(--g-ink);
  }}
  .glam-explorer {{
    margin-top: 1.1rem;
  }}
  .glam-controls {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.75rem;
    align-items: center;
    justify-content: space-between;
    padding: 0.85rem 1rem;
    background: var(--g-stage);
    border: 1px solid var(--g-border);
    border-radius: var(--g-radius);
    margin-bottom: 0.75rem;
  }}
  .glam-pills {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }}
  .glam-pill {{
    border: 1px solid var(--g-border);
    background: var(--g-bg);
    color: var(--g-ink);
    padding: 0.32rem 0.72rem;
    border-radius: var(--g-radius);
    font-size: 0.86rem;
    font-weight: 500;
    cursor: pointer;
    transition: border-color 0.12s ease, background 0.12s ease, color 0.12s ease;
  }}
  .glam-pill:hover {{
    border-color: var(--g-accent);
    color: var(--g-accent);
  }}
  .glam-pill.active {{
    background: var(--g-accent);
    color: #ffffff;
    border-color: var(--g-accent);
  }}
  .glam-pill:focus-visible,
  .glam-card:focus-visible,
  .glam-btn:focus-visible,
  .glam-search:focus-visible {{
    outline: 2px solid var(--g-accent);
    outline-offset: 2px;
  }}
  .glam-right-controls {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.75rem;
    align-items: center;
  }}
  .glam-toggle {{
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    font-size: 0.84rem;
    color: var(--g-muted);
    cursor: pointer;
    user-select: none;
    margin: 0;
  }}
  .glam-search {{
    border: 1px solid var(--g-border);
    background: var(--g-bg);
    border-radius: var(--g-radius);
    padding: 0.34rem 0.7rem;
    font-size: 0.86rem;
    min-width: 245px;
    color: var(--g-ink);
  }}
  .glam-status {{
    font-size: 0.84rem;
    color: var(--g-muted);
    margin: 0 0 1rem;
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.5rem;
  }}
  .glam-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(265px, 1fr));
    gap: 1rem;
    margin-bottom: 2rem;
  }}
  .glam-card {{
    background: var(--g-bg);
    border: 1px solid var(--g-border);
    border-radius: var(--g-radius);
    overflow: hidden;
    display: flex;
    flex-direction: column;
    cursor: pointer;
    transition: border-color 0.14s ease, background 0.14s ease;
  }}
  .glam-card:hover {{
    border-color: var(--g-accent);
  }}
  .glam-card-visual {{
    background: var(--g-stage);
    border-bottom: 1px solid var(--g-border);
    padding: 0.65rem 0.65rem 0.45rem;
    display: flex;
    justify-content: center;
    align-items: center;
  }}
  .glam-card-visual svg {{
    width: 100%;
    max-width: 265px;
    height: auto;
    display: block;
  }}
  .glam-card-body {{
    padding: 0.9rem 1rem 0.95rem;
    display: flex;
    flex-direction: column;
    flex: 1;
    gap: 0.45rem;
  }}
  .glam-card-meta {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.4rem;
    flex-wrap: wrap;
  }}
  .glam-badge {{
    font-size: 0.71rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    padding: 0.14rem 0.48rem;
    border-radius: 3px;
  }}
  .glam-badge-Documents {{ background: #eff4ff; color: #1d4ed8; }}
  .glam-badge-Images {{ background: #ecfdf5; color: #047857; }}
  .glam-badge-Text {{ background: #f3f0ff; color: #5b21b6; }}
  .glam-badge-Audio {{ background: #fff1f2; color: #be123c; }}
  .glam-slug {{
    font-family: var(--bs-font-monospace, ui-monospace, monospace);
    font-size: 0.73rem;
    color: var(--g-muted);
    overflow-wrap: anywhere;
    word-break: break-word;
  }}
  .glam-card-title {{
    margin: 0;
    font-size: 1.08rem;
    font-weight: 600;
    line-height: 1.3;
    color: var(--g-ink);
  }}
  .glam-card-summary {{
    margin: 0;
    font-size: 0.89rem;
    line-height: 1.48;
    color: var(--g-muted);
    flex: 1;
  }}
  .glam-card-footer {{
    margin-top: 0.35rem;
    padding-top: 0.65rem;
    border-top: 1px solid #edf0f2;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.8rem;
  }}
  .glam-count-summary {{
    color: var(--g-muted);
    font-size: 0.78rem;
  }}
  .glam-open-hint {{
    color: var(--g-accent);
    font-weight: 600;
    white-space: nowrap;
  }}

  /* Slide-over detail drawer — sits cleanly above Quarto navbar/sidebar */
  .glam-backdrop {{
    position: fixed;
    inset: 0;
    background: rgba(33, 37, 41, 0.45);
    opacity: 0;
    pointer-events: none;
    transition: opacity 0.16s ease;
    z-index: 1060;
  }}
  .glam-backdrop.open {{
    opacity: 1;
    pointer-events: auto;
  }}
  .glam-drawer {{
    position: fixed;
    top: 0;
    right: 0;
    bottom: 0;
    width: min(600px, 100vw);
    background: var(--g-bg);
    border-left: 1px solid var(--g-border);
    box-shadow: -6px 0 28px rgba(33, 37, 41, 0.16);
    transform: translateX(100%);
    visibility: hidden;
    transition: transform 0.2s ease, visibility 0.2s ease;
    z-index: 1070 !important;
    display: flex;
    flex-direction: column;
  }}
  .glam-drawer.open {{
    transform: translateX(0);
    visibility: visible;
  }}
  .glam-drawer-header {{
    padding: 1rem 1.3rem;
    border-bottom: 1px solid var(--g-border);
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.75rem;
  }}
  .glam-drawer-header > div:first-child {{
    min-width: 0;
  }}
  .glam-drawer-title {{
    margin: 0;
    font-size: 1.25rem;
    font-weight: 600;
    line-height: 1.25;
    overflow-wrap: anywhere;
  }}
  .glam-drawer-badges {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
    margin-bottom: 0.35rem;
  }}
  .glam-drawer-actions {{
    display: flex;
    gap: 0.4rem;
    flex-shrink: 0;
  }}
  .glam-btn {{
    border: 1px solid var(--g-border);
    background: var(--g-stage);
    color: var(--g-ink);
    border-radius: var(--g-radius);
    padding: 0.3rem 0.6rem;
    font-size: 0.8rem;
    font-weight: 500;
    cursor: pointer;
    text-decoration: none;
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
  }}
  .glam-btn:hover {{
    border-color: var(--g-accent);
    color: var(--g-accent);
    text-decoration: none;
  }}
  .glam-drawer-content {{
    padding: 1.1rem 1.3rem 2rem;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 1rem;
  }}
  .glam-drawer-visual {{
    background: var(--g-stage);
    border: 1px solid var(--g-border);
    border-radius: var(--g-radius);
    padding: 0.55rem 0.75rem;
    display: flex;
    justify-content: center;
  }}
  .glam-drawer-visual svg {{
    width: 100%;
    max-width: 255px;
    height: auto;
  }}
  .glam-section-label {{
    margin: 0 0 0.4rem;
    font-size: 0.78rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--g-muted);
  }}
  .glam-subnote {{
    margin: -0.2rem 0 0.55rem;
    font-size: 0.82rem;
    color: var(--g-muted);
  }}
  .glam-use-list {{
    margin: 0;
    padding-left: 1.2rem;
    font-size: 0.92rem;
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
  }}
  .glam-model-list {{
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
  }}
  .glam-model-card {{
    border: 1px solid var(--g-border);
    border-radius: var(--g-radius);
    padding: 0.68rem 0.85rem;
    background: var(--g-stage);
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
  }}
  .glam-model-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.4rem;
  }}
  .glam-model-repo {{
    font-family: var(--bs-font-monospace, ui-monospace, monospace);
    font-size: 0.83rem;
    font-weight: 600;
    color: var(--g-accent);
    overflow-wrap: anywhere;
    word-break: break-word;
  }}
  .glam-lic {{
    font-family: var(--bs-font-monospace, ui-monospace, monospace);
    font-size: 0.72rem;
    padding: 0.12rem 0.45rem;
    border-radius: 3px;
    font-weight: 600;
  }}
  .glam-lic-ok {{ background: #dcfce7; color: #166534; }}
  .glam-lic-warn {{ background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; }}
  .glam-model-why {{ margin: 0; font-size: 0.87rem; color: var(--g-ink); }}
  .glam-model-sub {{ font-size: 0.76rem; color: var(--g-muted); }}
  .glam-watchout {{
    background: #fffbeb;
    border: 1px solid #fde68a;
    border-left: 4px solid #d97706;
    border-radius: 0 var(--g-radius) var(--g-radius) 0;
    padding: 0.75rem 0.9rem;
    font-size: 0.89rem;
  }}
  .glam-watchout strong {{
    display: block;
    margin-bottom: 0.2rem;
    color: #92400e;
  }}
  .glam-agent-hint {{
    background: var(--g-accent-soft);
    border: 1px solid #bfdbfe;
    border-left: 4px solid var(--g-accent);
    border-radius: 0 var(--g-radius) var(--g-radius) 0;
    padding: 0.75rem 0.9rem;
    font-size: 0.89rem;
  }}
  .glam-agent-hint strong {{
    display: block;
    margin-bottom: 0.2rem;
    color: #1e3a8a;
  }}
  .glam-hf-intro {{
    background: var(--g-stage);
    border: 1px solid var(--g-border);
    border-radius: var(--g-radius);
    padding: 0.65rem 0.85rem;
    font-size: 0.85rem;
    color: var(--g-muted);
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem 0.6rem;
  }}
  .glam-hf-intro a {{
    font-weight: 600;
    color: var(--g-accent);
  }}
  .glam-link-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
  }}

  @media (max-width: 576px) {{
    .glam-right-controls {{
      width: 100%;
    }}
    .glam-search {{
      width: 100%;
      min-width: 0;
      box-sizing: border-box;
      font-size: 1rem;
    }}
    .glam-toggle {{
      align-items: flex-start;
    }}
    .glam-toggle input {{
      margin-top: 0.22rem;
      flex-shrink: 0;
    }}
    .glam-drawer-header,
    .glam-drawer-content {{
      padding-left: 1rem;
      padding-right: 1rem;
    }}
  }}

  /* Keep clean Markdown tables for PDF/print and search indexing; show interactive UI on screen */
  .glam-print-only {{ display: none; }}
  .glam-print-only.is-revealed {{ display: block; margin-top: 2rem; }}
  @media print {{
    .glam-explorer, .glam-backdrop, .glam-drawer {{ display: none !important; }}
    .glam-print-only {{ display: block !important; }}
  }}
</style>
<noscript>
  <style>
    .glam-explorer, .glam-backdrop, .glam-drawer {{ display: none !important; }}
    .glam-print-only {{ display: block !important; }}
  </style>
</noscript>

<div class="glam-explorer" id="glam-explorer-root">
  <div class="glam-controls" role="region" aria-label="Filter GLAM tasks">
    <div class="glam-pills" id="glam-modality-pills"></div>
    <div class="glam-right-controls">
      <label class="glam-toggle">
        <input type="checkbox" id="glam-permissive-only" />
        Permissive licences only (Apache-2.0 / MIT / CC-BY)
      </label>
      <input type="search" id="glam-search-input" class="glam-search" placeholder="Search tasks or models…" aria-label="Search tasks or models" />
    </div>
  </div>
  <div class="glam-status">
    <span id="glam-status-count" aria-live="polite">Showing {len(tasks_js)} of {len(tasks_js)} tasks · {total_models} of {total_models} candidate models</span>
    <span>Click any card for candidate models, licences, and caveats</span>
  </div>
  <div class="glam-grid" id="glam-task-grid">
{ssr_cards_html}
  </div>
</div>

<div class="glam-backdrop" id="glam-backdrop"></div>
<div class="glam-drawer" id="glam-drawer" role="dialog" aria-modal="true" aria-labelledby="glam-drawer-title" aria-hidden="true" inert>
  <div class="glam-drawer-header">
    <div>
      <div class="glam-drawer-badges" id="glam-drawer-badges"></div>
      <div class="glam-drawer-title" id="glam-drawer-title" role="heading" aria-level="2"></div>
    </div>
    <div class="glam-drawer-actions">
      <button type="button" class="glam-btn" id="glam-copy-link">Copy link</button>
      <button type="button" class="glam-btn" id="glam-drawer-close" aria-label="Close task details">Close &times;</button>
    </div>
  </div>
  <div class="glam-drawer-content" id="glam-drawer-content"></div>
</div>

<script>
(function() {{
  const DATA = {payload};
  const PERMISSIVE = new Set(["apache-2.0", "mit", "cc-by-4.0", "cc-by-3.0", "bsd-2-clause", "bsd-3-clause", "isc", "cc0-1.0"]);

  let activeBucket = "All";
  let query = "";
  let permissiveOnly = false;
  let activeTaskId = null;
  let lastTriggerEl = null;
  let inertedNodes = [];

  const esc = (s) => String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");

  const isPermissive = (lic) => PERMISSIVE.has(String(lic || "").toLowerCase());
  const filteredModels = (task) => permissiveOnly
    ? task.recommended_models.filter((m) => isPermissive(m.license))
    : task.recommended_models;

  const buckets = ["All", "Documents", "Images", "Text", "Audio"];
  const pillsEl = document.getElementById("glam-modality-pills");
  const gridEl = document.getElementById("glam-task-grid");
  const statusEl = document.getElementById("glam-status-count");
  const drawerEl = document.getElementById("glam-drawer");
  const drawerContentEl = document.getElementById("glam-drawer-content");
  const backdropEl = document.getElementById("glam-backdrop");
  const closeBtn = document.getElementById("glam-drawer-close");
  const copyLinkBtn = document.getElementById("glam-copy-link");

  // Portal backdrop + drawer to document.body so they sit above Quarto's sidebar stacking context
  document.body.append(backdropEl, drawerEl);

  function licenceSummary(models) {{
    const lics = Array.from(new Set(models.map((m) => m.license)));
    return lics.length <= 2 ? lics.join(", ") : `${{lics[0]}}, +${{lics.length - 1}} more`;
  }}

  function initPills() {{
    pillsEl.innerHTML = "";
    for (const b of buckets) {{
      const count = b === "All" ? DATA.tasks.length : DATA.tasks.filter((t) => t.bucket === b).length;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.dataset.bucket = b;
      btn.className = "glam-pill" + (activeBucket === b ? " active" : "");
      btn.setAttribute("aria-pressed", String(activeBucket === b));
      btn.textContent = `${{b}} (${{count}})`;
      btn.onclick = () => {{
        activeBucket = b;
        updatePills();
        renderGrid();
      }};
      pillsEl.appendChild(btn);
    }}
  }}

  function updatePills() {{
    for (const btn of pillsEl.querySelectorAll("button[data-bucket]")) {{
      const isActive = btn.dataset.bucket === activeBucket;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-pressed", String(isActive));
    }}
  }}

  function renderGrid() {{
    const q = query.trim().toLowerCase();
    const visible = DATA.tasks.filter((t) => {{
      if (activeBucket !== "All" && t.bucket !== activeBucket) return false;
      const models = filteredModels(t);
      if (models.length === 0) return false;
      if (!q) return true;
      const hay = [
        t.title, t.summary, t.modality, ...t.hf_task_slugs,
        ...t.glam_use_cases, t.watch_outs, t.agent_training_hint,
        ...models.map((m) => `${{m.repo_id}} ${{m.license}} ${{m.why}}`)
      ].join(" ").toLowerCase();
      return hay.includes(q);
    }});

    const totalModels = DATA.tasks.reduce((acc, t) => acc + t.recommended_models.length, 0);
    const shownModels = visible.reduce((acc, t) => acc + filteredModels(t).length, 0);
    const hiddenByLicence = visible.reduce(
      (acc, t) => acc + (t.recommended_models.length - filteredModels(t).length),
      0
    );
    const licenceNote = permissiveOnly && hiddenByLicence > 0
      ? ` (${{hiddenByLicence}} non-permissive hidden)`
      : "";
    statusEl.textContent = `Showing ${{visible.length}} of ${{DATA.tasks.length}} tasks · ${{shownModels}} of ${{totalModels}} candidate models${{licenceNote}}`;

    gridEl.innerHTML = "";
    if (visible.length === 0) {{
      gridEl.innerHTML = '<p style="color:#5c636a; grid-column:1/-1; margin:0.5rem 0;">No matching tasks. Try clearing your filter.</p>';
      return;
    }}

    for (const t of visible) {{
      const models = filteredModels(t);
      const card = document.createElement("article");
      card.className = "glam-card";
      card.tabIndex = 0;
      card.setAttribute("role", "button");
      card.setAttribute("aria-label", `Inspect ${{t.title}} (${{models.length}} candidate models)`);
      card.dataset.taskId = t.id;
      card.innerHTML = `
        <div class="glam-card-visual">${{t.svg}}</div>
        <div class="glam-card-body">
          <div class="glam-card-meta">
            <span class="glam-badge glam-badge-${{esc(t.bucket)}}">${{esc(t.modality)}}</span>
            <span class="glam-slug">${{esc(t.hf_task_slugs[0])}}</span>
          </div>
          <div class="glam-card-title">${{esc(t.title)}}</div>
          <p class="glam-card-summary">${{esc(t.summary)}}</p>
          <div class="glam-card-footer">
            <span class="glam-count-summary">${{models.length}} candidate${{models.length === 1 ? "" : "s"}} &middot; ${{esc(licenceSummary(models))}}</span>
            <span class="glam-open-hint">Inspect &rarr;</span>
          </div>
        </div>
      `;
      card.onclick = () => openDrawer(t, card, true);
      card.onkeydown = (e) => {{
        if (e.key === "Enter" || e.key === " ") {{
          e.preventDefault();
          openDrawer(t, card, true);
        }}
      }};
      gridEl.appendChild(card);
    }}
  }}

  function setBackgroundInert(enable) {{
    if (enable) {{
      inertedNodes = [];
      for (const el of Array.from(document.body.children)) {{
        if (el === drawerEl || el === backdropEl) continue;
        if (!el.hasAttribute("inert")) {{
          el.setAttribute("inert", "");
          inertedNodes.push(el);
        }}
      }}
    }} else {{
      for (const el of inertedNodes) {{
        el.removeAttribute("inert");
      }}
      inertedNodes = [];
    }}
  }}

  function openDrawer(t, triggerEl, pushHash) {{
    const printRef = document.querySelector(".glam-print-only");
    if (printRef) printRef.classList.remove("is-revealed");
    const wasOpen = Boolean(activeTaskId);
    activeTaskId = t.id;
    if (!wasOpen) {{
      lastTriggerEl = triggerEl || document.activeElement;
    }}

    if (pushHash && window.location.hash !== `#${{t.id}}`) {{
      history.pushState(null, "", `#${{t.id}}`);
    }}

    document.getElementById("glam-drawer-badges").innerHTML = `
      <span class="glam-badge glam-badge-${{esc(t.bucket)}}">${{esc(t.modality)}}</span>
    `;
    document.getElementById("glam-drawer-title").textContent = t.title;

    const models = filteredModels(t);
    const hiddenCount = t.recommended_models.length - models.length;
    const hiddenNote = hiddenCount > 0
      ? `<p class="glam-subnote">${{hiddenCount}} additional model hidden by the permissive-licence filter.</p>`
      : "";

    const modelCards = models.map((m) => `
      <div class="glam-model-card">
        <div class="glam-model-top">
          <a class="glam-model-repo" href="https://huggingface.co/${{esc(m.repo_id)}}" target="_blank" rel="noopener">${{esc(m.repo_id)}} &#8599;</a>
          <span class="glam-lic ${{isPermissive(m.license) ? "glam-lic-ok" : "glam-lic-warn"}}">${{esc(m.license)}}</span>
        </div>
        <p class="glam-model-why">${{esc(m.why)}}</p>
        <div class="glam-model-sub">Size: ${{esc(m.size)}} &middot; Verified ${{esc(m.verified_date)}}</div>
      </div>
    `).join("");

    const links = [];
    if (t.book_chapter) {{
      links.push(`<a class="glam-btn" href="${{esc(t.book_chapter.href)}}">Read chapter: ${{esc(t.book_chapter.label)}} &rarr;</a>`);
    }}
    for (const r of (t.glam_resources || [])) {{
      links.push(`<a class="glam-btn" href="${{esc(r.url)}}" target="_blank" rel="noopener">${{esc(r.label)}} &#8599;</a>`);
    }}

    const hfIntroLinks = t.hf_task_slugs
      .map((s) => `<a href="https://huggingface.co/tasks/${{encodeURIComponent(s)}}" target="_blank" rel="noopener">${{esc(s)}} &#8599;</a>`)
      .join(" &middot; ");

    drawerContentEl.innerHTML = `
      <div class="glam-drawer-visual">${{t.svg}}</div>
      <p style="margin:0; font-size:0.95rem;">${{esc(t.summary)}}</p>
      <div class="glam-hf-intro">
        <span><strong>Generic task intro (Hugging Face Tasks):</strong></span>
        <span>${{hfIntroLinks}}</span>
      </div>
      <div>
        <div class="glam-section-label">GLAM use cases</div>
        <ul class="glam-use-list">${{t.glam_use_cases.map((u) => `<li>${{esc(u)}}</li>`).join("")}}</ul>
      </div>
      <div>
        <div class="glam-section-label">Candidate open models to test (${{models.length}})</div>
        <p class="glam-subnote">Rankings flip by material — test 2–3 on a small sample of your own collection.</p>
        ${{hiddenNote}}
        <div class="glam-model-list">${{modelCards}}</div>
      </div>
      <div class="glam-agent-hint">
        <strong>Training your own model with an agent</strong>
        ${{esc(t.agent_training_hint)}}
        <div style="margin-top:0.35rem;"><a href="../patterns/agentic-workflows.html" style="font-size:0.83rem; font-weight:600;">See: Agentic Data and Model Development &rarr;</a></div>
      </div>
      <div class="glam-watchout">
        <strong>Watch out for</strong>
        ${{esc(t.watch_outs)}}
      </div>
      ${{links.length ? `<div><div class="glam-section-label">Resources &amp; deep dives</div><div class="glam-link-row">${{links.join("")}}</div></div>` : ""}}
    `;

    drawerContentEl.scrollTop = 0;
    drawerEl.removeAttribute("inert");
    drawerEl.classList.add("open");
    drawerEl.setAttribute("aria-hidden", "false");
    backdropEl.classList.add("open");
    if (!wasOpen) {{
      setBackgroundInert(true);
      document.body.style.overflow = "hidden";
    }}
    copyLinkBtn.textContent = "Copy link";
    closeBtn.focus();
  }}

  function closeDrawer(updateHash, restoreFocus = true) {{
    if (!activeTaskId) return;
    const closedId = activeTaskId;
    activeTaskId = null;
    drawerEl.classList.remove("open");
    drawerEl.setAttribute("aria-hidden", "true");
    drawerEl.setAttribute("inert", "");
    backdropEl.classList.remove("open");
    setBackgroundInert(false);
    document.body.style.overflow = "";
    if (updateHash && window.location.hash) {{
      history.pushState(null, "", window.location.pathname + window.location.search);
    }}
    if (restoreFocus) {{
      const fallbackCard = gridEl.querySelector(`[data-task-id="${{CSS.escape(closedId)}}"]`);
      const target = (lastTriggerEl && document.contains(lastTriggerEl)) ? lastTriggerEl : fallbackCard;
      if (target && typeof target.focus === "function") {{
        target.focus();
      }}
    }}
    lastTriggerEl = null;
  }}

  function syncFromHash() {{
    let id = window.location.hash.replace(/^#/, "");
    try {{ id = decodeURIComponent(id); }} catch {{}}
    const printRef = document.querySelector(".glam-print-only");
    const found = DATA.tasks.find((t) => t.id === id);
    if (found) {{
      if (printRef) printRef.classList.remove("is-revealed");
      if (activeTaskId !== found.id) {{
        const card = gridEl.querySelector(`[data-task-id="${{CSS.escape(found.id)}}"]`);
        openDrawer(found, card, false);
      }}
      return;
    }}
    if (id && printRef) {{
      const target = document.getElementById(id);
      if (target && printRef.contains(target)) {{
        let sectionTask = null;
        for (let el = target; el && el !== printRef; el = el.parentElement) {{
          if (el.id) {{
            sectionTask = DATA.tasks.find((t) => t.id === el.id);
            if (sectionTask) break;
          }}
        }}
        if (sectionTask) {{
          printRef.classList.remove("is-revealed");
          if (activeTaskId !== sectionTask.id) {{
            const card = gridEl.querySelector(`[data-task-id="${{CSS.escape(sectionTask.id)}}"]`);
            openDrawer(sectionTask, card, false);
          }}
          return;
        }}
        if (activeTaskId) closeDrawer(false, false);
        printRef.classList.add("is-revealed");
        if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
        target.focus({{ preventScroll: true }});
        const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        target.scrollIntoView({{ behavior: reducedMotion ? "auto" : "smooth", block: "start" }});
        return;
      }}
    }}
    if (printRef) printRef.classList.remove("is-revealed");
    if (activeTaskId) {{
      closeDrawer(false);
    }}
  }}

  closeBtn.onclick = () => closeDrawer(true);
  backdropEl.onclick = () => closeDrawer(true);
  copyLinkBtn.onclick = async () => {{
    try {{
      await navigator.clipboard.writeText(window.location.href);
      copyLinkBtn.textContent = "Copied!";
      setTimeout(() => {{ copyLinkBtn.textContent = "Copy link"; }}, 1400);
    }} catch {{
      copyLinkBtn.textContent = "Copy URL above";
    }}
  }};

  document.addEventListener("keydown", (e) => {{
    if (!activeTaskId) return;
    if (e.key === "Escape") {{
      closeDrawer(true);
      return;
    }}
    if (e.key === "Tab") {{
      const focusable = Array.from(
        drawerEl.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])')
      ).filter((el) => el.offsetParent !== null);
      if (focusable.length === 0) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (e.shiftKey && document.activeElement === first) {{
        e.preventDefault();
        last.focus();
      }} else if (!e.shiftKey && document.activeElement === last) {{
        e.preventDefault();
        first.focus();
      }}
    }}
  }});
  window.addEventListener("hashchange", syncFromHash);
  window.addEventListener("popstate", syncFromHash);

  document.getElementById("glam-search-input").addEventListener("input", (e) => {{
    query = e.target.value;
    renderGrid();
  }});
  document.getElementById("glam-permissive-only").addEventListener("change", (e) => {{
    permissiveOnly = e.target.checked;
    renderGrid();
    if (activeTaskId) {{
      const t = DATA.tasks.find((x) => x.id === activeTaskId);
      if (t) openDrawer(t, lastTriggerEl, false);
    }}
  }});

  initPills();
  renderGrid();
  if (document.readyState === "loading") {{
    document.addEventListener("DOMContentLoaded", syncFromHash, {{ once: true }});
  }} else {{
    syncFromHash();
  }}
}})();
</script>
```"""


def render_qmd(data: dict) -> str:
    last_reviewed = data.get("last_reviewed", "unknown")
    tasks = data["tasks"]

    lines: list[str] = [
        "---",
        "page-layout: full",
        "toc: false",
        'description: "Practical guide mapping Hugging Face ML tasks (OCR, structured extraction, decision routing, image classification, object detection, NER, semantic search, audio transcription) to libraries, archives, and museums with small open-weights models."',
        "---",
        "",
        "<!-- AUTO-GENERATED from tasks/glam-tasks.yml by scripts/build_tasks_qmd.py. -->",
        "<!-- Edit tasks/glam-tasks.yml and re-run `uv run scripts/build_tasks_qmd.py`. -->",
        "",
        "# AI Tasks for GLAM",
        "",
        "Most AI conversations start and end with chatbots. In practice, much of the useful AI work in galleries, libraries, archives, and museums maps onto **specific, well-defined ML tasks** — classifying pages, cropping illustrations, extracting structured fields, transcribing oral history, or finding similar items — where small open-weights models often beat general chatbots on cost, speed, privacy, and repeatability.",
        "",
        "This chapter adapts the [Hugging Face Tasks](https://huggingface.co/tasks) taxonomy to GLAM collections, pairing each task with concrete collection workflows and small open-weights candidates verified on the Hub.",
        "",
        "::: {.callout-note}",
        f"**Catalogue snapshot:** Hub models last verified `{last_reviewed}` from [`tasks/glam-tasks.yml`](https://github.com/davanstrien/ai-patterns-for-glam/blob/main/tasks/glam-tasks.yml). None of the models listed below is a universal default — rankings flip depending on your material, so test two or three candidates on a small sample of your own collection.",
        ":::",
        "",
        build_explorer_block(data),
        "",
        "::: {.glam-print-only}",
        "",
        "## Quick Reference {.unnumbered}",
        "",
        "| Task | Modality | Typical GLAM job | Candidate models |",
        "|---|---|---|---|",
    ]

    for task in tasks:
        first_use = md_escape(task["glam_use_cases"][0])
        model_names = ", ".join(
            f"[`{m['repo_id'].split('/', 1)[-1]}`](https://huggingface.co/{m['repo_id']})"
            for m in task["recommended_models"][:2]
        )
        lines.append(
            f"| {md_escape(task['title'])} | {md_escape(task['modality'])} | {first_use} | {model_names} |"
        )

    lines.append("")
    lines.append(': {tbl-colwidths="[24,14,34,28]"}')
    lines.append("")

    for task in tasks:
        lines.append(f"## {task['title']} {{#{task['id']} .unnumbered}}")
        lines.append("")
        task_links = " · ".join(
            f"[`{slug}`](https://huggingface.co/tasks/{slug})" for slug in task["hf_task_slugs"]
        )
        meta_bits = [f"**Modality:** {task['modality']}", f"**Generic intro (HF Tasks):** {task_links}"]
        if task.get("book_chapter"):
            ch = task["book_chapter"]
            meta_bits.append(f"**Related chapter:** [{ch['label']}]({ch['path']})")
        lines.append(" | ".join(meta_bits))
        lines.append("")
        lines.append(task["summary"])
        lines.append("")
        lines.append("### GLAM use cases {.unnumbered}")
        lines.append("")
        for uc in task["glam_use_cases"]:
            lines.append(f"- {uc}")
        lines.append("")
        lines.append("### Candidate open models to test {.unnumbered}")
        lines.append("")
        lines.append("| Model | Size & licence | Why it is worth testing |")
        lines.append("|---|---|---|")
        for m in task["recommended_models"]:
            repo = m["repo_id"]
            size_lic = f"{md_escape(m['size'])} · `{md_escape(m['license'])}`"
            lines.append(
                f"| [`{repo}`](https://huggingface.co/{repo}) | {size_lic} | {md_escape(m['why'])} |"
            )
        lines.append("")
        lines.append(': {tbl-colwidths="[38,18,44]"}')
        lines.append("")
        resources = task.get("glam_resources") or []
        if resources:
            res_links = " · ".join(f"[{r['label']}]({r['url']})" for r in resources)
            lines.append(f"**GLAM resources:** {res_links}")
            lines.append("")
        lines.append("::: {.callout-note}")
        lines.append("## Training your own model with an agent")
        lines.append(f"{task['agent_training_hint']} See [Agentic Data and Model Development](../patterns/agentic-workflows.qmd).")
        lines.append(":::")
        lines.append("")
        lines.append("::: {.callout-tip}")
        lines.append("## Watch out for")
        lines.append(task["watch_outs"])
        lines.append(":::")
        lines.append("")

    lines.extend(
        [
            ":::",
            "",
            "## How This Page Is Maintained {.unnumbered}",
            "",
            "The task catalogue lives in [`tasks/glam-tasks.yml`](https://github.com/davanstrien/ai-patterns-for-glam/blob/main/tasks/glam-tasks.yml) and is rendered into this page by `scripts/build_tasks_qmd.py`. Separating the editorial GLAM framing (`glam_use_cases`, `watch_outs`) from the candidate model list (`recommended_models`, licences, verification dates) makes it straightforward to check links, licences, and newer small open models on a schedule via pull requests — with a human editor reviewing every change before merge.",
            "",
        ]
    )

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate tasks/glam-tasks.qmd from tasks/glam-tasks.yml")
    parser.add_argument("--input", type=Path, default=DEFAULT_YAML, help="Input YAML catalogue")
    parser.add_argument("--output", type=Path, default=DEFAULT_QMD, help="Output Quarto .qmd file")
    parser.add_argument("--check", action="store_true", help="Exit non-zero if output is out of date")
    parser.add_argument("--validate-only", action="store_true", help="Validate YAML schema without writing output")
    args = parser.parse_args()

    data = yaml.safe_load(args.input.read_text(encoding="utf-8"))
    validate(data)
    if args.validate_only:
        print(f"OK: {args.input} passed validation ({len(data['tasks'])} tasks)")
        return 0
    rendered = render_qmd(data)

    if args.check:
        current = args.output.read_text(encoding="utf-8") if args.output.exists() else ""
        if current != rendered:
            print(f"{args.output} is out of date. Run: uv run scripts/build_tasks_qmd.py", file=sys.stderr)
            return 1
        print(f"OK: {args.output} matches {args.input}")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(f"Wrote {args.output} ({len(data['tasks'])} visual tasks + print fallback)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
