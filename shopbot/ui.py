"""Shared screens for Telegram and the local preview. No business operations."""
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


@dataclass
class PreviewState:
    cart: dict[str, int] = field(default_factory=dict)


COUNTRIES = {'us': ('🇺🇸', 'США'), 'gb': ('🇬🇧', 'Великобритания'), 'de': ('🇩🇪', 'Германия')}
PRODUCTS = {
    'us_standard': dict(country='us', title='Стандарт', price='1.5', stock=24,
                        description='Аккаунты для личного использования.\nSession + JSON, TData и получение кода.'),
    'us_premium': dict(country='us', title='С Premium', price='4.9', stock=8,
                       description='Пример отдела аккаунтов с Premium.\nПодробные условия будут в описании товара.'),
    'gb_standard': dict(country='gb', title='Стандарт', price='2.2', stock=16,
                        description='Аккаунты Великобритании.\nВыберите удобный способ получения после покупки.'),
    'de_standard': dict(country='de', title='Стандарт', price='2.5', stock=12,
                        description='Аккаунты Германии.\nФайлы и кнопка получения кода — в истории покупки.'),
}
DEMO_NOTE = '\n\n<i>Предпросмотр · товары и заказы демонстрационные.</i>'


def money(value) -> str:
    number = format(Decimal(str(value)), 'f')
    if '.' in number:
        number = number.rstrip('0').rstrip('.')
    return '$' + number


def button(text, action, style=''):
    return Button(text, action, style)


def back(action='home', text='‹ Назад'):
    return [button(text, action)]


def product_name(product):
    flag, country = COUNTRIES[product['country']]
    return f"{flag} {country} · {product['title']}"


def render(action: str, state: PreviewState, *, name='Aura Shop', admin=False, support_url='') -> Screen:
    parts = action.split(':')
    route = parts[0]
    rows = []
    if route == 'home':
        text = (f'<b>{escape(name)}</b>\nМагазин Telegram-аккаунтов\n\n'
                '<blockquote>Выберите аккаунт, оформите покупку\nи получите всё необходимое в одном месте.</blockquote>\n\n'
                '<b>Баланс</b>  $0\n<b>Аккаунтов в наличии</b>  60')
        rows = [[button('🛍 Купить аккаунты', 'buy', 'primary')],
                [button('💰 Мой баланс', 'wallet'), button('🛒 Корзина', 'cart')],
                [button('📦 Мои покупки', 'purchases'), button('🎁 Рефералы', 'referrals')],
                [button('📖 Информация', 'info'), button('💬 Поддержка', 'support')]]
        if admin:
            rows.append([button('⚙ Управление магазином', 'admin')])
    elif route == 'buy':
        text = '<b>Купить аккаунты</b>\n\nВыберите страну.\nВнутри — доступные отделы и цены.'
        for code, (flag, country) in COUNTRIES.items():
            count = sum(p['stock'] for p in PRODUCTS.values() if p['country'] == code)
            rows.append([button(f'{flag} {country}   ·   {count} шт.', f'country:{code}')])
        rows.append(back(text='‹ В главное меню'))
    elif route == 'country' and len(parts) == 2 and parts[1] in COUNTRIES:
        code = parts[1]
        flag, country = COUNTRIES[code]
        text = f'<b>{flag} {country}</b>\n\nВыберите подходящий отдел.'
        rows = [[button(f"{p['title']}   ·   {money(p['price'])}   ·   {p['stock']} шт.", f'product:{key}:1')]
                for key, p in PRODUCTS.items() if p['country'] == code]
        rows.append(back('buy', '‹ Все страны'))
    elif route in {'product', 'add'} and len(parts) == 3 and parts[1] in PRODUCTS:
        key, product = parts[1], PRODUCTS[parts[1]]
        try:
            quantity = max(1, min(product['stock'], int(parts[2])))
        except ValueError:
            quantity = 1
        if route == 'add':
            state.cart[key] = min(product['stock'], state.cart.get(key, 0) + quantity)
            return render('cart', state, name=name, admin=admin, support_url=support_url)
        total = Decimal(product['price']) * quantity
        text = (f'<b>{escape(product_name(product))}</b>\n\n'
                f"<blockquote>{escape(product['description'])}</blockquote>\n\n"
                f"Цена за аккаунт: <b>{money(product['price'])}</b>\n"
                f"В наличии: <b>{product['stock']} шт.</b>\n\n"
                f'Количество: <b>{quantity}</b>\nИтого: <b>{money(total)}</b>')
        rows = [[button('−', f'product:{key}:{max(1, quantity - 1)}'),
                 button(f'{quantity} шт.', 'notice:quantity'),
                 button('+', f'product:{key}:{min(product["stock"], quantity + 1)}')],
                [button(f'Добавить в корзину · {money(total)}', f'add:{key}:{quantity}', 'primary')],
                [button('🛒 Перейти в корзину', 'cart')], back(f'country:{product["country"]}')]
    elif route in {'cart', 'remove', 'clear', 'checkout'}:
        if route == 'remove' and len(parts) == 2:
            state.cart.pop(parts[1], None)
        elif route == 'clear':
            state.cart.clear()
        if not state.cart:
            text = '<b>Ваша корзина</b>\n\nПока здесь пусто.\nВыберите страну и добавьте подходящие аккаунты.'
            rows = [[button('Купить аккаунты', 'buy', 'primary')], back(text='‹ В главное меню')]
        else:
            total = sum(Decimal(PRODUCTS[key]['price']) * count for key, count in state.cart.items())
            lines = [f"{escape(product_name(PRODUCTS[key]))}\n{count} шт. × {money(PRODUCTS[key]['price'])} = <b>{money(Decimal(PRODUCTS[key]['price']) * count)}</b>"
                     for key, count in state.cart.items()]
            text = ('<b>Подтверждение покупки</b>' if route == 'checkout' else '<b>Ваша корзина</b>')
            text += '\n\n' + '\n\n'.join(lines) + f'\n\nИтого: <b>{money(total)}</b>\nВаш баланс: <b>$0</b>'
            if route == 'checkout':
                text += '\n\n<blockquote>Здесь будет подтверждение заказа перед списанием баланса.</blockquote>'
                rows = [[button('Подтвердить покупку', 'notice:purchase', 'primary')],
                        [button('Пополнить баланс', 'topup', 'success')], back('cart')]
            else:
                rows = [[button(f'Оформить заказ · {money(total)}', 'checkout', 'primary')]]
                rows += [[button(f"Убрать · {PRODUCTS[key]['title']}", f'remove:{key}')] for key in state.cart]
                rows += [[button('Продолжить покупки', 'buy')], [button('Очистить корзину', 'clear', 'danger')], back(text='‹ В главное меню')]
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
    elif route == 'purchases':
        text = '<b>Мои покупки</b>\n\nПример истории заказов.\nОткройте покупку, чтобы посмотреть варианты получения.'
        rows = [[button('Заказ №1001 · 🇺🇸 США · $1.5', 'purchase:1001')], back(text='‹ В главное меню')]
    elif route == 'purchase':
        text = ('<b>Заказ №1001</b>\n\n🇺🇸 США · Стандарт\nНомер: <code>+1 ••• ••• 6024</code>\n'
                'Стоимость: <b>$1.5</b>\n\nВыберите способ получения аккаунта.')
        rows = [[button('Получить код', 'notice:code', 'primary')],
                [button('Session + JSON', 'notice:file'), button('TData', 'notice:file')],
                [button('Помощь с покупкой', 'support')], back('purchases')]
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
        return render('home', state, name=name, admin=admin, support_url=support_url)
    return Screen(text + DEMO_NOTE, rows)


def notice(action):
    if action == 'notice:quantity':
        return 'Количество меняется кнопками − и +.'
    return 'Это предпросмотр интерфейса. Действие пока не подключено.'
