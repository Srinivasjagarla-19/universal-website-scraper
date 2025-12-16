# Universal Website Scraper (MVP) + JSON Viewer

A small production-oriented Flask application that scrapes arbitrary public web pages and returns a structured JSON representation of their content. It uses static HTML scraping first and falls back to a JavaScript-rendered view via Playwright when needed. The bundled UI lets you trigger a scrape, inspect sections, and download the JSON result.

## Features

- **Health check**: `GET /healthz` returns `{ "status": "ok" }`.
- **Scraping API**: `POST /scrape` with `{ "url": "https://example.com" }`.
- **Static scraping first** using `requests` + `BeautifulSoup4` + `lxml`.
- **JS rendering fallback** via Playwright (Chromium, headless) with basic click and scroll interactions.
- **Structured sections** with meta data, links, images, lists, and truncated raw HTML.
- **Clean UI** using Flask + Jinja2 + Bootstrap 5 + custom CSS.

The `/scrape` endpoint always responds using the schema specified in the project brief.

## Tested URLs

The scraper was tested using the following URLs:

1. https://en.wikipedia.org/wiki/Artificial_intelligence  
   - Static HTML page
   - Validates static scraping and section parsing
<img width="1919" height="1140" alt="image" src="https://github.com/user-attachments/assets/446744a9-6426-4e73-b2e6-fccb48d38c73" />

2. https://vercel.com  
   - JavaScript-rendered marketing website
   - Validates Playwright fallback and tab interactions
<img width="1919" height="1136" alt="image" src="https://github.com/user-attachments/assets/fb65bad4-85ff-485a-8b4f-8877645bcf27" />

3. https://news.ycombinator.com  
   - Paginated content
   - Validates pagination depth ≥ 3
<img width="1919" height="1136" alt="image" src="https://github.com/user-attachments/assets/e859e477-99da-4b1a-94e6-153f3396ef77" />


## Setup & Run Instructions

### 1. Clone / open the project

Open this folder (`universal_website_scraper`) in your IDE or terminal.

### 2. Run via `run.sh` (recommended)

On macOS / Linux:

```bash
chmod +x run.sh
./run.sh
```

`run.sh` will:

1. Create a Python virtual environment named `venv` if it does not already exist.
2. Activate the virtual environment.
3. Upgrade `pip` and install dependencies from `requirements.txt`.
4. Start the Flask development server on `http://localhost:8000`.

### 3. Manual setup (alternative)

If you prefer to run things manually:

```bash
python3 -m venv venv
source venv/bin/activate  
pip install --upgrade pip
pip install -r requirements.txt

export FLASK_APP=app.py
export FLASK_RUN_PORT=8000
flask run
```

On Windows PowerShell, the corresponding environment-variable commands are:

```powershell
$env:FLASK_APP = "app.py"
$env:FLASK_RUN_PORT = "8000"
flask run
```

Once running, open:

- UI: <http://localhost:8000>
- Health: <http://localhost:8000/healthz>

### 4. Playwright browser installation

The Python package `playwright` needs browsers to be installed once per environment:

```bash
playwright install chromium
```

Run this *after* installing Python dependencies and *inside* the virtual environment. Without this step, JS rendering will fail and errors will be reported in the response under `result.errors`.

## API Overview

### `GET /healthz`

Simple health probe.

Response:

```json
{ "status": "ok" }
```

### `POST /scrape`

Request body:

```json
{ "url": "https://example.com" }
```

Validation rules:

- Only `http://` and `https://` URLs are accepted.
- Any other scheme (e.g. `file://`) is rejected with a structured error.

Response schema (always):

```json
{
  "result": {
    "url": "https://example.com",
    "scrapedAt": "2025-01-01T12:00:00Z",
    "meta": {
      "title": "string",
      "description": "string",
      "language": "string",
      "canonical": "string or null"
    },
    "sections": [
      {
        "id": "string",
        "type": "hero | section | nav | footer | list | grid | faq | pricing | unknown",
        "label": "string",
        "sourceUrl": "absolute URL",
        "content": {
          "headings": ["string"],
          "text": "string",
          "links": [{ "text": "string", "href": "absolute URL" }],
          "images": [{ "src": "absolute URL", "alt": "string" }],
          "lists": [["item1", "item2"]],
          "tables": []
        },
        "rawHtml": "truncated HTML string",
        "truncated": true
      }
    ],
    "interactions": {
      "clicks": ["CSS selector or description"],
      "scrolls": 0,
      "pages": ["absolute URL"]
    },
    "errors": [
      { "message": "string", "phase": "fetch | render | parse | interaction" }
    ]
  }
}
```

If no meaningful sections can be extracted, a single fallback section is returned with a generic message so that `sections` is never empty.

## Test URLs

You can use these to exercise various code paths:

1. **Static-heavy marketing page**  
   `https://example.com`  
   - Very simple static HTML.  
   - Good for validating base meta extraction and section grouping.

2. **JS-heavy documentation site**  
   `https://playwright.dev/`  
   - Content relies heavily on client-side rendering.  
   - Should trigger JS-rendering fallback and interactions (tabs, scrolling).

3. **Blog article**  
   `https://blog.python.org/`  
   - Mixed static content with lists, links and headings.  
   - Shows section grouping and list extraction.

> Note: Some sites may block automated scraping or require additional headers; in such cases you will see descriptive errors in `result.errors`.

## Known Limitations

- **No authentication flows**: Only public pages without login are supported.
- **Limited JavaScript interaction**: The Playwright layer performs basic tab/load-more clicks and scrolling but does not handle complex multi-step flows or captchas.
- **Heuristic section grouping**: Sections are inferred from landmarks and headings and may not perfectly match the site visual layout.
- **No table parsing**: Table structures are detected but not deeply parsed; `tables` is left empty in this MVP.
- **Performance**: JS rendering is slower and more resource intensive; for high-throughput workloads you would want queueing, caching, and concurrency controls.

## Project Structure

- `app.py`  Flask app, routes, JSON schema handling.
- `scraper.py`  Static scraping + Playwright fallback and interaction logic.
- `templates/`  
  - `layout.html`  Base template.  
  - `index.html`  Main UI.
- `static/css/styles.css`  Color palette, layout, animations.
- `static/js/app.js`  Minimal client-side logic for calling `/scrape` and rendering results.
- `run.sh`  Helper script to bootstrap venv and run the dev server.
- `requirements.txt`  Python dependencies.
- `design_notes.md`  Implementation details and strategies.
- `capabilities.json`  Machine-readable capability flags.
