"""Use Telegram entities for descriptions, as in the original shop."""
from html import escape


def description_from_message(message):
    text = message.text or message.caption or ''
    if text.strip() == '-':
        return ''
    if len(text) > 1400 or len(message.html_text) > 6000:
        raise ValueError('Описание слишком длинное. Максимум 1400 символов.')
    if not text.strip():
        raise ValueError('Отправьте текст описания или «-», чтобы оставить его пустым.')
    return message.html_text


def description_block(value):
    if not value:
        return ''
    if any(tag in value for tag in ('<blockquote', '<pre>', '<code>')):
        return '\n\n' + value
    return '\n\n<blockquote>' + value + '</blockquote>'


def plain_description(text):
    if len(text) > 1400:
        raise ValueError('Описание слишком длинное. Максимум 1400 символов.')
    return '' if text.strip() == '-' else escape(text)
