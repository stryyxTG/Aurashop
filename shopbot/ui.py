"""Shared navigation screens. The persistent catalog is in catalog_ui.py."""
from dataclasses import dataclass, field
from decimal import Decimal
from html import escape


@dataclass(frozen=True)
class Button:
    text: str
    action: str = ''
    style: str = ''
    url: str = ''


@dataclass(frozen=True)
class Screen:
    text: str
    rows: list[list[Button]]
    input_hint: str = ""
    document_text: str = ''


@dataclass
class PreviewState:
    cart: dict[str, int] = field(default_factory=dict)


DEMO_NOTE = '\n\n<i>Тестовая версия · оплата и выдача пока недоступны.</i>'


def money(value) -> str:
    number = format(Decimal(str(value)), 'f')
    if '.' in number:
        number = number.rstrip('0').rstrip('.')
    return '$' + number


def button(text, action, style=''):
    return Button(text, action, style)


def back(action='home', text='‹ Назад'):
    return [button(text, action)]


def render(action: str, state: PreviewState, *, name='Aura Shop', admin=False, support_url='', stock=0) -> Screen:
    parts = action.split(':')
    route = parts[0]
    rows = []
    if route == 'home':
        text = (f'<b>{escape(name)}</b>\nМагазин Telegram-аккаунтов\n\n'
                '<blockquote>Выберите аккаунт, оформите покупку\nи получите всё необходимое в одном месте.</blockquote>\n\n'
                f'<b>Баланс</b>  $0\n<b>Аккаунтов в наличии</b>  {stock}')
        rows = [[button('🛍 Купить аккаунты', 'buy', 'primary')],
                [button('💰 Мой баланс', 'wallet'), button('🛒 Корзина', 'cart')],
                [button('📦 Мои покупки', 'purchases'), button('🎁 Рефералы', 'referrals')],
                [button('📖 Информация', 'info'), button('💬 Поддержка', 'support')]]
        if admin:
            rows.append([button('⚙ Управление магазином', 'admin')])
    elif route in {'cart', 'remove', 'clear', 'checkout'}:
        state.cart.clear()
        text = '<b>Ваша корзина</b>\n\nПока здесь пусто.\nДобавление аккаунтов и оформление заказа подключим после загрузки товаров.'
        rows = [[button('Купить аккаунты', 'buy', 'primary')], back(text='‹ В главное меню')]
    elif route == 'wallet':
        text = '<b>Мой баланс</b>\n\nДоступно: <b>$0</b>\n\nПополните баланс, чтобы оплачивать покупки в магазине.'
        rows = [[button('＋ Пополнить баланс', 'topup', 'success')],
                [button('История операций', 'transactions')], back(text='‹ В главное меню')]
    elif route == 'transactions':
        text = '<b>История операций</b>\n\nОпераций пока нет.\nЗдесь появятся пополнения, покупки и возвраты.'
        rows = [back('wallet')]
    elif route == 'topup':
        text = '<b>Пополнить баланс</b>\n\nВыберите удобный способ оплаты.'
        rows = [[button('🇷🇺 Российская карта', 'payment:ru')], [button('🇺🇦 Украинская карта', 'payment:ua')],
                [button('Crypto Bot', 'payment:crypto'), button('Heleket', 'payment:heleket')], back('wallet')]
    elif route == 'payment' and len(parts) == 2:
        labels = {'ru': 'Российская карта', 'ua': 'Украинская карта', 'crypto': 'Crypto Bot', 'heleket': 'Heleket'}
        text = f'<b>{escape(labels.get(parts[1], "Пополнение"))}</b>\n\nВыберите сумму для просмотра следующего экрана.'
        rows = [[button('$5', f'amount:{parts[1]}:5'), button('$10', f'amount:{parts[1]}:10'), button('$25', f'amount:{parts[1]}:25')], back('topup')]
    elif route == 'amount' and len(parts) == 3 and parts[2] in {'5', '10', '25'}:
        text = f'<b>Пополнение баланса</b>\n\nК зачислению: <b>${parts[2]}</b>\n\n<blockquote>Так будет выглядеть экран оплаты. Настоящие счета в предпросмотре не создаются.</blockquote>'
        rows = [[button('Перейти к оплате', 'notice:payment', 'primary')], back(f'payment:{parts[1]}')]
    elif route in {'purchases', 'purchase'}:
        text = '<b>Мои покупки</b>\n\nПокупок пока нет.\nЗдесь появятся заказы и способы получения аккаунтов.'
        rows = [[button('Купить аккаунты', 'buy', 'primary')], back(text='‹ В главное меню')]
    elif route == 'referrals':
        text = ('<b>Реферальная программа</b>\n\nПриглашайте друзей и получайте вознаграждение за их покупки.\n\n'
                'Приглашено: <b>0</b>\nНачислено: <b>$0</b>\nДоступно к выводу: <b>$0</b>')
        rows = [[button('Моя ссылка', 'notice:referral')], [button('История начислений', 'notice:referral')], back(text='‹ В главное меню')]
    elif route == 'info':
        text = '<b>Информация</b>\n\nВсё, что поможет с покупкой и входом в аккаунт.'
        rows = [[button('Как купить', 'guide')], [button('Условия покупки', 'rules')],
                [button('Отзывы', 'notice:reviews')], back(text='‹ В главное меню')]
    elif route == 'guide':
        text = ('<b>Как купить аккаунт</b>\n\n1. Выберите страну и отдел.\n2. Добавьте нужное количество в корзину.\n'
                '3. Пополните баланс и подтвердите заказ.\n4. Откройте «Мои покупки» и получите код или файлы.')
        rows = [back('info')]
    elif route == 'rules':
        text = '<b>Условия покупки</b>\n\n<blockquote>Здесь разместим согласованные условия магазина аккаунтов.</blockquote>'
        rows = [back('info')]
    elif route == 'support':
        text = '<b>Поддержка</b>\n\nПоможем с оплатой, получением аккаунта и вопросами по заказу.\n\nЕсли вопрос по покупке — укажите номер заказа.'
        rows = [[Button('Написать в поддержку', url=support_url)] if support_url else [button('Написать в поддержку', 'notice:support')], back(text='‹ В главное меню')]
    elif route == 'admin' and admin:
        text = '<b>Управление магазином</b>\n\nВыберите раздел.'
        rows = [[button('Товары', 'manage:products'), button('Загрузка аккаунтов', 'manage:upload')],
                [button('Заказы', 'manage:orders'), button('Платежи', 'manage:payments')],
                [button('Пользователи', 'manage:users'), button('Рефералы', 'manage:referrals')],
                [button('Операции', 'manage:operations'), button('Настройки', 'manage:settings')], back(text='‹ В главное меню')]
    elif route == 'manage' and admin and len(parts) == 2:
        sections = {
            'products': ('Товары', [('Страны и отделы', 'buy'), ('Добавить страну', 'notice:admin'), ('Цены и описания', 'notice:admin')]),
            'upload': ('Загрузка аккаунтов', [('Загрузить Session + JSON', 'notice:upload'), ('История загрузок', 'notice:admin')]),
            'orders': ('Заказы', [('Все заказы', 'purchases'), ('Найти заказ', 'notice:admin')]),
            'payments': ('Платежи', [('Пополнения', 'notice:admin'), ('Чеки на проверке', 'notice:admin')]),
            'users': ('Пользователи', [('Найти пользователя', 'notice:admin'), ('Изменить баланс', 'notice:admin')]),
            'referrals': ('Рефералы', [('Начисления', 'notice:admin'), ('Заявки на вывод', 'notice:admin')]),
            'operations': ('Операции', [('Текущие проверки', 'notice:admin'), ('Ошибки и повтор', 'notice:admin')]),
            'settings': ('Настройки', [('Оформление', 'notice:admin'), ('Платёжные системы', 'notice:admin'), ('Прокси', 'notice:admin'), ('Поддержка и ссылки', 'notice:admin')]),
        }
        title, actions = sections.get(parts[1], ('Управление', []))
        text = f'<b>{title}</b>\n\nПредпросмотр раздела админки.'
        rows = [[button(label, target)] for label, target in actions] + [back('admin')]
    else:
        return render('home', state, name=name, admin=admin, support_url=support_url, stock=stock)
    return Screen(text + DEMO_NOTE, rows)


def notice(action):
    if action == 'notice:quantity':
        return 'Количество меняется кнопками − и +.'
    return 'Это предпросмотр интерфейса. Действие пока не подключено.'
