"""Design tokens and static assets (fonts, Lucide icon sprite, stylesheet) for the redesigned UI.

Tokens live as CSS custom properties in webapp/static/autoplay.css. Icons are Lucide SVG symbols in
webapp/static/icons.svg, used through Quasar's `svguse:` icon names so every q-icon/q-btn accepts them.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from nicegui import app, ui

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
ASSETS_URL = "/assets"


def _version(name: str) -> str:
    """Content hash used as a cache-busting query string."""
    return hashlib.sha256((STATIC_DIR / name).read_bytes()).hexdigest()[:10]


CSS_URL = f"{ASSETS_URL}/autoplay.css?v={_version('autoplay.css')}"
SPRITE_URL = f"{ASSETS_URL}/icons.svg?v={_version('icons.svg')}"


# Quasar brand palette = the CSS tokens (accent, failed, passed, warning). Mirrors autoplay.css :root.
BRAND = {
    "primary": "#2851E6", "secondary": "#344054", "accent": "#2851E6", "dark": "#0E1525",
    "positive": "#157043", "negative": "#B42318", "info": "#1F3EAB", "warning": "#B25E00",
}


THEME_JS_URL = f"{ASSETS_URL}/theme.js?v={_version('theme.js')}"
# the app inlines it; the sign-in pages link it
THEME_JS = f"<script>{(STATIC_DIR / 'theme.js').read_text(encoding='utf-8')}</script>"


# the toggle of the sign-in pages (script: THEME_JS_URL)
THEME_TOGGLE = (
    '<button type="button" class="theme-toggle" data-theme-toggle aria-label="Switch between light and dark mode" '
    'title="Light / dark mode">'
    '<svg class="i-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.985 12.486a9 9 0 1 1-9.473-9.472'
    'c.405-.022.617.46.402.803a6 6 0 0 0 8.268 8.268c.344-.215.825-.004.803.401"/></svg>'
    '<svg class="i-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/>'
    '<path d="M12 2v2M12 20v2m-7.07-17.07 1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M6.34 17.66l-1.41 1.41'
    'M19.07 4.93l-1.41 1.41"/></svg></button>'
)


def register_assets() -> None:
    """Serve webapp/static and set app-wide component defaults (call before the first page is built)."""
    app.add_static_files(ASSETS_URL, STATIC_DIR, max_cache_age=3600)
    select_props = (f'outlined dense options-dense dropdown-icon="{icon("chevron-down")}" '
                    f'clear-icon="{icon("circle-x")}" popup-content-class="any-menu"')
    ui.select.default_props(select_props)
    for element in (ui.input, ui.number, ui.textarea, ui.input_chips):
        element.default_props(f'outlined dense clear-icon="{icon("circle-x")}"')
    ui.button.default_props("unelevated no-caps")
    ui.expansion.default_props(f'expand-icon="{icon("chevron-down")}"')


def apply_brand() -> None:
    """Per page: Quasar colour palette from the tokens."""
    ui.colors(**BRAND)


def add_head() -> None:
    """Per page: stylesheet and the font preloads that are visible above the fold."""
    preload = "".join(
        f'<link rel="preload" href="{ASSETS_URL}/fonts/{f}.woff2" as="font" type="font/woff2" crossorigin>'
        for f in ("ibm-plex-sans-latin-500-normal", "ibm-plex-sans-latin-600-normal", "ibm-plex-mono-latin-400-normal")
    )
    ui.add_head_html(f'{preload}<link rel="stylesheet" href="{CSS_URL}">')
    # Light / dark: the choice made with the header toggle (kept in this browser), else the system setting.
    # It runs in <head>, before the page is painted, so a dark page never flashes light.
    ui.add_head_html(THEME_JS)
    # Quasar creates its progress bar outside the NiceGUI layout on the first request.
    ui.add_head_html("""<script>
    document.addEventListener("DOMContentLoaded", () => {
      function labelProgress() {
        const bar = document.querySelector('.q-loading-bar');
        if (bar) {
          if (!bar.hasAttribute('aria-label')) bar.setAttribute('aria-label', 'Loading');
          observer.disconnect();
        }
      }
      const observer = new MutationObserver(labelProgress);
      observer.observe(document.body, {childList: true});
      labelProgress();
    });
    </script>""")


def icon(name: str) -> str:
    """Quasar icon name for a Lucide symbol, e.g. ui.icon(icon('play')) or ui.button(icon=icon('save'))."""
    return f"svguse:{SPRITE_URL}#{name}|0 0 24 24"


def svg(name: str, cls: str = "") -> str:
    """Inline <svg><use></svg> markup for Vue slot templates (decorative, aria-hidden)."""
    return (f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
            f'<use href="{SPRITE_URL}#{name}"></use></svg>')
