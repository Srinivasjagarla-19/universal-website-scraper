import json
from datetime import datetime, timezone
from urllib.parse import urlparse

from flask import Flask, jsonify, render_template, request

from scraper import scrape_url


def create_app() -> Flask:
    app = Flask(__name__)

    @app.route("/healthz", methods=["GET"])
    def healthz():
        return jsonify({"status": "ok"})

    @app.route("/", methods=["GET"])
    def index():
        return render_template("index.html")

    @app.route("/scrape", methods=["POST"])
    def scrape():
        try:
            payload = request.get_json(silent=True) or {}
        except Exception:
            return (
                jsonify(
                    {
                        "result": {
                            "url": None,
                            "scrapedAt": datetime.now(timezone.utc).isoformat(),
                            "meta": {
                                "title": "",
                                "description": "",
                                "language": "",
                                "canonical": None,
                            },
                            "sections": [],
                            "interactions": {
                                "clicks": [],
                                "scrolls": 0,
                                "pages": [],
                            },
                            "errors": [
                                {
                                    "message": "Invalid JSON body",
                                    "phase": "fetch",
                                }
                            ],
                        }
                    }
                ),
                400,
            )

        url = payload.get("url")
        if not isinstance(url, str) or not url.strip():
            return _validation_error("Missing or invalid 'url' field")

        url = url.strip()
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return _validation_error("Only http:// and https:// URLs are allowed")

        result = scrape_url(url)

        response_obj = {
            "result": {
                "url": url,
                "scrapedAt": datetime.now(timezone.utc).isoformat(),
                "meta": {
                    "title": result.get("meta", {}).get("title", ""),
                    "description": result.get("meta", {}).get("description", ""),
                    "language": result.get("meta", {}).get("language", ""),
                    "canonical": result.get("meta", {}).get("canonical"),
                },
                "sections": result.get("sections") or [],
                "interactions": {
                    "clicks": result.get("interactions", {}).get("clicks", []),
                    "scrolls": result.get("interactions", {}).get("scrolls", 0),
                    "pages": result.get("interactions", {}).get("pages", []),
                },
                "errors": result.get("errors", []),
            }
        }

        if not response_obj["result"]["sections"]:
            response_obj["result"]["sections"] = [
                {
                    "id": "fallback-section",
                    "type": "unknown",
                    "label": "No content extracted",
                    "sourceUrl": url,
                    "content": {
                        "headings": [],
                        "text": "No meaningful content could be extracted from this page.",
                        "links": [],
                        "images": [],
                        "lists": [],
                        "tables": [],
                    },
                    "rawHtml": "",
                    "truncated": False,
                }
            ]

        return jsonify(response_obj)

    return app


def _validation_error(message: str):
    now = datetime.now(timezone.utc).isoformat()
    body = {
        "result": {
            "url": None,
            "scrapedAt": now,
            "meta": {
                "title": "",
                "description": "",
                "language": "",
                "canonical": None,
            },
            "sections": [],
            "interactions": {"clicks": [], "scrolls": 0, "pages": []},
            "errors": [{"message": message, "phase": "fetch"}],
        }
    }
    return jsonify(body), 400


if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=8000, debug=False)
