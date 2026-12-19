#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Offline checks of the static output served under a GitHub project path."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from build import BASE, OUTPUT, ROOT, VIEWS
from measurements import load_samples


class Document(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.ids = set()
        self.links = []
        self.bits = []
        self.headings = []
        self.samples = None
        self.in_samples = False
        self.canonical = ""
        self.feed((OUTPUT / page).read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if "id" in fields:
            key = fields["id"]
            assert key not in self.ids, (self.page, "duplicate ID", key)
            self.ids.add(key)
        if tag == "h2":
            self.headings.append(fields.get("id"))
        if "data-bit" in fields:
            self.bits.append(int(fields["data-bit"]))
        if fields.get("rel") == "canonical":
            self.canonical = fields["href"]
        if fields.get("id") == "samples":
            self.in_samples = True
        if tag == "img":
            assert "alt" in fields, (self.page, fields)
        for attr in ("href", "src"):
            if attr in fields:
                self.links.append(fields[attr])
        if fields.get("property") == "og:image":
            self.links.append(fields["content"])

    def handle_data(self, data):
        if self.in_samples:
            self.samples = json.loads(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_samples = False


def check():
    pages = {name: Document(name) for pair in VIEWS for name in pair}
    expected = load_samples(ROOT / "bench/simd-samples.csv")
    assert expected == load_samples(OUTPUT / "assets/simd-samples.csv")
    for name, doc in pages.items():
        assert doc.canonical == BASE + ("" if name == "index.html" else name)
        if name in VIEWS[0]:
            assert sorted(doc.bits) == list(range(64))
            assert doc.samples == expected
            assert {"containers", "benchmarks", "proofs", "start"} <= doc.ids
        else:
            assert doc.headings == ["containers", "invariant", "lanes", "measurements", "limits"]
        for target in doc.links:
            link = urlsplit(target)
            if link.scheme:
                assert link.scheme == "https", target
                if not target.startswith(BASE):
                    continue
                path = link.path.removeprefix(urlsplit(BASE).path) or "index.html"
            else:
                path = link.path or name
            resolved = (OUTPUT / path).resolve()
            assert resolved.is_relative_to(OUTPUT) and resolved.is_file(), (name, target)
            if link.fragment:
                assert link.fragment in pages[path].ids, (name, target)
    css = (OUTPUT / "assets/site.css").read_text(encoding="utf-8")
    for asset in re.findall(r"""url\(["']?([^)"']+)""", css):
        assert (OUTPUT / "assets" / asset).is_file(), asset
    print("Checked four pages, local links, translated anchors, visual assets and benchmark data.")


if __name__ == "__main__":
    check()
