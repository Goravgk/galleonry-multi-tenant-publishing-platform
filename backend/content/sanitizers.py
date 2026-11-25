
import nh3


ALLOWED_TAGS = {
    "a",
    "p",
    "br",
    "hr",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "s",
    "blockquote",
    "ul",
    "ol",
    "li",
    "pre",
    "code",
    "span",
    "div",
    "figure",
    "figcaption",
    "img",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
}


ALLOWED_ATTRIBUTES = {
    "a": {
        "href",
        "title",
        "target",
    },
    "img": {
        "src",
        "alt",
        "title",
        "width",
        "height",
    },
    "code": {
        "class",
    },
    "pre": {
        "class",
    },
    "th": {
        "colspan",
        "rowspan",
    },
    "td": {
        "colspan",
        "rowspan",
    },
}


def sanitize_post_html(value: str) -> str:
    """
    Sanitize Tiptap post HTML to prevent XSS attacks.

    Preserves:
    - Safe HTML formatting
    - Headings and paragraphs
    - Lists and blockquotes
    - Images
    - Tables
    - Code blocks and language classes
    - Safe hyperlinks

    Removes:
    - Dangerous HTML tags
    - Unsafe attributes
    - JavaScript URLs
    - HTML comments
    """

    if not value:
        return ""

    return nh3.clean(
        value,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes={
            "http",
            "https",
            "mailto",
        },
        link_rel="noopener noreferrer",
        strip_comments=True,
    )
