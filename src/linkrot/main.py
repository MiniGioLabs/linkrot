import asyncio
import re
from urllib.parse import urlparse

import aiohttp
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

app = FastAPI(title="LinkRot", version="0.1.0")

templates = Jinja2Templates(directory="templates")

URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)

STATUS_LABELS = {
    200: "OK",
    201: "Created",
    301: "Moved Permanently",
    302: "Found",
    303: "See Other",
    307: "Temporary Redirect",
    308: "Permanent Redirect",
    400: "Bad Request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not Found",
    405: "Method Not Allowed",
    408: "Request Timeout",
    410: "Gone",
    429: "Too Many Requests",
    500: "Internal Server Error",
    502: "Bad Gateway",
    503: "Service Unavailable",
    504: "Gateway Timeout",
}


def status_class(code: int | None) -> str:
    if code is None:
        return "dead"
    if 200 <= code < 300:
        return "alive"
    if 300 <= code < 400:
        return "redirect"
    if code == 429:
        return "warn"
    return "dead"


def status_icon(cls: str) -> str:
    return {"alive": "●", "redirect": "↗", "dead": "✕", "warn": "⚠"}.get(cls, "?")


async def check_url(session: aiohttp.ClientSession, url: str) -> dict:
    try:
        async with session.get(
            url,
            timeout=aiohttp.ClientTimeout(total=10),
            allow_redirects=False,
            headers={"User-Agent": "LinkRot/1.0 (+https://github.com/MiniGioLabs/linkrot)"},
        ) as resp:
            return {
                "url": url,
                "status": resp.status,
                "cls": status_class(resp.status),
                "label": STATUS_LABELS.get(resp.status, f"HTTP {resp.status}"),
                "final_url": str(resp.url) if resp.status in (301, 302, 303, 307, 308) else None,
            }
    except asyncio.TimeoutError:
        return {"url": url, "status": None, "cls": "dead", "label": "Timeout", "final_url": None}
    except aiohttp.ClientError as e:
        return {"url": url, "status": None, "cls": "dead", "label": str(e)[:80], "final_url": None}
    except Exception as e:
        return {"url": url, "status": None, "cls": "dead", "label": str(e)[:80], "final_url": None}


def extract_urls(text: str) -> list[str]:
    seen = set()
    urls = []
    for match in URL_RE.finditer(text):
        u = match.group(0).rstrip(".,;:)!]")
        if u not in seen:
            seen.add(u)
            urls.append(u)
    return urls


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.post("/check", response_class=HTMLResponse)
async def check(request: Request, urls_text: str = Form(default="")):
    urls = extract_urls(urls_text)
    if not urls:
        return HTMLResponse(
            '<div id="results" class="mt-6 text-center text-gray-500 text-sm">No URLs found. Paste some links above.</div>'
        )

    conn = aiohttp.TCPConnector(limit=10)
    async with aiohttp.ClientSession(connector=conn) as session:
        tasks = [check_url(session, u) for u in urls]
        results = await asyncio.gather(*tasks)

    alive = sum(1 for r in results if r["cls"] == "alive")
    dead = sum(1 for r in results if r["cls"] == "dead")
    redirects = sum(1 for r in results if r["cls"] == "redirect")
    warns = sum(1 for r in results if r["cls"] == "warn")
    dead_urls = "\n".join(r["url"] for r in results if r["cls"] == "dead")

    return templates.TemplateResponse(
        request,
        "results.html",
        {
            "results": results,
            "total": len(results),
            "alive": alive,
            "dead": dead,
            "redirects": redirects,
            "warns": warns,
            "dead_urls": dead_urls,
        },
    )
