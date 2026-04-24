#!/usr/bin/env python3
"""whatsapp-help-scrape: given a faq.whatsapp.com URL, fetch and extract the
clean article text so it can be used as reference (NOT reproduced verbatim)
when writing original help content for other brands.

Usage:
    python3 scrape.py https://faq.whatsapp.com/1150261202542208
    python3 scrape.py --search "install whatsapp iphone"

Output: JSON {url, title, headings, paragraphs, lists, source_last_checked}
Used as source material; you must write original prose, not paraphrase.
"""
import argparse, json, re, sys
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.parse import quote_plus
import datetime


class Extractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.in_title = False
        self.in_script_style = False
        self.text_buf = []
        self.headings = []
        self.paragraphs = []
        self.list_items = []
        self.current = None
        self.buffer = ""

    def handle_starttag(self, tag, attrs):
        if tag == "title": self.in_title = True
        if tag in ("script", "style", "noscript"): self.in_script_style = True
        if tag in ("h1", "h2", "h3", "h4", "p", "li"):
            self.current = tag
            self.buffer = ""

    def handle_endtag(self, tag):
        if tag == "title": self.in_title = False
        if tag in ("script", "style", "noscript"): self.in_script_style = False
        if tag == self.current:
            text = re.sub(r"\s+", " ", self.buffer).strip()
            if text:
                if tag.startswith("h"):
                    self.headings.append({"level": int(tag[1]), "text": text})
                elif tag == "p":
                    self.paragraphs.append(text)
                elif tag == "li":
                    self.list_items.append(text)
            self.current = None
            self.buffer = ""

    def handle_data(self, data):
        if self.in_script_style:
            return
        if self.in_title:
            self.title += data
        if self.current:
            self.buffer += data


def fetch(url: str) -> dict:
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 (help-content-sourcer)"})
    with urlopen(req, timeout=20) as r:
        html = r.read().decode("utf-8", errors="ignore")
    ex = Extractor()
    ex.feed(html)
    return {
        "url": url,
        "title": ex.title.strip(),
        "headings": ex.headings,
        "paragraphs": ex.paragraphs,
        "list_items": ex.list_items,
        "source_last_checked": datetime.date.today().isoformat(),
    }


def search(q: str) -> list:
    # Use DuckDuckGo HTML site-filter; returns candidate URLs on faq.whatsapp.com
    url = f"https://duckduckgo.com/html/?q={quote_plus('site:faq.whatsapp.com ' + q)}"
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(req, timeout=20) as r:
        html = r.read().decode("utf-8", errors="ignore")
    return list(dict.fromkeys(re.findall(r"https?://faq\.whatsapp\.com/\S+?(?=[\"'\s])", html)))[:10]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("url", nargs="?")
    p.add_argument("--search")
    p.add_argument("--pretty", action="store_true")
    args = p.parse_args()
    if args.search:
        hits = search(args.search)
        print(json.dumps(hits, indent=2 if args.pretty else None))
        return
    if not args.url:
        sys.exit("Provide a URL or --search QUERY")
    out = fetch(args.url)
    print(json.dumps(out, indent=2 if args.pretty else None))


if __name__ == "__main__":
    main()
