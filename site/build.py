#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Build two static pages per language. Requires only the Python standard library."""

import json
from pathlib import Path
import re
import shutil
from string import Template
from tempfile import TemporaryDirectory

from measurements import load_samples

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
OUTPUT = ROOT / "build" / "site"
REPO = "https://github.com/OnlyMyRailgun/rattle-roaringbitmap"
BASE = "https://onlymyrailgun.github.io/rattle-roaringbitmap/"
# The published performance measurements and essay refer to v0.2.0.
RELEASE = "v0.3.0"
VIEWS = (("index.html", "zh.html"), ("article.html", "article.zh.html"))


def read(file):
    return (SITE / file).read_text(encoding="utf-8")


def text(file, chinese, **fields):
    """Select [[English||中文]] pairs, then substitute named page fields."""
    raw = re.sub(r'\[\[(.*?)\|\|(.*?)\]\]', lambda m: m[1 + chinese], read(file))
    if "[[" in raw:
        raise ValueError(f"Unclosed translation in {file}")
    return Template(raw).substitute(fields)


def icons():
    paths = {
        "globe": '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
        "arrow": '<path d="M12 4v16m-7-7 7 7 7-7"/>',
        "next": '<path d="M3 12h17m-7-7 7 7-7 7"/>',
        "back": '<path d="M21 12H4m7-7-7 7 7 7"/>',
        "external": '<path d="M6 18 18 6M6 6h12v12"/>',
        "menu": '<path d="M3 7h18M3 17h18"/>',
        "chip": '<rect x="5" y="5" width="14" height="14" rx="2"/><path d="M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3M9 9h6v6H9Z"/>',
        "book": '<path d="M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14"/>',
        "download": '<path d="M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5"/>',
        "shuffle": '<path d="M3 6h2c6 0 8 12 14 12h2m-3-3 3 3-3 3M3 18h2c2 0 3-1 4-2.5M15 8Q17 6 19 6h2m-3-3 3 3-3 3"/>',
        "check": '<path d="M5 12l5 5L20 6"/>',
        "copy": '<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 5V4a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1v11a1 1 0 0 0 1 1h1"/>',
        "github": '<path fill="currentColor" stroke="none" d="M12 .8a11.5 11.5 0 0 0-3.64 22.41c.58.1.79-.25.79-.55v-2.14c-3.21.7-3.88-1.36-3.88-1.36-.53-1.33-1.28-1.68-1.28-1.68-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.18 1.77 1.18 1.03 1.76 2.7 1.25 3.35.96.1-.75.4-1.26.73-1.55-2.56-.3-5.25-1.28-5.25-5.7 0-1.26.45-2.29 1.18-3.09-.12-.29-.51-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.76 0c2.2-1.49 3.17-1.18 3.17-1.18.62 1.59.23 2.76.11 3.05.74.8 1.18 1.83 1.18 3.09 0 4.43-2.7 5.4-5.27 5.69.42.36.78 1.06.78 2.14v3.16c0 .3.21.66.8.55A11.5 11.5 0 0 0 12 .8Z"/>',
    }
    return {key: '<svg class="icon" aria-hidden="true" viewBox="0 0 24 24">' + path + '</svg>'
            for key, path in paths.items()}


def board():
    # Project in back-to-front order. Moving the top face leaves the sides attached.
    tiles = []
    for row in range(8):
        for col in range(8):
            x, y = 300 + 31 * (col - row), 75 + 16 * (row + col)
            tiles.append(f'''<g transform="translate({x} {y})">
<g clip-path="url(#cell)"><g class="block" data-bit="{8 * row + col}">
<g class="sides"><path d="M-28 0v56L0 70V14Z"/><path d="M0 14v56L28 56V0Z"/></g>
<g class="face"><use href="#tile"/><use href="#tile" fill="url(#shine)" class="glint"/>
<circle r="2.3"/></g></g></g></g>''')
    return Template(read('board.svg')).substitute(tiles=''.join(tiles))


def comparison(chinese, data):
    """A static, accessible table for article readers and non-scripted browsers."""
    label = ("Median time per set operation (µs)", "每次集合运算耗时中位数（微秒）")[chinese]
    headers = ("Workload", "操作")[chinese], "Rattle", "Rust", "C"
    rows = []
    for key, dataset in (("sparse", ("Sparse", "稀疏")[chinese]), ("census", "Census")):
        for op, name in [("union", "并集"), ("intersection", "交集"), ("difference", "差集")]:
            title = dataset + " · " + (name if chinese else op)
            values = data[key][op]
            cells = "".join(f"<td>{values[k]:.3f}</td>" for k in ("rattle", "roaring-rs", "croaring"))
            rows.append(f'<tr><th scope="row">{title}</th>{cells}</tr>')
    head = "".join(f'<th scope="col">{h}</th>' for h in headers)
    return (f'<div class="table-wrap"><table><caption>{label}</caption><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def page(chinese, story, data):
    home, essay = [pair[chinese] for pair in VIEWS]
    names = VIEWS[story]
    essay_title = ('Can verified code beat Rust?', '经过形式化验证的代码，能跑赢 Rust 吗？')[chinese]
    title = essay_title if story else ('Roaring bitmaps in Rattle', '用 Rattle 构建 Roaring 位图')[chinese]
    summary = ('Explore 32-bit Roaring bitmaps, AnTT proofs and AVX2 benchmarks against Rust and C.',
               '交互体验 32 位 Roaring 位图，了解 AnTT 证明与 Rattle、Rust、C 的 AVX2 性能实测。')[chinese]
    if story:
        summary = ('Why the outcome of a set difference benchmark depends on the distribution of integers.',
                   '为什么整数的分布会改变集合运算的性能排名和证明范围？')[chinese]
    source_version = 'v0.2.0' if story else RELEASE
    common = dict(icons(), repo=REPO, code=REPO+'/blob/'+source_version, release=RELEASE, essay=essay, home=home,
                  essay_title=essay_title, comparison=comparison(chinese, data))
    if story:
        body = read(('essay.en.html', 'essay.zh.html')[chinese])
        body = body.replace("<!-- comparison -->", common["comparison"])
        toc = ''.join(f'<a href="#{anchor}">{name}</a>'
                      for anchor, name in re.findall(r'<h2 id="([^"]+)">([^<]+)</h2>', body))
        content = text('story.html', chinese, body=body, toc=toc, **common)
    else:
        bars = ''
        diff = data["sparse"]["difference"]
        for key, label, version in [('rattle', 'Rattle', 'v0.2.0'), ('roaring-rs', 'Rust', 'roaring-rs'),
                                    ('croaring', 'C', 'CRoaring')]:
            bars += (f'<div class="bar" data-driver="{key}"><span>{label}<small>{version}</small></span>'
                     f'<div class="track"><i></i></div><b>{diff[key]:,.3f}</b></div>')
        content = text('home.html', chinese, board=board(), bars=bars, samples=json.dumps(data),
                       speedup=f'{diff["baseline"]/diff["rattle"]:.2f}', **common)
    urls = [BASE + (name if name != 'index.html' else '') for name in names]
    return text('base.html', chinese, **common, content=content, title=title+' · rattle-roaringbitmap',
                description=summary, kind='article' if story else 'website',
                locale=('en','zh-CN')[chinese], other=('zh-CN','en')[chinese],
                alternate=names[1-chinese], current='aria-current="page"' if story else '',
                root=home if story else '', en_url=urls[0], zh_url=urls[1],
                canonical=urls[chinese], base=BASE)


def build():
    data = load_samples(ROOT / 'bench/simd-samples.csv')
    OUTPUT.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT.parent) as tmp:
        out = Path(tmp)
        shutil.copytree(SITE / 'assets', out / 'assets')
        for asset in ('mark.svg', 'containers.svg'):
            shutil.copyfile(ROOT / 'docs/assets' / asset, out / 'assets' / asset)
        shutil.copyfile(ROOT / 'bench/simd-samples.csv', out / 'assets/simd-samples.csv')
        for story, names in enumerate(VIEWS):
            for chinese, name in enumerate(names):
                (out / name).write_text(page(chinese, story, data), encoding='utf-8')
        if OUTPUT.exists():
            shutil.rmtree(OUTPUT)
        out.rename(OUTPUT)
    print(f"Built four pages in {OUTPUT}")


if __name__ == "__main__":
    build()
