"""Live Financial Web Search (Tavily / Exa / DuckDuckGo ddgs / Google News RSS fallback) & SEC Filing Deep Reader."""
from __future__ import annotations

import re
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Any

import httpx
from bs4 import BeautifulSoup

from ..storage import get_setting
from .market_data import _cache_get, _cache_set


def _search_tavily(query: str, api_key: str, topic: str = "news", max_results: int = 6) -> dict[str, Any] | None:
    try:
        resp = httpx.post(
            "https://api.tavily.com/search",
            json={
                "api_key": api_key,
                "query": query,
                "topic": "news" if topic == "news" else "general",
                "search_depth": "advanced",
                "max_results": max_results,
                "include_answer": True,
            },
            timeout=15.0,
        )
        resp.raise_for_status()
        data = resp.json()
        results = [
            {
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "snippet": str(r.get("content", ""))[:420],
                "source": urllib.parse.urlparse(r.get("url", "")).netloc.replace("www.", ""),
                "published_at": r.get("published_date", ""),
            }
            for r in (data.get("results") or [])[:max_results]
        ]
        if results:
            return {
                "engine": "Tavily AI Search",
                "query": query,
                "answer": data.get("answer") or "",
                "results": results,
            }
    except Exception:
        return None
    return None


def _search_exa(query: str, api_key: str, max_results: int = 6) -> dict[str, Any] | None:
    try:
        resp = httpx.post(
            "https://api.exa.ai/search",
            headers={"x-api-key": api_key, "Content-Type": "application/json"},
            json={
                "query": query,
                "type": "auto",
                "numResults": max_results,
                "contents": {"highlights": {"numSentences": 3}},
            },
            timeout=15.0,
        )
        resp.raise_for_status()
        data = resp.json()
        results = []
        for r in (data.get("results") or [])[:max_results]:
            hl = " ".join(r.get("highlights") or [])
            results.append(
                {
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "snippet": hl[:420],
                    "source": urllib.parse.urlparse(r.get("url", "")).netloc.replace("www.", ""),
                    "published_at": str(r.get("publishedDate", ""))[:10],
                }
            )
        if results:
            return {"engine": "Exa Neural Search", "query": query, "answer": "", "results": results}
    except Exception:
        return None
    return None


def _search_ddgs(query: str, topic: str = "news", max_results: int = 6) -> dict[str, Any] | None:
    try:
        from ddgs import DDGS

        with DDGS() as ddgs:
            if topic == "news":
                raw = list(ddgs.news(query, max_results=max_results))
            else:
                raw = list(ddgs.text(query, max_results=max_results))
            if not raw and topic == "news":
                raw = list(ddgs.text(query, max_results=max_results))

        results = []
        for r in raw[:max_results]:
            url = r.get("url") or r.get("href") or ""
            results.append(
                {
                    "title": r.get("title", ""),
                    "url": url,
                    "snippet": str(r.get("body") or r.get("snippet") or "")[:420],
                    "source": r.get("source") or urllib.parse.urlparse(url).netloc.replace("www.", ""),
                    "published_at": str(r.get("date", ""))[:16],
                }
            )
        if results:
            return {"engine": "DuckDuckGo (ddgs)", "query": query, "answer": "", "results": results}
    except Exception:
        return None
    return None


def _search_google_news_rss(query: str, max_results: int = 6) -> dict[str, Any]:
    """Zero-key resilient Google News RSS fallback for breaking finance & earnings catalysts."""
    try:
        q_enc = urllib.parse.quote(query)
        url = f"https://news.google.com/rss/search?q={q_enc}&hl=en-US&gl=US&ceid=US:en"
        resp = httpx.get(url, timeout=10.0, follow_redirects=True)
        resp.raise_for_status()
        root = ET.fromstring(resp.text)
        items = root.findall(".//item")[:max_results]
        results = []
        for it in items:
            title = (it.findtext("title") or "").strip()
            link = (it.findtext("link") or "").strip()
            pub = (it.findtext("pubDate") or "").strip()
            src_el = it.find("source")
            src = src_el.text.strip() if (src_el is not None and src_el.text) else "Google News"
            desc_html = it.findtext("description") or ""
            snippet = BeautifulSoup(desc_html, "html.parser").get_text(" ", strip=True)[:320]
            results.append(
                {
                    "title": title,
                    "url": link,
                    "snippet": snippet or title,
                    "source": src,
                    "published_at": pub[:22],
                }
            )
        return {"engine": "Google News RSS", "query": query, "answer": "", "results": results}
    except Exception as exc:
        return {"engine": "none", "query": query, "answer": "", "results": [], "error": str(exc)}


def web_search_finance(query: str, topic: str = "news", max_results: int = 6) -> dict[str, Any]:
    """
    Real-time financial web & news search with automatic priority fallback:
    1. Tavily (if key configured) -> 2. Exa (if key configured) -> 3. DuckDuckGo ddgs (free default) -> 4. Google News RSS
    """
    clean_q = query.strip()
    cache_key = f"websearch:{topic}:{clean_q.lower()}:{max_results}"
    cached = _cache_get(cache_key, ttl=300.0)
    if cached is not None:
        return cached

    keys = get_setting("data_keys", {}) or {}
    tavily_key = str(keys.get("tavily_api_key") or "").strip()
    exa_key = str(keys.get("exa_api_key") or "").strip()

    out = None
    if tavily_key:
        out = _search_tavily(clean_q, tavily_key, topic=topic, max_results=max_results)
    if out is None and exa_key:
        out = _search_exa(clean_q, exa_key, max_results=max_results)
    if out is None:
        out = _search_ddgs(clean_q, topic=topic, max_results=max_results)
    if out is None or not out.get("results"):
        out = _search_google_news_rss(clean_q, max_results=max_results)

    return _cache_set(cache_key, out)


def fetch_webpage_content(url: str, max_chars: int = 5000) -> dict[str, Any]:
    """Fetch and extract clean readable article/transcript text from a URL (lightweight Dexter browser tool)."""
    clean_url = url.strip()
    if not clean_url.startswith(("http://", "https://")):
        return {"ok": False, "url": clean_url, "error": "URL 必须以 http:// 或 https:// 开头"}

    cache_key = f"webpage:{clean_url}:{max_chars}"
    cached = _cache_get(cache_key, ttl=900.0)
    if cached is not None:
        return cached

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
        }
        resp = httpx.get(clean_url, headers=headers, timeout=14.0, follow_redirects=True)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        title = (soup.title.string.strip() if soup.title and soup.title.string else "")[:180]

        for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript", "svg", "form", "iframe"]):
            tag.decompose()

        main_el = soup.find("article") or soup.find("main") or soup.body or soup
        lines = [ln.strip() for ln in main_el.get_text("\n").splitlines() if len(ln.strip()) >= 25]
        text = "\n\n".join(lines)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()

        if not text:
            return {"ok": False, "url": clean_url, "title": title, "error": "页面需要 JS 登录或未提取到正文"}

        out = {
            "ok": True,
            "url": clean_url,
            "title": title,
            "chars_extracted": len(text),
            "content": text[:max_chars],
        }
        return _cache_set(cache_key, out)
    except Exception as exc:
        return {"ok": False, "url": clean_url, "error": str(exc)[:260]}


def read_sec_filing_content(
    symbol: str,
    form: str = "10-K",
    query: str = "",
    max_chars: int = 4500,
) -> dict[str, Any]:
    """
    Deeply read verbatim text excerpts from a company's latest official SEC 10-K, 10-Q, or 8-K filing via edgartools.
    Supports keyword-focused passage extraction so the LLM reads real risk factors, MD&A, or 8-K earnings releases.
    """
    sym = symbol.upper().strip()
    frm = form.upper().strip()
    if frm not in ("10-K", "10-Q", "8-K"):
        frm = "10-K"

    cache_key = f"sec_read:{sym}:{frm}:{query.lower().strip()}"
    cached = _cache_get(cache_key, ttl=900.0)
    if cached is not None:
        return cached

    try:
        from edgar import Company, set_identity

        keys = get_setting("data_keys", {}) or {}
        identity = keys.get("edgar_identity") or "CrazyBearQuant research@crazybear.local"
        set_identity(identity)

        company = Company(sym)
        filings = company.get_filings(form=frm)
        if not filings or len(filings) == 0:
            return {"ok": False, "symbol": sym, "form": frm, "error": f"未找到 {sym} 的最新 {frm} 文件"}

        latest = filings.latest(1)
        acc = str(getattr(latest, "accession_no", "") or getattr(latest, "accession_number", ""))
        fdate = str(getattr(latest, "filing_date", ""))
        url = str(getattr(latest, "filing_url", "") or getattr(latest, "homepage_url", ""))

        # Extract clean markdown or text via edgartools
        raw_text = ""
        try:
            obj = latest.obj()
            # For 10-K / 10-Q try structured sections first when no custom query
            if frm in ("10-K", "10-Q") and not query.strip():
                parts = []
                for attr_name, label in (
                    ("management_discussion", "MD&A 管理层讨论与分析"),
                    ("risk_factors", "Item 1A 风险因素"),
                    ("business", "Item 1 核心业务"),
                ):
                    sec_val = getattr(obj, attr_name, None)
                    if sec_val:
                        s_txt = str(sec_val).strip()
                        if len(s_txt) > 120:
                            parts.append(f"=== {label} ===\n{s_txt[:1800]}")
                raw_text = "\n\n".join(parts)
        except Exception:
            raw_text = ""

        if not raw_text:
            try:
                raw_text = str(latest.markdown() or "")
            except Exception:
                try:
                    raw_text = str(latest.text() or "")
                except Exception:
                    raw_text = ""

        raw_text = re.sub(r"\n{3,}", "\n\n", raw_text).strip()
        if not raw_text:
            return {"ok": False, "symbol": sym, "form": frm, "error": "SEC 正文文本提取为空", "url": url}

        # Keyword-targeted passage extraction when query is supplied
        excerpt = ""
        if query.strip():
            kws = [w.lower() for w in re.split(r"[\s,，/]+", query.strip()) if len(w) >= 2]
            paragraphs = [p.strip() for p in re.split(r"\n\n+", raw_text) if len(p.strip()) >= 40]
            scored: list[tuple[int, str]] = []
            for p in paragraphs:
                pl = p.lower()
                hits = sum(1 for kw in kws if kw in pl)
                if hits > 0:
                    scored.append((hits, p))
            scored.sort(key=lambda x: x[0], reverse=True)
            chosen = []
            total_len = 0
            for _, p in scored[:12]:
                if total_len + len(p) > max_chars:
                    chosen.append(p[: max(max_chars - total_len, 200)])
                    break
                chosen.append(p)
                total_len += len(p)
            excerpt = "\n\n---\n\n".join(chosen) if chosen else raw_text[:max_chars]
        else:
            excerpt = raw_text[:max_chars]

        out = {
            "ok": True,
            "symbol": sym,
            "form": frm,
            "filing_date": fdate,
            "accession_no": acc,
            "url": url,
            "citation": f"SEC {frm} ({fdate}) #{acc[-10:] if acc else 'EDGAR'}",
            "query": query,
            "excerpt": excerpt,
        }
        return _cache_set(cache_key, out)
    except Exception as exc:
        return {"ok": False, "symbol": sym, "form": frm, "error": str(exc)[:300]}
