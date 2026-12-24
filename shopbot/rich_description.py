"""Store Telegram-formatted descriptions separately from legacy plain text."""
from aiogram.types import Message


HTML_DESCRIPTION_PREFIX = "<!--shop-description-html:v1-->"


def description_from_message(message: Message) -> str:
    """Use Telegram entities, including custom emoji IDs and UTF-16 offsets."""
    text = message.text or message.caption or ""
    if not text.strip() or text.strip() == "-":
        return ""
    # aiogram escapes literal HTML and serializes all supported message entities.
    return HTML_DESCRIPTION_PREFIX + message.html_text


def description_card_html(rendered: str) -> str:
    if not rendered:
        return ""
    # Keep the admin's block formatting and avoid invalid entity nesting.
    if any(tag in rendered for tag in ("<blockquote", "<pre>", "<code>")):
        return "\n" + rendered
    return f"\n<blockquote>{rendered}</blockquote>"
