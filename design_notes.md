# Design Notes

This document captures the main implementation decisions for the Universal Website Scraper (MVP) + JSON Viewer.

## Static vs JS Fallback Strategy

1. **Static attempt first**  
   - Use `requests` to fetch the raw HTML.  
   - Parse with `BeautifulSoup` + `lxml` parser.  
   - Extract meta information (title, description, language, canonical).  
   - Group content into sections using semantic landmarks.

2. **Heuristic to trigger JS fallback**  
   JS rendering via Playwright is more expensive, so it is only used when static scraping appears insufficient:

   - If static fetch fails (network error, timeout, non-2xx), we mark an error and immediately fall back to Playwright.  
   - If static fetch succeeds but the **combined text length** across all sections is below a threshold (`TEXT_MIN_LENGTH_FOR_STATIC`, currently 800 characters), we assume the main content is likely rendered via JavaScript and fall back to Playwright.

3. **Result selection**  
   - When Playwright succeeds, its rendered HTML is used for section extraction.  
   - Static meta information (if any) is reused when available; otherwise meta is re-derived from the rendered HTML.

## Playwright Wait Strategy

- Browser: `chromium` in **headless** mode via `playwright.sync_api`.  
- Initial navigation: `page.goto(url, wait_until="networkidle", timeout=30000)`; on timeout we fall back to `wait_until="load"` with a similar timeout.  
- After each interaction (click / scroll / pagination), the page waits for a short fixed period using `page.wait_for_timeout(800-1000ms)` to allow content to settle.  
- Overall wait times are intentionally conservative for an MVP while still avoiding long stalls.

Known constraints:

- If a site never becomes idle (e.g. long-polling), the fallback to `wait_until="load"` prevents indefinite hangs.  
- Non-deterministic or very slow SPAs may still produce partial content; this is surfaced via `errors` when possible.

## Click & Scroll Strategy

### Click Flows

To expand content beyond the initial viewport, the Playwright layer attempts a set of generic selectors:

- Tabs: `[role="tab"]`, `button[role="tab"]`.  
- Load more / show more buttons:  
  - `button:has-text("Load more")`, `button:has-text("Show more")`  
  - `a:has-text("Load more")`, `a:has-text("Show more")`

For each selector:

- Up to **3 matching elements** are clicked.  
- After each click, we wait ~800ms for DOM updates.  
- Each attempted selector is recorded in `interactions.clicks` as a string (selector).

These heuristics are intentionally generic and safe; they avoid form submissions and destructive actions.

### Infinite Scroll

To handle infinite scroll, the page performs **3 scroll steps**:

- `window.scrollTo(0, document.body.scrollHeight)` repeated 3 times.  
- After each scroll, wait ~1s to allow content to load.  
- `interactions.scrolls` records the number of completed scrolls.

### Pagination Links

A simple pagination heuristic is used in addition to infinite scroll:

- Up to **2 "next" pages** are followed by querying  
  `a[rel="next"], a:has-text("Next"), a:has-text("")`.  
- Each navigated page URL is resolved to an absolute URL using `urljoin` and recorded in `interactions.pages`.

The sections in the MVP are extracted from the final page content; future versions could aggregate sections across pages.

## Section Grouping Logic

Section extraction is intentionally simple and deterministic:

1. **Primary candidates**  
   All elements with tags: `header`, `nav`, `main`, `section`, `footer` are collected as candidate roots.  
   If none are found but a `<body>` exists, the entire `body` is used as a single candidate.

2. **Section construction**  
   For each candidate element:

   - **ID**: `section-{index}` (1-based).  
   - **Type**: inferred via `_infer_section_type` based on tag name, CSS classes, and text (e.g. `hero`, `nav`, `footer`, `pricing`, `faq`, `grid`, `list`, `section`, `unknown`).  
   - **Headings**: all descendant `h1`, `h2`, `h3` text values.  
   - **Label**:  
     - First heading if available.  
     - Otherwise, first 5–7 words of the section text (fallback to `"Section"` if empty).  
   - **Text**: concatenation of all `stripped_strings` under the element.  
   - **Links**: all `a` tags with `href`, converted to absolute URLs via `urljoin`.  
   - **Images**: all `img` tags with `src`, converted to absolute URLs; `alt` text preserved.  
   - **Lists**: each `ul` / `ol` becomes an array of item strings.  
   - **Tables**: left as an empty array in this MVP.

3. **Heading-based fallback**  
   If landmark-based grouping yields no sections with meaningful text, all `h1`–`h3` elements are used as seeds; each heading parent element is turned into a section.

4. **Noise filtering**  
   - Sections with no non-empty `text` are discarded.  
   - Trivial or boilerplate nodes (e.g. empty navigations) are naturally filtered by this rule.

## Noise Filtering & Truncation

### Noise Filtering

- Sections without any meaningful `text` are not included.  
- Because landmarks often include boilerplate, this filter keeps the JSON lightweight while still returning enough context.  
- Navigation and footer sections that do contain text remain, as they may be useful for analysis.

### HTML Truncation

- Each section stores its raw HTML fragment as a string.  
- To avoid excessively large payloads, raw HTML is truncated at `MAX_RAW_HTML_CHARS` (currently 4000 characters).  
- If truncation occurs, the `truncated` flag is set to `true`; otherwise it is `false`.

## Error Handling

Errors are collected in an array of objects with the shape:

```json
{ "message": "string", "phase": "fetch | render | parse | interaction" }
```

Examples:

- Static fetch network issues: `phase = "fetch"`.
- Playwright navigation or timeout issues: `phase = "render"`.
- Section extraction / parsing problems: `phase = "parse"`.
- Future complex interaction problems: `phase = "interaction"`.

The server never crashes; when a failure occurs, the error is logged into the response and, if necessary, a minimal fallback section is created so `sections` is never empty.
