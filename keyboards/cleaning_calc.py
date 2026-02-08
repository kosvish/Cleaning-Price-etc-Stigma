from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters.callback_data import CallbackData
from config import RATES, ADDONS, DRY_CLEANING, TYPE_NAMES, GIFTS


class CalcCallback(CallbackData, prefix="calc"):
    action: str
    value: str = ""


# --- ВСПОМОГАТЕЛЬНАЯ: Кнопка Назад ---
def btn_back():
    return InlineKeyboardButton(text="🔙 Назад", callback_data=CalcCallback(action="back").pack())


# 1. ГЛАВНОЕ МЕНЮ
def kb_main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🧽 Клининг (Уборка)",
                                 callback_data=CalcCallback(action="mode", value="cleaning").pack()),
            InlineKeyboardButton(text="🛋 Только химчистка",
                                 callback_data=CalcCallback(action="mode", value="dry_only").pack())
        ]
    ])


# 2. ТИПЫ УБОРКИ
def kb_cleaning_types():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🧹 Поддерживающая ({RATES['maintenance']}р/м²)",
                              callback_data=CalcCallback(action="type", value="maintenance").pack())],
        [InlineKeyboardButton(text=f"✨ Генеральная ({RATES['general']}р/м²)",
                              callback_data=CalcCallback(action="type", value="general").pack())],
        [InlineKeyboardButton(text=f"🏗 После ремонта ({RATES['renovation']}р/м²)",
                              callback_data=CalcCallback(action="type", value="renovation").pack())],
        [btn_back()]  # <--- Назад
    ])


# 3. ДОПЫ
def kb_addons(selected: list, is_editing: bool = False):
    kb = []
    for key, data in ADDONS.items():
        mark = "✅" if key in selected else "⬜️"
        text = f"{mark} {data['name']} (+{data['price']}р)"
        kb.append(
            [InlineKeyboardButton(text=text, callback_data=CalcCallback(action="toggle_addon", value=key).pack())])

    # Кнопка Далее / Сохранить
    if is_editing:
        btn_next = InlineKeyboardButton(text="💾 Сохранить", callback_data=CalcCallback(action="next_dry").pack())
    else:
        btn_next = InlineKeyboardButton(text="➡️ Далее (Химчистка)",
                                        callback_data=CalcCallback(action="next_dry").pack())

    kb.append([btn_next])

    # Кнопка Назад (если редактируем - кнопка ведет в превью, логика в хендлере)
    kb.append([btn_back()])
    return InlineKeyboardMarkup(inline_keyboard=kb)


# 4. ХИМЧИСТКА
def kb_dry(counts: dict, is_editing: bool = False):
    kb = []
    for key, data in DRY_CLEANING.items():
        count = counts.get(key, 0)
        status_text = f"{data['name']} ({data['price']}р): {count} шт"
        kb.append([InlineKeyboardButton(text=status_text, callback_data="ignore")])
        kb.append([
            InlineKeyboardButton(text="➖ Меньше", callback_data=CalcCallback(action="dry_minus", value=key).pack()),
            InlineKeyboardButton(text="➕ Больше", callback_data=CalcCallback(action="dry_plus", value=key).pack())
        ])

    if is_editing:
        btn_next = InlineKeyboardButton(text="💾 Сохранить", callback_data=CalcCallback(action="next_custom").pack())
    else:
        btn_next = InlineKeyboardButton(text="➡️ Далее (Сверх тарифа)",
                                        callback_data=CalcCallback(action="next_custom").pack())

    kb.append([btn_next])
    kb.append([btn_back()])  # <--- Назад
    return InlineKeyboardMarkup(inline_keyboard=kb)


# 5. КАСТОМ (СВЕРХ ТАРИФА)
def kb_custom_step(is_editing: bool = False):
    if is_editing:
        text_btn = "💾 Сохранить"
    else:
        text_btn = "➡️ Пропустить / Далее"

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=text_btn, callback_data=CalcCallback(action="go_gift").pack())],
        [btn_back()]  # <--- Назад
    ])


# 6. ПОДАРКИ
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

    kb.append([btn_back()])  # <--- Назад
    return InlineKeyboardMarkup(inline_keyboard=kb)


# 7. СКИДКА (Только кнопка Назад, т.к. ввод текстом)
def kb_discount_back():
    return InlineKeyboardMarkup(inline_keyboard=[[btn_back()]])


# 8. ПРЕВЬЮ (ДИНАМИЧЕСКОЕ)
def kb_preview(mode: str):
    kb = []

    # Блок Уборки (только если режим cleaning)
    if mode == 'cleaning':
        kb.append([
            InlineKeyboardButton(text="✏️ Тип уборки", callback_data=CalcCallback(action="edit", value="type").pack()),
            InlineKeyboardButton(text="✏️ Площадь", callback_data=CalcCallback(action="edit", value="area").pack())
        ])
        kb.append([
            InlineKeyboardButton(text="✏️ Доп. услуги",
                                 callback_data=CalcCallback(action="edit", value="addons").pack())
        ])

    # Блок Химчистки и Кастома (есть всегда)
    kb.append([
        InlineKeyboardButton(text="✏️ Химчистка", callback_data=CalcCallback(action="edit", value="dry").pack()),
        InlineKeyboardButton(text="✏️ Сверх тарифа", callback_data=CalcCallback(action="edit", value="custom").pack())
    ])

    # Блок Финансов (есть всегда)
    kb.append([
        InlineKeyboardButton(text="✏️ Скидка", callback_data=CalcCallback(action="edit", value="discount").pack()),
        InlineKeyboardButton(text="✏️ Подарок", callback_data=CalcCallback(action="edit", value="gift").pack())
    ])

    # Финал
    kb.append(
        [InlineKeyboardButton(text="✅ ОТПРАВИТЬ КЛИЕНТУ", callback_data=CalcCallback(action="final_confirm").pack())])

    # Назад в начало (сброс)
    kb.append([InlineKeyboardButton(text="❌ Отмена / Меню", callback_data=CalcCallback(action="restart").pack())])

    return InlineKeyboardMarkup(inline_keyboard=kb)


# 9. РЕСТАРТ
def kb_restart():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 В главное меню", callback_data=CalcCallback(action="restart").pack())]
    ])