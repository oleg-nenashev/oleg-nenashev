"""Macros for the mkdocs-macros plugin."""

import html
from pathlib import Path
from urllib.parse import quote, urlsplit

import markdown
import yaml

TALKS_DIR = Path("speaking/talks")
WORKSHOPS_DIR = Path("speaking/workshops")
CATEGORIES_FILE = Path("speaking/talk-categories.yml")
WORKSHOP_CATEGORIES_FILE = Path("speaking/workshop-categories.yml")
TOP_TAGS = 10
TALK_STATUSES = ("highlighted", "normal", "collapsed", "hidden")
LINK_LABELS = (
    ("github", "GitHub"),
    ("sessionize", "Sessionize"),
    ("youtube", "YouTube"),
    ("speakerdeck", "Speaker Deck"),
)


def _front_matter(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    return yaml.safe_load(text.split("---", 2)[1]) or {}


def _first(value):
    return value[0] if isinstance(value, list) else value


def _as_list(value):
    if not value:
        return []
    return value if isinstance(value, list) else [value]


def _link_html(meta):
    links = []
    for key, label in LINK_LABELS:
        urls = _as_list(meta.get(key))
        for index, url in enumerate(urls, 1):
            text = f"{label} #{index}" if len(urls) > 1 else label
            links.append(
                f'<a class="talk-badge talk-badge--{key}" href="{html.escape(url)}">{text}</a>'
            )
    return links


def _abstract_html(path):
    text = path.read_text(encoding="utf-8").split("---", 2)[2]
    lines = []
    for line in text.strip().splitlines():
        if line.startswith(("Presented at",)):
            break
        lines.append(line)
    return markdown.markdown("\n".join(lines).strip()).replace("\n", " ")


def _tag_cloud(items):
    counts = {}
    for _, meta in items:
        for tag in meta.get("tag", []):
            counts[str(tag)] = counts.get(str(tag), 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))

    def link(t, n, extra=""):
        return (
            f'<a class="talk-tag{extra}" data-tag="{html.escape(t)}" href="?tag={quote(t)}" '
            f'title="{n} item{"s" if n > 1 else ""}">{html.escape(t)}</a>'
        )

    tags = "".join(link(t, n) for t, n in ranked[:TOP_TAGS])
    if len(ranked) > TOP_TAGS:
        tags += (
            f'<button type="button" class="talk-details talk-tags-toggle" aria-expanded="false" '
            f'title="Show all tags">+</button>'
        )
        tags += "".join(link(t, n, " talk-tag-extra") for t, n in ranked[TOP_TAGS:])
    return f'<p class="talk-tags talk-tag-cloud"><span class="talk-tags-label">Browse by tag:</span>{tags}</p>\n\n'


def _render_item(path, meta, base, site_url="", list_url=""):
    title = html.escape(meta["title"])
    rel = path.relative_to(base).with_suffix("")
    slug = "/".join(quote(part) for part in rel.parts)
    item_url = html.escape(f"{list_url.rstrip('/')}/{slug}/", quote=True)
    dialog_id = "talk-" + "-".join(rel.parts)
    markers = ""
    if meta.get("type") == "workshop":
        markers += " <em>(workshop)</em>"
    if meta.get("inactive"):
        markers += " <em>(no longer presented)</em>"
    tags = "".join(
        f'<a class="talk-tag" data-tag="{html.escape(str(t))}" href="?tag={quote(str(t))}">{html.escape(str(t))}</a>'
        for t in meta.get("tag", [])
    )
    links = _link_html(meta)
    deck = _first(meta.get("speakerdeckId"))
    header = meta.get("headerImage")
    header = header if isinstance(header, dict) else {}
    slide = header.get("speakerdeckSlide", meta.get("speakerdeckSlide", 1))
    if type(slide) is not int or slide < 1:
        raise ValueError(f"{path}: headerImage.speakerdeckSlide must be a positive integer")
    image = header.get("path") or meta.get("ogImage")
    if header.get("path") and not image.startswith(("https://", "http://")):
        if not site_url:
            raise ValueError(f"{path}: site_url is required for a relative header image path")
        image = site_url.rstrip("/") + "/" + image.lstrip("/")
    image = image or (
        f"https://files.speakerdeck.com/presentations/{deck}/slide_{slide - 1}.jpg" if deck else None
    )
    image_url = html.escape(image, quote=True) if image else ""
    thumb = (
        f'<a class="talk-thumb" href="{item_url}" tabindex="-1" aria-hidden="true">'
        f'<img loading="lazy" alt="" src="{image_url}"></a>'
        if image
        else ""
    )
    links_html = (
        f'<p class="talk-dialog-links">{"".join(links)}</p>' if links else ""
    )
    dialog_image = (
        f'<a class="talk-dialog-image" href="{item_url}"><img loading="lazy" alt="{title}" '
        f'src="{image_url}"></a>'
        if image
        else ""
    )
    desc = meta.get("description")
    desc_html = f'<span class="talk-desc">{html.escape(str(desc))}</span><br>' if desc else ""
    status = meta.get("status", "normal")
    collapsed = ' data-collapsed="true"' if status == "collapsed" else ""
    return (
        f'<li class="talk-item{" has-thumb" if image else ""}'
        f'{" talk-item--highlighted" if status == "highlighted" else ""}"'
        f'{collapsed}>'
        f"{thumb}"
        f'<button type="button" class="talk-details" data-talk-dialog="{dialog_id}" '
        f'aria-label="Show details: {title}" title="Show details">+</button>'
        f'<a href="{item_url}">{title}</a>{markers}<br>'
        f"{desc_html}"
        f'<span class="talk-tags"><span class="talk-tags-label">Tags:</span>{tags}</span>'
        f'<dialog class="talk-dialog" id="{dialog_id}" aria-labelledby="{dialog_id}-title">'
        f'<h3 id="{dialog_id}-title">{title}</h3>'
        f"{dialog_image}"
        f"{links_html}"
        f'<div class="talk-dialog-abstract">{_abstract_html(path)}</div>'
        f'<p class="talk-tags"><span class="talk-tags-label">Tags:</span>{tags}</p>'
        '<p class="talk-dialog-actions">'
        f'<a class="talk-badge talk-badge--primary" href="{item_url}">Learn more</a> '
        '<button type="button" class="talk-badge talk-dialog-close">Close</button></p>'
        "</dialog></li>"
    )


def _load(directory):
    items = []
    for path in sorted(directory.rglob("*.md")):
        meta = _front_matter(path)
        if meta.get("title"):
            status = meta.get("status", "normal")
            if status not in TALK_STATUSES:
                raise ValueError(f"{path}: invalid talk status {status!r}; expected one of {', '.join(TALK_STATUSES)}")
            if status != "hidden":
                items.append((path, meta))
    items.sort(key=lambda item: (
        TALK_STATUSES.index(item[1].get("status", "normal")),
        item[1]["title"].lower(),
    ))
    return items


def _render_list(items, base, site_url, list_url):
    rendered = '<ul class="talk-list">' + "".join(
        _render_item(path, meta, base, site_url, list_url) for path, meta in items
    ) + "</ul>\n"
    if any(meta.get("status") == "collapsed" for _, meta in items):
        rendered += (
            '<p class="talk-more" hidden><button type="button" class="talk-badge talk-more-toggle" '
            'aria-expanded="false">More talks</button></p>\n'
        )
    return rendered


def _categorized_list(directory, categories_file, other_name, site_url, list_url, header_level=2):
    if type(header_level) is not int or not 1 <= header_level <= 6:
        raise ValueError("header_level must be an integer from 1 to 6")
    items = _load(directory)
    categories = yaml.safe_load(categories_file.read_text(encoding="utf-8")) or []
    matching_categories = sorted(categories, key=lambda category: category.get("match_priority", 0), reverse=True)
    categories.append({"name": other_name, "tags": []})
    buckets = {category["name"]: [] for category in categories}
    for path, meta in items:
        tags = set(meta.get("tag", []))
        for category in matching_categories:
            if tags & set(category.get("tags", [])):
                buckets[category["name"]].append((path, meta))
                break
        else:
            buckets[other_name].append((path, meta))

    out = [_tag_cloud(items)]
    for category in categories:
        section_items = buckets[category["name"]]
        if not section_items:
            continue
        section = f"{'#' * header_level} {category['name']}\n\n"
        if category.get("note"):
            section += f"> {category['note']}\n\n"
        section += _render_list(section_items, directory, site_url, list_url)
        out.append(section)
    return "\n".join(out)


def define_env(env):
    def list_url(directory):
        docs_dir = Path(env.conf["docs_dir"]).resolve()
        relative = directory.resolve().relative_to(docs_dir)
        parts = [urlsplit(env.conf.get("site_url") or "").path.rstrip("/")]
        i18n = env.conf["plugins"].get("i18n")
        if i18n and i18n.current_language != i18n.default_language:
            parts.append(quote(i18n.current_language, safe=""))
        parts.extend(quote(part, safe="") for part in relative.parts)
        return "/" + "/".join(part.strip("/") for part in parts if part.strip("/"))

    @env.macro
    def workshops_list(header_level=2):
        return _categorized_list(
            WORKSHOPS_DIR, WORKSHOP_CATEGORIES_FILE, "Other workshops",
            env.conf.get("site_url"), list_url(WORKSHOPS_DIR), header_level,
        )

    @env.macro
    def talks_list(header_level=2):
        return _categorized_list(
            TALKS_DIR, CATEGORIES_FILE, "Other talks",
            env.conf.get("site_url"), list_url(TALKS_DIR), header_level,
        )
