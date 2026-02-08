from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters.callback_data import CallbackData
from config import RATES, ADDONS, DRY_CLEANING, TYPE_NAMES, GIFTS, DRY_CATS


class CalcCallback(CallbackData, prefix="calc"):
    action: str
    value: str = ""


def btn_back():
    return InlineKeyboardButton(text="🔙 Назад", callback_data=CalcCallback(action="back").pack())


def kb_main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🧽 Клининг (Уборка)",
                                 callback_data=CalcCallback(action="mode", value="cleaning").pack()),
            InlineKeyboardButton(text="🛋 Только химчистка",
                                 callback_data=CalcCallback(action="mode", value="dry_only").pack())
        ]
    ])


def kb_cleaning_types():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🧹 Поддерживающая ({RATES['maintenance']}р/м²)",
                              callback_data=CalcCallback(action="type", value="maintenance").pack())],
        [InlineKeyboardButton(text=f"✨ Генеральная ({RATES['general']}р/м²)",
                              callback_data=CalcCallback(action="type", value="general").pack())],
        [InlineKeyboardButton(text=f"🏗 После ремонта ({RATES['renovation']}р/м²)",
                              callback_data=CalcCallback(action="type", value="renovation").pack())],
        [btn_back()]
    ])


def kb_addons(selected: list, is_editing: bool = False):
    kb = []
    for key, data in ADDONS.items():
        mark = "✅" if key in selected else "⬜️"
        text = f"{mark} {data['name']} (+{data['price']}р)"
        kb.append(
            [InlineKeyboardButton(text=text, callback_data=CalcCallback(action="toggle_addon", value=key).pack())])

    # Кнопка ведет к категориям химчистки
    if is_editing:
        btn_next = InlineKeyboardButton(text="💾 Сохранить", callback_data=CalcCallback(action="next_dry_cats").pack())
    else:
        btn_next = InlineKeyboardButton(text="➡️ Далее (Химчистка)",
                                        callback_data=CalcCallback(action="next_dry_cats").pack())

    kb.append([btn_next])
    kb.append([btn_back()])
    return InlineKeyboardMarkup(inline_keyboard=kb)


# --- НОВЫЙ БЛОК ХИМЧИСТКИ ---

# 1. Меню КАТЕГОРИЙ (Диваны, Матрасы...)
def kb_dry_categories(current_counts: dict, is_editing: bool = False):
    kb = []

    for cat_key, cat_name in DRY_CATS.items():
        # Считаем, сколько вещей выбрано в этой категории
        count_in_cat = 0
        for item_key, count in current_counts.items():
            if DRY_CLEANING[item_key]['cat'] == cat_key:
                count_in_cat += count

        # Если что-то выбрано, пишем в скобках (2)
        label = cat_name
        if count_in_cat > 0:
            label += f" ({count_in_cat})"

        kb.append(
            [InlineKeyboardButton(text=label, callback_data=CalcCallback(action="open_cat", value=cat_key).pack())])

    # Кнопка "Далее" (к кастому)
    if is_editing:
        btn_next = InlineKeyboardButton(text="💾 Сохранить", callback_data=CalcCallback(action="next_custom").pack())
    else:
        btn_next = InlineKeyboardButton(text="➡️ Далее (Сверх тарифа)",
                                        callback_data=CalcCallback(action="next_custom").pack())

    kb.append([btn_next])
    kb.append([btn_back()])  # Назад
    return InlineKeyboardMarkup(inline_keyboard=kb)


# 2. Меню ПОЗИЦИЙ внутри категории
def kb_dry_items(category_key: str, counts: dict):
    kb = []

    # Фильтруем услуги, показываем только из этой категории
    for key, data in DRY_CLEANING.items():
        if data['cat'] == category_key:
            count = counts.get(key, 0)
            status_text = f"{data['name']} ({data['price']}р): {count} шт"
            kb.append([InlineKeyboardButton(text=status_text, callback_data="ignore")])
            kb.append([
                InlineKeyboardButton(text="➖", callback_data=CalcCallback(action="dry_minus", value=key).pack()),
                InlineKeyboardButton(text="➕", callback_data=CalcCallback(action="dry_plus", value=key).pack())
            ])

    # Кнопка возврата к списку категорий
    kb.append([InlineKeyboardButton(text="🔙 К категориям", callback_data=CalcCallback(action="back_to_cats").pack())])
    return InlineKeyboardMarkup(inline_keyboard=kb)


# -----------------------------

def kb_custom_step(is_editing: bool = False):
    if is_editing:
        text_btn = "💾 Сохранить"
    else:
        text_btn = "➡️ Пропустить / Далее"

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=text_btn, callback_data=CalcCallback(action="go_gift").pack())],
        [btn_back()]
    ])


def kb_gifts(selected_gift: str, is_editing: bool = False):
    kb = []
    for key, name in GIFTS.items():
        mark = "✅" if key == selected_gift else "🎁"
        kb.append([InlineKeyboardButton(text=f"{mark} {name}",
                                        callback_data=CalcCallback(action="select_gift", value=key).pack())])

    if selected_gift:
        if is_editing:
            kb.append(
                [InlineKeyboardButton(text="💾 Сохранить", callback_data=CalcCallback(action="go_discount").pack())])
        else:
            kb.append([InlineKeyboardButton(text="➡️ Перейти к скидке",
                                            callback_data=CalcCallback(action="go_discount").pack())])

    kb.append([btn_back()])
    return InlineKeyboardMarkup(inline_keyboard=kb)


def kb_discount_back():
    return InlineKeyboardMarkup(inline_keyboard=[[btn_back()]])


def kb_preview(mode: str):
    kb = []
    if mode == 'cleaning':
        kb.append([
            InlineKeyboardButton(text="✏️ Тип уборки", callback_data=CalcCallback(action="edit", value="type").pack()),
            InlineKeyboardButton(text="✏️ Площадь", callback_data=CalcCallback(action="edit", value="area").pack())
        ])
        kb.append([
            InlineKeyboardButton(text="✏️ Доп. услуги",
                                 callback_data=CalcCallback(action="edit", value="addons").pack())
        ])

    # Кнопка теперь ведет в меню категорий
    kb.append([
        InlineKeyboardButton(text="✏️ Химчистка", callback_data=CalcCallback(action="edit", value="dry_cats").pack()),
        InlineKeyboardButton(text="✏️ Сверх тарифа", callback_data=CalcCallback(action="edit", value="custom").pack())
    ])

    kb.append([
        InlineKeyboardButton(text="✏️ Скидка", callback_data=CalcCallback(action="edit", value="discount").pack()),
        InlineKeyboardButton(text="✏️ Подарок", callback_data=CalcCallback(action="edit", value="gift").pack())
    ])

    kb.append(
        [InlineKeyboardButton(text="✅ ОТПРАВИТЬ КЛИЕНТУ", callback_data=CalcCallback(action="final_confirm").pack())])
    kb.append([InlineKeyboardButton(text="❌ Отмена / Меню", callback_data=CalcCallback(action="restart").pack())])
    return InlineKeyboardMarkup(inline_keyboard=kb)


def kb_restart():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 В главное меню", callback_data=CalcCallback(action="restart").pack())]
    ])