from __future__ import annotations

import re

from aiogram.types import InlineKeyboardButton as AiogramInlineKeyboardButton, InlineKeyboardMarkup

from .config import load_settings


settings = load_settings()

def refresh_settings() -> None:
    global settings
    settings = load_settings()

BTN_ICON_ADMIN = "5870982283724328568"
BTN_ICON_BALANCE = "5904462880941545555"
BTN_ICON_CATALOG = "5920332557466997677"
BTN_ICON_CART = "5453980026305274747"
BTN_ICON_HOME = "6042137469204303531"
BTN_ICON_PURCHASES = "5890727932011223292"
BTN_ICON_REVIEW = "5872863028428410654"
BTN_ICON_HELP = "6030848053177486888"
BTN_ICON_SUPPORT = "6037421444789440735"
BTN_ICON_TOPUP = "6042098561095570207"
BTN_ICON_CRYPTO = "6037083366438737901"
BTN_ICON_CRYPTOPAY = "5361914370068613491"
BTN_ICON_UA = "5264782095531661663"
BTN_ICON_RU = "5424670808700114602"
BTN_ICON_CANCEL = "5774077015388852135"
BTN_ICON_AGREEMENT = "5920515922505765329"
BTN_ICON_RECOMMENDATIONS = "5870531776014716870"
BTN_ICON_BACK = "5870723666563566827"
BTN_ICON_BUY = "5870633910337015697"
BTN_ICON_CART_ADD = "5774022692642492953"
BTN_ICON_CART_CLEAR = "5870977305857232786"
BTN_ICON_PAY = "5890848474563352982"
BTN_ICON_CHECK = "5938252440926163756"
# Shown on an account in a batch once a login code was received.
# Keep this separate from BTN_ICON_CHECK so the premium emoji can be changed
# without touching purchase flow logic.
BTN_ICON_CODE_READY = "5262677325333416635"
BTN_ICON_REVIEWS = "5870772616305839506"
BTN_ICON_TG_ACCOUNTS = "6028346797368283073"
BTN_ICON_TG_PREMIUM = "6028338546736107668"
BTN_ICON_TG_STARS = "5463289097336405244"
BTN_ICON_PERIOD = "5983150113483134607"
BTN_ICON_REFERRAL = "5870772616305839506"


TG_EMOJI_PREFIX_RE = re.compile(
    r'^\s*<tg-emoji\s+emoji-id=\\?["\']?(\d+)\\?["\']?\s*>.*?</tg-emoji>\s*',
    re.IGNORECASE | re.DOTALL,
)

BUTTON_STYLE_BY_TEXT = {
    "Каталог": "primary",
    "Реферальная программа": "success",
    "Купить": "success",
    "Оплатить": "success",
    "Оплатить всё": "success",
    "Одобрить": "success",
    "Выдано": "success",
    "Отправить всем": "success",
    "Отменить": "danger",
    "Удалить": "danger",
    "Удалить товар": "danger",
    "Удалить без возврата": "danger",
    "Отказать": "danger",
    "Отказано": "danger",
    "Очистить корзину": "danger",
    "Сбросить": "danger",
}


def button_style_for_text(text: str) -> str | None:
    if text.startswith("Добавить в корзину"):
        return "success"
    if text.startswith("Удалить "):
        return "danger"
    if text.startswith("Сбросить "):
        return "danger"
    return BUTTON_STYLE_BY_TEXT.get(text)


def button_icon_for_text(text: str) -> str | None:
    if text == "Назад":
        return BTN_ICON_BACK
    if text.startswith("Добавить в корзину"):
        return BTN_ICON_CART_ADD
    if text == "Очистить корзину":
        return BTN_ICON_CART_CLEAR
    return None


def InlineKeyboardButton(*, text: str, icon_custom_emoji_id: str | None = None, style: str | None = None, **kwargs) -> AiogramInlineKeyboardButton:
    match = TG_EMOJI_PREFIX_RE.match(text or "")
    if match and not icon_custom_emoji_id:
        icon_custom_emoji_id = match.group(1)
        text = TG_EMOJI_PREFIX_RE.sub("", text or "", count=1).strip() or " "
    return AiogramInlineKeyboardButton(
        text=text,
        icon_custom_emoji_id=icon_custom_emoji_id or button_icon_for_text(text),
        style=style or button_style_for_text(text),
        **kwargs,
    )


def main_menu_kb(is_admin: bool) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="Купить аккаунты", callback_data="menu_catalog", icon_custom_emoji_id=BTN_ICON_TG_ACCOUNTS, style="primary")],
        [InlineKeyboardButton(text="Stars/Premium", callback_data="fragment_services", icon_custom_emoji_id=BTN_ICON_TG_STARS, style="danger")],
        [InlineKeyboardButton(text="Пополнить баланс", callback_data="user_topup_start", icon_custom_emoji_id=BTN_ICON_TOPUP)],
        [
            InlineKeyboardButton(text="Корзина", callback_data="menu_cart", icon_custom_emoji_id=BTN_ICON_CART),
            InlineKeyboardButton(text="Мои покупки", callback_data="menu_purchases", icon_custom_emoji_id=BTN_ICON_PURCHASES),
        ],
        [InlineKeyboardButton(text="Реферальная программа", callback_data="menu_referral", icon_custom_emoji_id=BTN_ICON_REFERRAL)],
    ]
    links_row = []
    if settings.show_reviews and settings.reviews_url:
        links_row.append(InlineKeyboardButton(text="Отзывы", url=settings.reviews_url, icon_custom_emoji_id=BTN_ICON_REVIEWS))
    links_row.append(InlineKeyboardButton(text="Помощь", callback_data="menu_help", icon_custom_emoji_id=BTN_ICON_HELP))
    rows.append(links_row)
    if is_admin:
        rows.append([InlineKeyboardButton(text="Админка", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_ADMIN)])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def help_menu_kb(is_admin: bool) -> InlineKeyboardMarkup:
    rows = []
    if settings.show_terms and settings.terms_url:
        rows.append([InlineKeyboardButton(text="Пользовательское соглашение", url=settings.terms_url, icon_custom_emoji_id=BTN_ICON_AGREEMENT)])
    if settings.show_recommendations and settings.recommendations_url:
        rows.append([InlineKeyboardButton(text="Рекомендации", url=settings.recommendations_url, icon_custom_emoji_id=BTN_ICON_RECOMMENDATIONS)])
    if settings.show_video_guide and settings.video_guide_url:
        rows.append([InlineKeyboardButton(text="Видеогайд по входу", url=settings.video_guide_url)])
    if settings.support_url:
        rows.append([InlineKeyboardButton(text="Связаться с поддержкой", url=settings.support_url, icon_custom_emoji_id=BTN_ICON_SUPPORT)])
    rows.append([InlineKeyboardButton(text="В меню", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_HOME)])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def referral_menu_kb(is_admin: bool) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="Подать заявку на вывод", callback_data="referral_withdraw", icon_custom_emoji_id=BTN_ICON_PAY)],
        [InlineKeyboardButton(text="В меню", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_HOME)],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def referral_withdraw_review_kb(withdrawal_id: int, username: str | None = None) -> InlineKeyboardMarkup:
    rows = [[
        InlineKeyboardButton(text="Одобрить", callback_data=f"ref_withdraw_approve:{withdrawal_id}"),
        InlineKeyboardButton(text="Отказать", callback_data=f"ref_withdraw_reject:{withdrawal_id}"),
    ]]
    if username:
        rows.append([InlineKeyboardButton(text="Профиль клиента", url=f"https://t.me/{username}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def referral_withdraw_confirm_kb(action: str, withdrawal_id: int, username: str | None = None) -> InlineKeyboardMarkup:
    rows = [[
        InlineKeyboardButton(text="Да", callback_data=f"ref_withdraw_confirm:{action}:{withdrawal_id}"),
        InlineKeyboardButton(text="Нет", callback_data=f"ref_withdraw_cancel:{withdrawal_id}"),
    ]]
    if username:
        rows.append([InlineKeyboardButton(text="Профиль клиента", url=f"https://t.me/{username}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def purchase_success_kb(is_admin: bool) -> InlineKeyboardMarkup:
    rows = []
    if settings.show_reviews and settings.reviews_url:
        rows.append([InlineKeyboardButton(text="Оставить отзыв", url=settings.reviews_url, icon_custom_emoji_id=BTN_ICON_REVIEW)])
    rows.append([InlineKeyboardButton(text="В меню", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_HOME)])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def back_to_main_kb(is_admin: bool) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="Stars/Premium", callback_data="fragment_services", icon_custom_emoji_id=BTN_ICON_TG_STARS)],
        [InlineKeyboardButton(text="Пополнить баланс", callback_data="user_topup_start", icon_custom_emoji_id=BTN_ICON_TOPUP)],
        [InlineKeyboardButton(text="В меню", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_HOME)]
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def menu_only_kb(is_admin: bool = False) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text="В меню", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_HOME)]]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def purchases_nav_kb(*, purchase_rows: list[list[InlineKeyboardButton]] | None = None, page: int, total_pages: int) -> InlineKeyboardMarkup:
    rows = list(purchase_rows or [])
    nav = []
    if total_pages > 1:
        if page > 0:
            nav.append(InlineKeyboardButton(text="←", callback_data=f"menu_purchases:{page - 1}"))
        nav.append(InlineKeyboardButton(text=f"{page + 1}/{max(total_pages, 1)}", callback_data="noop"))
        if page + 1 < total_pages:
            nav.append(InlineKeyboardButton(text="→", callback_data=f"menu_purchases:{page + 1}"))
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="В меню", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_HOME)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def purchase_history_detail_kb(
    page: int,
    product_id: int | None = None,
    batch_id: str | None = None,
    *,
    previous_purchase_id: int | None = None,
    next_purchase_id: int | None = None,
) -> InlineKeyboardMarkup:
    rows = []
    if product_id is not None:
        file_buttons = []
        if settings.delivery_session_enabled:
            file_buttons.append(InlineKeyboardButton(text="session+json", callback_data=f"user_download_session:{product_id}"))
        if settings.delivery_tdata_enabled:
            file_buttons.append(InlineKeyboardButton(text="tdata", callback_data=f"user_download_tdata:{product_id}"))
        if file_buttons:
            rows.append(file_buttons)
        code_callback = f"request_code:{product_id}:{batch_id}:{page}" if batch_id else f"request_code:{product_id}"
        rows.append([InlineKeyboardButton(text="Получить к0d", callback_data=code_callback, icon_custom_emoji_id=BTN_ICON_CHECK)])
    if batch_id and (previous_purchase_id is not None or next_purchase_id is not None):
        navigation = []
        if previous_purchase_id is not None:
            navigation.append(InlineKeyboardButton(text="←", callback_data=f"my_purchase:{previous_purchase_id}:{page}:{batch_id}"))
        if next_purchase_id is not None:
            navigation.append(InlineKeyboardButton(text="→", callback_data=f"my_purchase:{next_purchase_id}:{page}:{batch_id}"))
        rows.append(navigation)
    back_callback = f"purchase_batch:{batch_id}:{page}" if batch_id else f"menu_purchases:{page}"
    rows.extend([
        [InlineKeyboardButton(text="Назад", callback_data=back_callback)],
        [InlineKeyboardButton(text="В меню", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_HOME)],
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def purchase_batch_kb(
    *,
    batch_id: str,
    page: int,
    account_rows: list[list[InlineKeyboardButton]] | None = None,
    can_bulk_download: bool,
) -> InlineKeyboardMarkup:
    rows = list(account_rows or [])
    if can_bulk_download:
        download_buttons = []
        if settings.delivery_session_enabled:
            download_buttons.append(InlineKeyboardButton(text="Все session+json", callback_data=f"batch_download_ask:session:{batch_id}:{page}"))
        if settings.delivery_tdata_enabled:
            download_buttons.append(InlineKeyboardButton(text="Все tdata", callback_data=f"batch_download_ask:tdata:{batch_id}:{page}"))
        if download_buttons:
            rows.append(download_buttons)
    rows.append([InlineKeyboardButton(text="Назад", callback_data=f"menu_purchases:{page}", icon_custom_emoji_id=BTN_ICON_BACK)])
    rows.append([InlineKeyboardButton(text="В меню", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_HOME)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def batch_download_confirm_kb(batch_id: str, page: int, file_type: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Да, скачать", callback_data=f"batch_download:{file_type}:{batch_id}:{page}", icon_custom_emoji_id=BTN_ICON_CHECK)],
            [InlineKeyboardButton(text="Нет", callback_data=f"purchase_batch:{batch_id}:{page}", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def cart_kb(
    *,
    item_rows: list[list[InlineKeyboardButton]] | None = None,
    can_checkout: bool,
    checkout_count: int = 0,
    back_callback: str | None = None,
    can_clear: bool = False,
) -> InlineKeyboardMarkup:
    rows = list(item_rows or [])
    if can_clear or can_checkout:
        rows.append([InlineKeyboardButton(text="Очистить корзину", callback_data="cart_clear_ask", icon_custom_emoji_id=BTN_ICON_CANCEL)])
    if can_checkout:
        checkout_text = "Оплатить" if int(checkout_count) == 1 else "Оплатить всё"
        rows.append([InlineKeyboardButton(text=checkout_text, callback_data="cart_checkout", icon_custom_emoji_id=BTN_ICON_PAY)])
    if back_callback:
        rows.append([InlineKeyboardButton(text="Назад к товару", callback_data=back_callback, icon_custom_emoji_id=BTN_ICON_BACK)])
    rows.append([InlineKeyboardButton(text="В меню", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_HOME)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def open_cart_kb(back_callback: str | None = None) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text="Открыть корзину", callback_data="menu_cart")]]
    if back_callback:
        rows.append([InlineKeyboardButton(text="Назад к товару", callback_data=back_callback, icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_sold_history_kb(*, product_rows: list[list[InlineKeyboardButton]] | None = None, page: int, total_pages: int) -> InlineKeyboardMarkup:
    rows = list(product_rows or [])
    nav = []
    if total_pages > 1:
        if page > 0:
            nav.append(InlineKeyboardButton(text="←", callback_data=f"admin_stock_sold_list:{page - 1}"))
        nav.append(InlineKeyboardButton(text=f"{page + 1}/{max(total_pages, 1)}", callback_data="noop"))
        if page + 1 < total_pages:
            nav.append(InlineKeyboardButton(text="→", callback_data=f"admin_stock_sold_list:{page + 1}"))
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="В админку", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_ADMIN)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def topup_methods_kb(
    crypto_enabled: bool,
    *,
    ru_enabled: bool = True,
    ua_enabled: bool = True,
    heleket_enabled: bool = True,
    other_enabled: bool = True,
) -> InlineKeyboardMarkup:
    rows = []
    if ru_enabled:
        rows.append([InlineKeyboardButton(text="Российской картой", callback_data="topup_method:ru", icon_custom_emoji_id=BTN_ICON_RU)])
    if ua_enabled:
        rows.append([InlineKeyboardButton(text="Украинской картой", callback_data="topup_method:ua", icon_custom_emoji_id=BTN_ICON_UA)])
    if crypto_enabled:
        rows.append([InlineKeyboardButton(text="Crypto Bot", callback_data="topup_method:crypto", icon_custom_emoji_id=BTN_ICON_CRYPTOPAY)])
    if heleket_enabled:
        rows.append([InlineKeyboardButton(text="Heleket", callback_data="topup_method:heleket", icon_custom_emoji_id=BTN_ICON_CRYPTO)])
    if other_enabled:
        rows.append([InlineKeyboardButton(text="Другие способы", callback_data="topup_other", icon_custom_emoji_id=BTN_ICON_TOPUP)])
    if not rows:
        rows.append([InlineKeyboardButton(text="Пополнение временно недоступно", callback_data="noop")])
    rows.append([InlineKeyboardButton(text="Назад", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def topup_other_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Связаться с поддержкой", url=settings.support_url, icon_custom_emoji_id=BTN_ICON_SUPPORT)],
            [InlineKeyboardButton(text="Назад", callback_data="user_topup_methods", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def topup_receipt_kb() -> InlineKeyboardMarkup:
    # This keyboard is sent immediately after a manual top-up amount. Keep it
    # free of custom emoji documents: Telegram rejects the whole message with
    # DOCUMENT_INVALID when an old/unavailable emoji document is attached.
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Связаться с поддержкой", url=settings.support_url)],
            [InlineKeyboardButton(text="Отменить", callback_data="cancel_topup_receipt")],
        ]
    )


def topup_review_kb(request_id: int, user_id: int, username: str | None = None) -> InlineKeyboardMarkup:
    rows = [[
        InlineKeyboardButton(text="Одобрить", callback_data=f"topup_approve:{request_id}"),
        InlineKeyboardButton(text="Отказать", callback_data=f"topup_reject:{request_id}"),
    ]]
    if username:
        rows.append([InlineKeyboardButton(text="Профиль клиента", url=f"https://t.me/{username}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def topup_confirm_kb(action: str, request_id: int, user_id: int, username: str | None = None) -> InlineKeyboardMarkup:
    rows = [[
        InlineKeyboardButton(text="Да", callback_data=f"topup_confirm:{action}:{request_id}"),
        InlineKeyboardButton(text="Нет", callback_data=f"topup_cancel:{request_id}"),
    ]]
    if username:
        rows.append([InlineKeyboardButton(text="Профиль клиента", url=f"https://t.me/{username}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def support_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Связаться с поддержкой", url=settings.support_url, icon_custom_emoji_id=BTN_ICON_SUPPORT)]]
    )


def drops_menu_kb(reviewer_rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    rows = list(reviewer_rows)
    rows.append([InlineKeyboardButton(text="Добавить", callback_data="drops_add")])
    rows.append([InlineKeyboardButton(text="В админку", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_ADMIN)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def drop_manage_kb(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Удалить доступ", callback_data=f"drops_remove:{user_id}")],
            [InlineKeyboardButton(text="Профиль", url=f"tg://user?id={user_id}")],
            [InlineKeyboardButton(text="Назад", callback_data="drops_menu", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def catalog_home_kb(country_rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    rows = list(country_rows)
    rows.append([InlineKeyboardButton(text="Назад", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def catalog_sections_kb(*, premium_enabled: bool = True, stars_enabled: bool = True) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="Akkаунты", callback_data="catalog_accounts", icon_custom_emoji_id=BTN_ICON_TG_ACCOUNTS)],
        [InlineKeyboardButton(text="В меню", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_HOME)],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def premium_periods_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="3 месяца", callback_data="premium_period:3", icon_custom_emoji_id=BTN_ICON_PERIOD)],
            [InlineKeyboardButton(text="6 месяцев", callback_data="premium_period:6", icon_custom_emoji_id=BTN_ICON_PERIOD)],
            [InlineKeyboardButton(text="1 год", callback_data="premium_period:12", icon_custom_emoji_id=BTN_ICON_PERIOD)],
            [InlineKeyboardButton(text="Назад", callback_data="fragment_services", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def stars_packages_kb(packages: list[int]) -> InlineKeyboardMarkup:
    rows = []
    for i in range(0, len(packages), 3):
        rows.append([
            InlineKeyboardButton(text=str(amount), callback_data=f"stars_package:{amount}")
            for amount in packages[i:i + 3]
        ])
    rows.append([InlineKeyboardButton(text="Своё количество", callback_data="stars_custom", icon_custom_emoji_id=BTN_ICON_BUY)])
    rows.append([InlineKeyboardButton(text="Назад", callback_data="fragment_services", icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def service_detail_kb(buy_callback: str, back_callback: str, *, can_buy: bool = True) -> InlineKeyboardMarkup:
    rows = []
    if can_buy:
        rows.append([InlineKeyboardButton(text="Купить", callback_data=buy_callback, icon_custom_emoji_id=BTN_ICON_BUY)])
    rows.append([InlineKeyboardButton(text="Назад", callback_data=back_callback, icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def service_recipient_cancel_kb(back_callback: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Отменить", callback_data="service_order_cancel", icon_custom_emoji_id=BTN_ICON_CANCEL)]]
    )


def service_recipient_confirm_kb(recipient: str) -> InlineKeyboardMarkup:
    username = str(recipient or "").strip().lstrip("@")
    rows = [
        [InlineKeyboardButton(text="Подтвердить", callback_data="service_recipient_confirm", icon_custom_emoji_id=BTN_ICON_CHECK)],
    ]
    if username:
        rows.append([InlineKeyboardButton(text="Открыть профиль", url=f"https://t.me/{username}")])
    rows.append([InlineKeyboardButton(text="Изменить username", callback_data="service_recipient_change", icon_custom_emoji_id=BTN_ICON_BACK)])
    rows.append([InlineKeyboardButton(text="Отменить", callback_data="service_order_cancel", icon_custom_emoji_id=BTN_ICON_CANCEL)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def service_order_review_kb(order_id: int, username: str | None = None) -> InlineKeyboardMarkup:
    rows = [[
        InlineKeyboardButton(text="Выдано", callback_data=f"service_done:{order_id}", icon_custom_emoji_id=BTN_ICON_CHECK),
        InlineKeyboardButton(text="Отказано", callback_data=f"service_reject:{order_id}", icon_custom_emoji_id=BTN_ICON_CANCEL),
    ]]
    if username:
        rows.append([InlineKeyboardButton(text="Профиль клиента", url=f"https://t.me/{username}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def service_order_confirm_kb(action: str, order_id: int, username: str | None = None) -> InlineKeyboardMarkup:
    rows = [[
        InlineKeyboardButton(text="Да", callback_data=f"service_confirm:{action}:{order_id}", icon_custom_emoji_id=BTN_ICON_CHECK),
        InlineKeyboardButton(text="Нет", callback_data=f"service_review_cancel:{order_id}", icon_custom_emoji_id=BTN_ICON_BACK),
    ]]
    if username:
        rows.append([InlineKeyboardButton(text="Профиль клиента", url=f"https://t.me/{username}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def product_list_kb(*, prefix: str, product_rows: list[list[InlineKeyboardButton]], page: int, total_pages: int, back_callback: str) -> InlineKeyboardMarkup:
    rows = list(product_rows)
    nav = []
    def page_callback(next_page: int) -> str:
        return f"{prefix}{next_page}" if prefix.endswith(":") else f"{prefix}_{next_page}"

    if total_pages > 1:
        if page > 0:
            nav.append(InlineKeyboardButton(text="←", callback_data=page_callback(page - 1)))
        nav.append(InlineKeyboardButton(text=f"{page+1}/{max(total_pages, 1)}", callback_data="noop"))
        if page + 1 < total_pages:
            nav.append(InlineKeyboardButton(text="→", callback_data=page_callback(page + 1)))
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="Назад", callback_data=back_callback, icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def product_detail_kb(product_id: int, *, can_buy: bool, back_callback: str, can_claim: bool = False) -> InlineKeyboardMarkup:
    rows = []
    if can_claim:
        rows.append([InlineKeyboardButton(text="Забрать аkkаунт", callback_data=f"admin_claim_ask:{product_id}")])
    if can_buy:
        rows.append([InlineKeyboardButton(text="Купить", callback_data=f"buy_{product_id}")])
        rows.append([InlineKeyboardButton(text="Добавить в корзину", callback_data=f"cart_add:{product_id}")])
    rows.append([InlineKeyboardButton(text="Назад", callback_data=back_callback)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def product_group_detail_kb(sample_product_id: int, *, can_buy: bool, back_callback: str, picker_callback: str | None = None) -> InlineKeyboardMarkup:
    rows = []
    if can_buy:
        rows.append([InlineKeyboardButton(text="Добавить в корзину", callback_data=picker_callback or f"cart_picker_open:{sample_product_id}:1")])
    rows.append([InlineKeyboardButton(text="Назад", callback_data=back_callback)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def product_group_cart_kb(
    sample_product_id: int,
    *,
    selected_qty: int,
    max_qty: int,
    back_callback: str,
) -> InlineKeyboardMarkup:
    qty = max(1, min(int(selected_qty or 1), int(max_qty or 1)))
    rows = [
        [
            InlineKeyboardButton(text="-", callback_data=f"cart_picker:{sample_product_id}:{max(1, qty - 1)}"),
            InlineKeyboardButton(text=str(qty), callback_data="noop"),
            InlineKeyboardButton(text="+", callback_data=f"cart_picker:{sample_product_id}:{min(int(max_qty or qty), qty + 1)}"),
        ],
        [InlineKeyboardButton(text="Ввести вручную", callback_data=f"cart_add_group_manual:{sample_product_id}")],
        [InlineKeyboardButton(text=f"Добавить в корзину ({qty})", callback_data=f"cart_add_group_qty:{sample_product_id}:{qty}")],
        [InlineKeyboardButton(text="Назад", callback_data=back_callback)],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_home_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Добавить аккаунт", callback_data="admin_add", style="success")],
            [
                InlineKeyboardButton(text="Товары", callback_data="admin_stock"),
                InlineKeyboardButton(text="Статистика", callback_data="admin_stats"),
            ],
            [
                InlineKeyboardButton(text="Выдать баланс", callback_data="admin_topup"),
                InlineKeyboardButton(text="Прокси", callback_data="admin_proxy"),
            ],
            [InlineKeyboardButton(text="Поиск пользователя", callback_data="admin_user_search")],
            [InlineKeyboardButton(text="Поиск товара", callback_data="admin_product_search")],
            [InlineKeyboardButton(text="Настройки", callback_data="admin_settings")],
            [InlineKeyboardButton(text="Страны каталога", callback_data="admin_catalog")],
            [InlineKeyboardButton(text="Застрявшие товары", callback_data="admin_stuck_products")],
            [InlineKeyboardButton(text="История продаж", callback_data="admin_stock_sold_list")],
            [InlineKeyboardButton(text="Скан аккаунтов", callback_data="admin_scan_all")],
            [InlineKeyboardButton(text="Рассылка", callback_data="admin_broadcast")],
            [InlineKeyboardButton(text="В меню", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_HOME)],
        ]
    )


def admin_clean_kb(*, can_clean: bool) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text="Обновить список", callback_data="admin_clean_menu")]]
    if can_clean:
        rows.append([
            InlineKeyboardButton(
                text="Очистить проданные сессии",
                callback_data="admin_clean_ask",
                icon_custom_emoji_id=BTN_ICON_CART_CLEAR,
                style="danger",
            )
        ])
    rows.append([InlineKeyboardButton(text="В админку", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_ADMIN)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_clean_confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Да, очистить",
                    callback_data="admin_clean_execute",
                    icon_custom_emoji_id=BTN_ICON_CART_CLEAR,
                    style="danger",
                )
            ],
            [InlineKeyboardButton(text="Назад", callback_data="admin_clean_menu", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def admin_stats_kb(period: str = "today") -> InlineKeyboardMarkup:
    from .sales_stats import PERIODS

    buttons = [InlineKeyboardButton(
        text=("✓ " if key == period else "") + title,
        callback_data=f"admin_stats:{key}",
    ) for key, title in PERIODS.items()]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            buttons[:2],
            buttons[2:],
            [InlineKeyboardButton(text="↻ Обновить", callback_data=f"admin_stats:{period}")],
            [InlineKeyboardButton(text="Экспорт БД", callback_data="admin_export_database")],
            [InlineKeyboardButton(text="Назад", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def admin_scan_settings_kb(interval: int, limit: int = -1, *, country_id: int | None = None, can_start: bool = True) -> InlineKeyboardMarkup:
    rows = [
            [InlineKeyboardButton(text="Весь склад", callback_data="admin_scan_all")],
            [InlineKeyboardButton(text="Выбрать страну", callback_data="admin_scan_countries:0")],
    ]
    if country_id:
        rows.append([InlineKeyboardButton(text="Выбрать отдел страны", callback_data=f"admin_scan_departments:{country_id}:0")])
    if can_start:
        rows.append(
            [InlineKeyboardButton(text="Начать глубокую проверку", callback_data="admin_scan_confirm")],
        )
    rows.extend([
            [InlineKeyboardButton(text=f"Интервал: {interval} сек", callback_data="admin_scan_interval_custom")],
            [InlineKeyboardButton(text="Назад", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_BACK)],
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_scan_confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Да, начать", callback_data="admin_scan_start", icon_custom_emoji_id=BTN_ICON_CHECK)],
            [InlineKeyboardButton(text="Нет", callback_data="admin_scan_accounts", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def admin_catalog_kb(country_rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    rows = list(country_rows)
    rows.append([InlineKeyboardButton(text="Добавить регион", callback_data="admin_country_add")])
    rows.append([InlineKeyboardButton(text="Назад", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_country_kb(country_id: int, group_rows: list[list[InlineKeyboardButton]] | None = None) -> InlineKeyboardMarkup:
    rows = list(group_rows or [])
    rows.extend(
        [
            [InlineKeyboardButton(text="Создать отдел", callback_data=f"admin_department_create:{country_id}")],
            [InlineKeyboardButton(text="Прокси страны", callback_data=f"admin_country_proxy:{country_id}")],
            [InlineKeyboardButton(text="Сканировать страну", callback_data=f"admin_scan_country:{country_id}")],
            [InlineKeyboardButton(text="Переименовать", callback_data=f"admin_country_rename:{country_id}")],
            [InlineKeyboardButton(text="Удалить регион", callback_data=f"admin_country_remove_ask:{country_id}", icon_custom_emoji_id=BTN_ICON_CANCEL)],
            [InlineKeyboardButton(text="Назад", callback_data="admin_catalog", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_product_group_kb(
    sample_product_id: int,
    country_id: int,
    *,
    account_rows: list[list[InlineKeyboardButton]] | None = None,
    page: int = 0,
    total_pages: int = 1,
    stock_page: int | None = None,
) -> InlineKeyboardMarkup:
    rows = list(account_rows or [])
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="←", callback_data=f"admin_product_group:{sample_product_id}:{country_id}:{page-1}" + (f":s{stock_page}" if stock_page is not None else "")))
    if total_pages > 1:
        nav.append(InlineKeyboardButton(text=f"{page+1}/{max(total_pages, 1)}", callback_data="noop"))
    if page + 1 < total_pages:
        nav.append(InlineKeyboardButton(text="→", callback_data=f"admin_product_group:{sample_product_id}:{country_id}:{page+1}" + (f":s{stock_page}" if stock_page is not None else "")))
    if nav:
        rows.append(nav)
    rows.extend([
        [InlineKeyboardButton(text="Редактировать отдел", callback_data=f"admin_edit_group:{sample_product_id}:{country_id}")],
        [InlineKeyboardButton(text="\u0421\u043a\u0430\u0447\u0430\u0442\u044c \u0432\u0441\u0435 .session ZIP", callback_data=f"admin_group_sessions_zip:{sample_product_id}:{country_id}")],
        [InlineKeyboardButton(text="Удалить отдел", callback_data=f"admin_remove_group_ask:{sample_product_id}:{country_id}", icon_custom_emoji_id=BTN_ICON_CANCEL)],
        [InlineKeyboardButton(text="Сканировать отдел", callback_data=f"admin_scan_group:{sample_product_id}:{country_id}")],
        [InlineKeyboardButton(text="Назад", callback_data=f"admin_stock_country_id:{country_id}:{stock_page}" if stock_page is not None else f"admin_country:{country_id}", icon_custom_emoji_id=BTN_ICON_BACK)],
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_product_group_remove_confirm_kb(sample_product_id: int, country_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Да, удалить", callback_data=f"admin_remove_group:{sample_product_id}:{country_id}", icon_custom_emoji_id=BTN_ICON_CANCEL),
                InlineKeyboardButton(text="Нет", callback_data=f"admin_product_group:{sample_product_id}:{country_id}", icon_custom_emoji_id=BTN_ICON_BACK),
            ],
        ]
    )


def admin_country_remove_confirm_kb(country_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Да, удалить", callback_data=f"admin_country_remove:{country_id}", icon_custom_emoji_id=BTN_ICON_CANCEL),
                InlineKeyboardButton(text="Нет", callback_data=f"admin_country:{country_id}", icon_custom_emoji_id=BTN_ICON_BACK),
            ],
        ]
    )


def country_select_kb(country_rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    rows = list(country_rows)
    rows.append([InlineKeyboardButton(text="Отменить", callback_data="cancel_flow:admin_home", icon_custom_emoji_id=BTN_ICON_CANCEL)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_stock_list_kb(product_rows: list[list[InlineKeyboardButton]], *, page: int, total_pages: int, status: str) -> InlineKeyboardMarkup:
    prefix = f"admin_stock_{status}"
    rows = list(product_rows)
    nav = []
    if total_pages > 1:
        if page > 0:
            nav.append(InlineKeyboardButton(text="←", callback_data=f"{prefix}_{page-1}"))
        nav.append(InlineKeyboardButton(text=f"{page+1}/{max(total_pages, 1)}", callback_data="noop"))
        if page + 1 < total_pages:
            nav.append(InlineKeyboardButton(text="→", callback_data=f"{prefix}_{page+1}"))
        rows.append(nav)
    if status == "available":
        rows.append([InlineKeyboardButton(text="Проданные", callback_data="admin_stock_sold_list")])
    else:
        rows.append([InlineKeyboardButton(text="Доступные", callback_data="admin_stock_catalog")])
    rows.append([InlineKeyboardButton(text="Назад", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_product_kb(product_id: int, *, removable: bool, back_callback: str) -> InlineKeyboardMarkup:
    rows = []
    if removable:
        rows.append([InlineKeyboardButton(text="Удалить товар", callback_data=f"admin_remove_{product_id}")])
    rows.append([InlineKeyboardButton(text="Назад", callback_data=back_callback, icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def cancel_flow_kb(back_callback: str = "admin_home") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Отменить", callback_data=f"cancel_flow:{back_callback}", icon_custom_emoji_id=BTN_ICON_CANCEL)]]
    )


def proxy_menu_kb(has_proxy: bool) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text="Установить / Заменить", callback_data="admin_proxy_set")]]
    if has_proxy:
        rows.append([InlineKeyboardButton(text="Проверить прокси", callback_data="admin_proxy_check")])
        rows.append([InlineKeyboardButton(text="Удалить прокси", callback_data="admin_proxy_clear")])
    rows.append([InlineKeyboardButton(text="Назад", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def country_proxy_menu_kb(country_id: int, has_proxy: bool) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text="Установить / Заменить", callback_data=f"admin_country_proxy_set:{country_id}")]]
    if has_proxy:
        rows.append([InlineKeyboardButton(text="Проверить прокси", callback_data=f"admin_country_proxy_check:{country_id}")])
        rows.append([InlineKeyboardButton(text="Удалить прокси страны", callback_data=f"admin_country_proxy_clear:{country_id}")])
    rows.append([InlineKeyboardButton(text="Назад", callback_data=f"admin_country:{country_id}", icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def code_keypad_kb(can_submit: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(text="1", callback_data="code_digit:1"),
            InlineKeyboardButton(text="2", callback_data="code_digit:2"),
            InlineKeyboardButton(text="3", callback_data="code_digit:3"),
        ],
        [
            InlineKeyboardButton(text="4", callback_data="code_digit:4"),
            InlineKeyboardButton(text="5", callback_data="code_digit:5"),
            InlineKeyboardButton(text="6", callback_data="code_digit:6"),
        ],
        [
            InlineKeyboardButton(text="7", callback_data="code_digit:7"),
            InlineKeyboardButton(text="8", callback_data="code_digit:8"),
            InlineKeyboardButton(text="9", callback_data="code_digit:9"),
        ],
        [InlineKeyboardButton(text="0", callback_data="code_digit:0")],
        [
            InlineKeyboardButton(text="Стереть", callback_data="code_backspace"),
            InlineKeyboardButton(text="Очистить", callback_data="code_clear"),
        ],
    ]
    if can_submit:
        rows.append([InlineKeyboardButton(text="Отправить", callback_data="code_submit")])
    rows.append([InlineKeyboardButton(text="Отменить", callback_data="cancel_flow:admin_home", icon_custom_emoji_id=BTN_ICON_CANCEL)])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def purchase_waiting_kb(product_id: int, back_callback: str) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text="Получить к0d", callback_data=f"request_code:{product_id}")]]
    file_buttons = []
    if settings.delivery_session_enabled:
        file_buttons.append(InlineKeyboardButton(text="session+json", callback_data=f"user_download_session:{product_id}"))
    if settings.delivery_tdata_enabled:
        file_buttons.append(InlineKeyboardButton(text="tdata", callback_data=f"user_download_tdata:{product_id}"))
    if file_buttons:
        rows.append(file_buttons)
    if settings.show_video_guide and settings.video_guide_url:
        rows.append([InlineKeyboardButton(text="Видеогайд по входу", url=settings.video_guide_url)])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def verification_confirm_kb(product_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Да, я вошёл", callback_data=f"check_verification_confirm:{product_id}", icon_custom_emoji_id=BTN_ICON_CHECK)],
            [InlineKeyboardButton(text="Назад", callback_data=f"purchase_waiting:{product_id}", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )

def verification_kb(product_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Проверить еще раз", callback_data=f"check_verification:{product_id}")],
            [InlineKeyboardButton(text="В меню", callback_data="menu_home", icon_custom_emoji_id=BTN_ICON_HOME)],
        ]
    )


def code_received_kb(
    product_id: int,
    *,
    batch_id: str | None = None,
    page: int = 0,
    previous_purchase_id: int | None = None,
    next_purchase_id: int | None = None,
) -> InlineKeyboardMarkup:
    rows = []
    file_buttons = []
    if settings.delivery_session_enabled:
        file_buttons.append(InlineKeyboardButton(text="session+json", callback_data=f"user_download_session:{product_id}"))
    if settings.delivery_tdata_enabled:
        file_buttons.append(InlineKeyboardButton(text="tdata", callback_data=f"user_download_tdata:{product_id}"))
    if file_buttons:
        rows.append(file_buttons)
    if settings.show_video_guide and settings.video_guide_url:
        rows.append([InlineKeyboardButton(text="Видеогайд по входу", url=settings.video_guide_url)])
    code_callback = f"request_code:{product_id}:{batch_id}:{page}" if batch_id else f"request_code:{product_id}"
    rows.append([InlineKeyboardButton(text="Запросить к0d снова", callback_data=code_callback)])
    if batch_id and (previous_purchase_id is not None or next_purchase_id is not None):
        navigation = []
        if previous_purchase_id is not None:
            navigation.append(InlineKeyboardButton(text="←", callback_data=f"my_purchase:{previous_purchase_id}:{page}:{batch_id}"))
        if next_purchase_id is not None:
            navigation.append(InlineKeyboardButton(text="→", callback_data=f"my_purchase:{next_purchase_id}:{page}:{batch_id}"))
        rows.append(navigation)
    if batch_id:
        rows.append([InlineKeyboardButton(text="К заказу", callback_data=f"purchase_batch:{batch_id}:{page}", icon_custom_emoji_id=BTN_ICON_BACK)])
    if settings.support_url:
        rows.append([InlineKeyboardButton(text="Связаться с поддержкой", url=settings.support_url, icon_custom_emoji_id=BTN_ICON_SUPPORT)])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def stuck_products_kb(stuck_rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    rows = list(stuck_rows)
    rows.append([InlineKeyboardButton(text="Назад", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def subscription_kb(channel_url: str) -> InlineKeyboardMarkup:
    url = channel_url if channel_url.startswith("http") else f"https://t.me/{channel_url.lstrip('@')}"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Подписаться", url=url, icon_custom_emoji_id=BTN_ICON_TG_ACCOUNTS)],
            [InlineKeyboardButton(text="Подтвердить", callback_data="check_sub", icon_custom_emoji_id=BTN_ICON_CART_ADD)],
        ]
    )


def admin_countries_available_kb(country_rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    rows = list(country_rows)
    rows.append([InlineKeyboardButton(text="Назад", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_products_by_country_kb(product_rows: list[list[InlineKeyboardButton]], country: str, page: int, total_pages: int) -> InlineKeyboardMarkup:
    rows = list(product_rows)
    nav = []
    if total_pages > 1:
        if page > 0:
            nav.append(InlineKeyboardButton(text="←", callback_data=f"admin_stock_country:{country}:{page-1}"))
        nav.append(InlineKeyboardButton(text=f"{page+1}/{max(total_pages, 1)}", callback_data="noop"))
        if page + 1 < total_pages:
            nav.append(InlineKeyboardButton(text="→", callback_data=f"admin_stock_country:{country}:{page+1}"))
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="Назад", callback_data="admin_stock_catalog", icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_product_detail_kb(
    product_id: int,
    back_callback: str = "admin_stock_catalog",
    *,
    can_terminate_sessions: bool = False,
    can_fetch_code: bool = False,
    can_delete_permanently: bool = False,
) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="Проверка", callback_data=f"admin_verify_account:{product_id}")],
        [
            InlineKeyboardButton(text="session+json ZIP", callback_data=f"admin_download_session:{product_id}"),
            InlineKeyboardButton(text="tdata ZIP", callback_data=f"admin_download_tdata:{product_id}"),
            InlineKeyboardButton(text="Получить к0d", callback_data=f"admin_get_code:{product_id}"),
        ],
        [
            InlineKeyboardButton(text="Завершить все сессии", callback_data=f"admin_terminate_sessions_ask:{product_id}", icon_custom_emoji_id=BTN_ICON_CANCEL),
            InlineKeyboardButton(text="Очистить чаты", callback_data=f"admin_clean_chats_ask:{product_id}"),
        ],
        [
            InlineKeyboardButton(text="Снять с продажи", callback_data=f"admin_remove_{product_id}", style="danger"),
            InlineKeyboardButton(text="Удалить товар", callback_data=f"admin_hard_delete_ask:{product_id}", style="danger"),
        ],
        [InlineKeyboardButton(text="Назад", callback_data=back_callback, icon_custom_emoji_id=BTN_ICON_BACK)],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_hard_delete_step1_kb(product_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Продолжить удаление", callback_data=f"admin_hard_delete_step2:{product_id}", style="danger")],
            [InlineKeyboardButton(text="Назад", callback_data=f"admin_stock_product:{product_id}", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def admin_hard_delete_step2_kb(product_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Удалить навсегда", callback_data=f"admin_hard_delete_confirm:{product_id}", style="danger")],
            [InlineKeyboardButton(text="Назад", callback_data=f"admin_stock_product:{product_id}", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def admin_product_search_results_kb(product_rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    rows = list(product_rows)
    rows.append([InlineKeyboardButton(text="Новый поиск", callback_data="admin_product_search")])
    rows.append([InlineKeyboardButton(text="Назад", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_BACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_terminate_sessions_step1_kb(product_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Продолжить", callback_data=f"admin_terminate_sessions_step2:{product_id}", icon_custom_emoji_id=BTN_ICON_CANCEL)],
            [InlineKeyboardButton(text="Нет", callback_data=f"admin_stock_product:{product_id}", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def admin_terminate_sessions_step2_kb(product_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Да, завершить", callback_data=f"admin_terminate_sessions_confirm:{product_id}", icon_custom_emoji_id=BTN_ICON_CANCEL)],
            [InlineKeyboardButton(text="Нет", callback_data=f"admin_stock_product:{product_id}", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def admin_clean_chats_step1_kb(product_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Продолжить", callback_data=f"admin_clean_chats_step2:{product_id}", style="danger")],
            [InlineKeyboardButton(text="Назад", callback_data=f"admin_stock_product:{product_id}", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def admin_clean_chats_step2_kb(product_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Очистить чаты", callback_data=f"admin_clean_chats_confirm:{product_id}", style="danger")],
            [InlineKeyboardButton(text="Назад", callback_data=f"admin_stock_product:{product_id}", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def admin_clean_chats_result_kb(product_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Очистить ещё 40", callback_data=f"admin_clean_chats_step2:{product_id}", style="danger")],
            [InlineKeyboardButton(text="Назад к товару", callback_data=f"admin_stock_product:{product_id}", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def admin_claim_confirm_kb(product_id: int, back_callback: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Да, забрать", callback_data=f"admin_claim:{product_id}:{back_callback}", icon_custom_emoji_id=BTN_ICON_CHECK)],
            [InlineKeyboardButton(text="Нет", callback_data=back_callback, icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )


def terms_agreement_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Принять условия", callback_data="start_accept_terms")],
            [InlineKeyboardButton(text="Отклонить", callback_data="menu_home")],
        ]
    )

def admin_user_manage_kb(target_user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Покупки", callback_data=f"admin_user_purchases:{target_user_id}")],
            [InlineKeyboardButton(text="Пополнение баланса", callback_data=f"admin_user_topup:{target_user_id}")],
            [InlineKeyboardButton(text="Обнулить баланс", callback_data=f"admin_user_reset:{target_user_id}")],
            [InlineKeyboardButton(text="Новый поиск", callback_data="admin_user_search")],
            [InlineKeyboardButton(text="Назад", callback_data="admin_home", icon_custom_emoji_id=BTN_ICON_BACK)],
        ]
    )
