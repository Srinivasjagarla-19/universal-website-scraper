from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


MAX_RAW_HTML_CHARS = 4000
TEXT_MIN_LENGTH_FOR_STATIC = 800


@dataclass
class SectionContent:
    headings: List[str]
    text: str
    links: List[Dict[str, Any]]
    images: List[Dict[str, Any]]
    lists: List[List[str]]
    tables: List[Any]


@dataclass
class Section:
    id: str
    type: str
    label: str
    sourceUrl: str
    content: SectionContent
    rawHtml: str
    truncated: bool


@dataclass
class Interactions:
    clicks: List[str]
    scrolls: int
    pages: List[str]


def scrape_url(url: str) -> Dict[str, Any]:
    errors: List[Dict[str, str]] = []
    interactions = Interactions(clicks=[], scrolls=0, pages=[])

    # 1) Static scraping first
    html, meta = _fetch_static(url, errors)

    use_playwright = False
    if html:
        sections = _extract_sections(html, url)
        large_text = sum(len(s.content.text) for s in sections)
        if not sections or large_text < TEXT_MIN_LENGTH_FOR_STATIC:
            use_playwright = True
    else:
        sections = []
        use_playwright = True

    # 2) JS rendering fallback via Playwright
    if use_playwright:
        try:
            rendered_html, interactions = _fetch_with_playwright(url)
            if rendered_html:
                html = rendered_html
                sections = _extract_sections(html, url)
        except Exception as exc:  # noqa: BLE001
            errors.append(
                {
                    "message": f"Playwright failure: {exc}",
                    "phase": "render",
                }
            )

    meta = meta or {}

    return {
        "meta": {
            "title": meta.get("title", ""),
            "description": meta.get("description", ""),
            "language": meta.get("language", ""),
            "canonical": meta.get("canonical"),
        },
        "sections": [asdict(s).update({"content": asdict(s.content)}) or asdict(s) for s in sections],
        "interactions": asdict(interactions),
        "errors": errors,
    }


def _fetch_static(url: str, errors: List[Dict[str, str]]):
    try:
        resp = requests.get(
            url,
            timeout=15,
            headers={
                "User-Agent": "UniversalScraperBot/1.0 (+https://example.com)",
            },
        )
        resp.raise_for_status()
        html = resp.text
        meta = _extract_meta(html, url)
        return html, meta
    except requests.RequestException as exc:
        errors.append({"message": f"Static fetch error: {exc}", "phase": "fetch"})
        return None, None


def _extract_meta(html: str, base_url: str) -> Dict[str, Any]:
    soup = BeautifulSoup(html, "lxml")
    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        title = og_title["content"].strip()

    description = ""
    desc_meta = soup.find("meta", attrs={"name": "description"})
    if desc_meta and desc_meta.get("content"):
        description = desc_meta["content"].strip()

    language = ""
    html_tag = soup.find("html")
    if html_tag and html_tag.get("lang"):
        language = html_tag["lang"].strip()

    canonical = None
    link_canon = soup.find("link", rel=lambda v: v and "canonical" in v)
    if link_canon and link_canon.get("href"):
        canonical = urljoin(base_url, link_canon["href"])

    return {
        "title": title or "",
        "description": description or "",
        "language": language or "",
        "canonical": canonical,
    }


def _extract_sections(html: str, base_url: str) -> List[Section]:
    soup = BeautifulSoup(html, "lxml")

    noisy_selectors = [
        '[id*="cookie"]',
        '[class*="cookie"]',
        '[id*="consent"]',
        '[class*="consent"]',
        '[id*="newsletter"]',
        '[class*="newsletter"]',
        '[class*="modal"]',
        '[role="dialog"]',
        '[aria-modal="true"]',
    ]
    for sel in noisy_selectors:
        for node in soup.select(sel):
            node.decompose()

    candidates = []
    for tag_name in ["header", "nav", "main", "section", "footer"]:
        candidates.extend(soup.find_all(tag_name))
    # Fallback: large body
    if not candidates and soup.body:
        candidates = [soup.body]

    sections: List[Section] = []
    for idx, el in enumerate(candidates, start=1):
        sec = _build_section(el, idx, base_url)
        if sec and sec.content.text.strip():
            sections.append(sec)

    # If still empty, try h1-h3 grouped blocks
    if not sections:
        headings = soup.find_all(["h1", "h2", "h3"])
        for idx, h in enumerate(headings, start=1):
            sec = _build_heading_section(h, idx, base_url)
            if sec and sec.content.text.strip():
                sections.append(sec)

    return sections


def _build_section(el, idx: int, base_url: str) -> Optional[Section]:
    sec_id = f"section-{idx}"
    sec_type = _infer_section_type(el)

    headings = [
        h.get_text(strip=True)
        for h in el.find_all(["h1", "h2", "h3"], recursive=True)
        if h.get_text(strip=True)
    ]

    full_text = " ".join(el.stripped_strings)

    if headings:
        label = headings[0]
    else:
        words = full_text.split()
        label = " ".join(words[:7]) if words else "Section"

    links = []
    for a in el.find_all("a", href=True):
        text = a.get_text(strip=True)
        href = urljoin(base_url, a["href"])
        links.append({"text": text, "href": href})

    images = []
    for img in el.find_all("img", src=True):
        alt = img.get("alt", "")
        src = urljoin(base_url, img["src"])
        images.append({"src": src, "alt": alt})

    lists: List[List[str]] = []
    for ul in el.find_all(["ul", "ol"]):
        items = [li.get_text(strip=True) for li in ul.find_all("li")]
        if items:
            lists.append(items)

    tables: List[Any] = []

    raw_html = str(el)
    truncated = False
    if len(raw_html) > MAX_RAW_HTML_CHARS:
        raw_html = raw_html[:MAX_RAW_HTML_CHARS]
        truncated = True

    content = SectionContent(
        headings=headings,
        text=full_text,
        links=links,
        images=images,
        lists=lists,
        tables=tables,
    )

    return Section(
        id=sec_id,
        type=sec_type,
        label=label,
        sourceUrl=base_url,
        content=content,
        rawHtml=raw_html,
        truncated=truncated,
    )


def _build_heading_section(h, idx: int, base_url: str) -> Optional[Section]:
    container = h.parent or h
    return _build_section(container, idx, base_url)


def _infer_section_type(el) -> str:
    tag = el.name or ""
    classes = " ".join(el.get("class", []))
    text = " ".join(el.stripped_strings).lower()

    if tag == "header":
        return "hero"
    if tag == "nav":
        return "nav"
    if tag == "footer":
        return "footer"
    if "pricing" in classes or "pricing" in text:
        return "pricing"
    if "faq" in classes or "faq" in text:
        return "faq"
    if any(word in classes for word in ["grid", "cards", "gallery"]):
        return "grid"
    if any(word in classes for word in ["list", "items"]):
        return "list"
    if tag == "main" or tag == "section":
        return "section"
    return "unknown"


def _fetch_with_playwright(url: str) -> tuple[Optional[str], Interactions]:
    interactions = Interactions(clicks=[], scrolls=0, pages=[url])
    html: Optional[str] = None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()

        try:
            page.goto(url, wait_until="networkidle", timeout=30000)
        except PlaywrightTimeoutError:
            page.goto(url, wait_until="load", timeout=30000)

        # Click flows: try common tab / load more patterns
        click_selectors = [
            '[role="tab"]',
            'button[role="tab"]',
            'button:has-text("Load more")',
            'button:has-text("Show more")',
            'a:has-text("Load more")',
            'a:has-text("Show more")',
        ]
        for selector in click_selectors:
            try:
                elements = page.query_selector_all(selector)
                if not elements:
                    continue
                # Click up to 3 matching elements
                for el in elements[:3]:
                    el.click()
                    interactions.clicks.append(selector)
                    page.wait_for_timeout(800)
            except Exception:
                continue

        # Infinite scroll: at least 3 scrolls
        scroll_steps = 3
        for i in range(scroll_steps):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(1000)
            interactions.scrolls += 1

        # Optional simple pagination: follow up to 2 "next" links
        try:
            for _ in range(2):
                next_link = page.query_selector('a[rel="next"], a:has-text("Next"), a:has-text("»")')
                if not next_link:
                    break
                href = next_link.get_attribute("href")
                if not href:
                    break
                new_url = urljoin(page.url, href)
                page.goto(new_url, wait_until="networkidle", timeout=20000)
                interactions.pages.append(new_url)
                page.wait_for_timeout(1000)
        except Exception:
            pass

        html = page.content()

        context.close()
        browser.close()

    return html, interactions
