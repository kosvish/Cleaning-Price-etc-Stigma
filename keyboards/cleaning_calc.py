from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters.callback_data import CallbackData
from config import RATES, ADDONS, DRY_CLEANING, TYPE_NAMES


class CalcCallback(CallbackData, prefix="calc"):
    action: str
    value: str = ""


def kb_start():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🧹 Поддерживающая ({RATES['maintenance']}р/м²)",
                              callback_data=CalcCallback(action="type", value="maintenance").pack())],
        [InlineKeyboardButton(text=f"✨ Генеральная ({RATES['general']}р/м²)",
                              callback_data=CalcCallback(action="type", value="general").pack())],
        [InlineKeyboardButton(text=f"🏗 После ремонта ({RATES['renovation']}р/м²)",
                              callback_data=CalcCallback(action="type", value="renovation").pack())]
    ])


def kb_addons(selected: list):
    kb = []
    for key, data in ADDONS.items():
        mark = "✅" if key in selected else "⬜️"
        text = f"{mark} {data['name']} (+{data['price']}р)"
        kb.append(
            [InlineKeyboardButton(text=text, callback_data=CalcCallback(action="toggle_addon", value=key).pack())])

    kb.append(
        [InlineKeyboardButton(text="➡️ Далее (Химчистка) ➡️", callback_data=CalcCallback(action="next_dry").pack())])
    return InlineKeyboardMarkup(inline_keyboard=kb)


# --- ИЗМЕНЕНИЯ ЗДЕСЬ (Красивые кнопки химчистки) ---
def kb_dry(counts: dict):
    kb = []
    for key, data in DRY_CLEANING.items():
        count = counts.get(key, 0)

        # Строка 1: Название и счетчик (на всю ширину)
        # Пример: "🛋 Диван (1 место): 2 шт"
        status_text = f"{data['name']}: {count} шт"
        kb.append([InlineKeyboardButton(text=status_text, callback_data="ignore")])

        # Строка 2: Кнопки управления (- и +)
        kb.append([
            InlineKeyboardButton(text="➖ Убрать", callback_data=CalcCallback(action="dry_minus", value=key).pack()),
            InlineKeyboardButton(text="➕ Добавить", callback_data=CalcCallback(action="dry_plus", value=key).pack())
        ])

    kb.append([InlineKeyboardButton(text="➡️ Далее (Сверх тарифа) ➡️",
                                    callback_data=CalcCallback(action="next_custom").pack())])
    return InlineKeyboardMarkup(inline_keyboard=kb)


# ----------------------------------------------------

def kb_skip_custom():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏁 Рассчитать итог", callback_data=CalcCallback(action="finish").pack())]
    ])


def kb_restart():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Новый расчет", callback_data=CalcCallback(action="restart").pack())]
    ])