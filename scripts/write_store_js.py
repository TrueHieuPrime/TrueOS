#!/usr/bin/env python3
"""Write edu-store-web/public/store.js -- full rewrite."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
TARGET = os.path.join(REPO, "edu-store-web", "public", "store.js")

parts = []

parts.append("// Edu Store - Store JS (DESIGN_PLAN.md sec4)")
parts.append("// Icons: SVG stroke 1.5px, currentColor, 16/20/24 px - no emoji.")
parts.append("")
parts.append("'use strict';")
parts.append("")
parts.append("var ICONS = {};")
parts.append('ICONS.math = \'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19L12 5l8 14H4z"/><path d="M9 14h6"/></svg>\';')
parts.append('ICONS.calc = \'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="2" width="14" height="20" rx="2"/><path d="M8 6h8M8 10h2M12 10h2M16 10h0M8 14h2M12 14h2M16 14h0M8 18h6"/></svg>\';')
parts.append('ICONS.science = \'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-9V3"/></svg>\';')
parts.append('ICONS.code = \'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>\';')
parts.append('ICONS.lang = \'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>\';')
parts.append('ICONS.office = \'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>\';')

with open(TARGET, "w", encoding="utf-8") as f:
    f.write("\n".join(parts))
    f.write("\n")

print(f"Written {len(parts)} lines to {TARGET}")
