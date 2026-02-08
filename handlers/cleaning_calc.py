import re
from aiogram import Router, F, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery

from config import RATES, ADDONS, DRY_CLEANING, CLEANING_DESCRIPTIONS, TYPE_NAMES, GIFTS, DRY_CLEANING_INTRO, DRY_CATS
from keyboards.cleaning_calc import (
    kb_main_menu, kb_cleaning_types, kb_addons, kb_dry_categories, kb_dry_items, kb_custom_step,
    kb_gifts, kb_preview, kb_discount_back, kb_restart, CalcCallback
)

router = Router()


class CalcState(StatesGroup):
    choosing_mode = State()
    choosing_type = State()
    area_input = State()
    addons_select = State()

    dry_categories = State()  # Выбор категории (Диваны/Ковры)
    dry_items = State()  # Выбор конкретной услуги (+/-)

    custom_input = State()
    gift_select = State()
    discount_input = State()
    confirmation = State()


# --- ГЕНЕРАЦИЯ ТЕКСТА (Без изменений, просто копируем) ---
# === ГЕНЕРАЦИЯ ПРОДАЮЩЕГО ТЕКСТА ===
def generate_receipt_text(data: dict) -> str:
    mode = data.get('mode')
    discount_amount = data.get('discount', 0)

    # 1. Считаем математику
    real_total = 0
    if mode == 'cleaning':
        base_price = data['area'] * RATES[data['clean_type']]
        real_total += base_price

    for key in data.get('addons', []):
        real_total += ADDONS[key]['price']
    for key, count in data.get('dry', {}).items():
        real_total += DRY_CLEANING[key]['price'] * count
    for item in data.get('custom', []):
        real_total += item['price']

    fake_total = real_total + discount_amount
    text = ""

    # ============================
    # БЛОК 1: ВСТУПЛЕНИЕ И ОСНОВА
    # ============================
    if mode == 'cleaning':
        c_type = data['clean_type']
        area = data['area']
        clean_name = TYPE_NAMES[c_type]

        # Заголовок
        text += f"Смотрите, {clean_name.lower()} квартиры <b>{area} м²</b> с учетом всех ваших пожеланий:\n\n"

        # Фейк прайс (если есть скидка)
        if discount_amount > 0:
            text += f"💳 <b>Общая стоимость по прайсу: {fake_total}₽</b>\n\n"

        # Описание уборки (Вкусное)
        raw_desc = CLEANING_DESCRIPTIONS[c_type]
        # Берем текст начиная с "В уборку входит..."
        body = raw_desc[raw_desc.find("В уборку"):]

        text += f"✅ <b>{clean_name} — {base_price}₽</b>\n{body}\n\n"

        # Допы клининга (если есть)
        if data.get('addons'):
            text += "➕ <b>Дополнительно сделаем:</b>\n"
            for key in data['addons']:
                item = ADDONS[key]
                text += f"• {item['name']} — {item['price']}₽\n"
            text += "\n"

    else:
        # Режим ХИМЧИСТКИ
        text += f"Смотрите, расчет стоимости <b>профессиональной химчистки</b>:\n\n"

        if discount_amount > 0:
            text += f"💳 <b>Общая стоимость по прайсу: {fake_total}₽</b>\n\n"

        # Сразу даем ценность (технологию)
        text += DRY_CLEANING_INTRO + "\n\n"

    # ============================
    # БЛОК 2: ХИМЧИСТКА (СПИСОК)
    # ============================
    dry_counts = data.get('dry', {})
    if any(dry_counts.values()):
        # Если это режим клининга, добавляем заголовок, если химчистка - продолжаем список
        if mode == 'cleaning':
            text += "🛋 <b>Химчистка мебели:</b>\n"

        for key, count in dry_counts.items():
            if count > 0:
                item = DRY_CLEANING[key]
                sum_item = item['price'] * count
                # Формат: "➕ Диван (2 шт) — 6000₽"
                text += f"➕ <b>{item['name']}</b>"
                if count > 1:
                    text += f" ({count} шт)"
                text += f" — {sum_item}₽\n"

                # Описание добавляем только если это режим "Только химчистка" (чтобы не перегружать чек уборки)
                # Или можно оставить всегда, если хотите подробностей
                if 'desc' in item:
                    text += f"{item['desc']}\n"
        text += "\n"

    # ============================
    # БЛОК 3: ИНДИВИДУАЛЬНОЕ
    # ============================
    custom_list = data.get('custom', [])
    if custom_list:
        text += "➕ <b>Индивидуальные особенности:</b>\n"
        for item in custom_list:
            text += f"• {item['name']} — {item['price']}₽\n"
        text += "\n"

    # ============================
    # БЛОК 4: ФИНАЛ И СКИДКИ
    # ============================
    text += "⸻\n\n"

    if discount_amount > 0:
        text += f"🎁 <b>Сделаем скидку: -{discount_amount}₽</b>\n"

    text += f"✅ <b>Итого к оплате: {real_total}₽</b>\n\n"

    # Подарок
    gift_key = data.get('gift')
    if gift_key:
        gift_name = GIFTS[gift_key]
        text += f"➕ <b>В ПОДАРОК: {gift_name} 💙🙌🏻</b>"

    # Если подарка нет, можно добавить стандартную фразу или ничего не писать

    return text


# === ЛОГИКА "НАЗАД" ===
@router.callback_query(CalcCallback.filter(F.action == "back"))
async def step_back(call: CallbackQuery, state: FSMContext):
    current_state = await state.get_state()
    data = await state.get_data()
    is_editing = data.get('is_editing', False)

    if is_editing:
        await show_preview(call.message, state)
        return

    if current_state == CalcState.choosing_type:
        await cmd_start(call.message, state)

    elif current_state == CalcState.area_input:
        await call.message.edit_text("Выберите тип уборки:", reply_markup=kb_cleaning_types())
        await state.set_state(CalcState.choosing_type)

    elif current_state == CalcState.addons_select:
        clean_name = TYPE_NAMES[data['clean_type']]
        await call.message.edit_text(f"Выбрано: <b>{clean_name}</b>\n\n🔢 <b>Введите площадь (м²):</b>",
                                     parse_mode="HTML")
        await state.set_state(CalcState.area_input)

    elif current_state == CalcState.dry_categories:
        if data['mode'] == 'cleaning':
            await call.message.edit_text("➕ <b>Доп. услуги для уборки:</b>",
                                         reply_markup=kb_addons(data.get('addons', []), False), parse_mode="HTML")
            await state.set_state(CalcState.addons_select)
        else:
            await cmd_start(call.message, state)

    elif current_state == CalcState.custom_input:
        # Назад из кастома ведет в категории химчистки
        await call.message.edit_text("🛋 <b>Химчистка</b>\nВыберите категорию:",
                                     reply_markup=kb_dry_categories(data.get('dry', {}), False), parse_mode="HTML")
        await state.set_state(CalcState.dry_categories)

    elif current_state == CalcState.gift_select:
        await call.message.edit_text("✍️ <b>Сверх тарифа</b>\nВведите позиции (Кровать - 5000):",
                                     reply_markup=kb_custom_step(False), parse_mode="HTML")
        await state.set_state(CalcState.custom_input)

    elif current_state == CalcState.discount_input:
        await call.message.edit_text("🎁 <b>Выберите подарок:</b>", reply_markup=kb_gifts(data.get('gift'), False),
                                     parse_mode="HTML")
        await state.set_state(CalcState.gift_select)


# === СТАРТ И РЕЖИМЫ ===
@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("👋 <b>Калькулятор услуг</b>\nЧто будем считать?", reply_markup=kb_main_menu(),
                         parse_mode="HTML")
    await state.set_state(CalcState.choosing_mode)


@router.callback_query(CalcCallback.filter(F.action == "restart"))
async def restart_process(call: CallbackQuery, state: FSMContext):
    await cmd_start(call.message, state)


@router.callback_query(CalcCallback.filter(F.action == "mode"))
async def step_mode(call: CallbackQuery, callback_data: CalcCallback, state: FSMContext):
    mode = callback_data.value
    await state.update_data(mode=mode, addons=[], dry={}, custom=[], gift=None, is_editing=False)

    if mode == 'cleaning':
        await call.message.edit_text("Выберите тип уборки:", reply_markup=kb_cleaning_types())
        await state.set_state(CalcState.choosing_type)
    else:
        # Сразу в категории
        await call.message.edit_text("🛋 <b>Химчистка</b>\nВыберите категорию:",
                                     reply_markup=kb_dry_categories({}, False), parse_mode="HTML")
        await state.set_state(CalcState.dry_categories)


# === ЛОГИКА КЛИНИНГА ===
@router.callback_query(CalcCallback.filter(F.action == "type"))
async def step_cleaning_type(call: CallbackQuery, callback_data: CalcCallback, state: FSMContext):
    await state.update_data(clean_type=callback_data.value)
    if (await state.get_data()).get('is_editing'):
        await show_preview(call.message, state)
        return
    name = TYPE_NAMES[callback_data.value]
    await call.message.edit_text(f"Выбрано: <b>{name}</b>\n\n🔢 <b>Введите площадь (м²):</b>", parse_mode="HTML")
    await state.set_state(CalcState.area_input)


@router.message(CalcState.area_input)
async def step_area(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Введите число.")
        return
    await state.update_data(area=int(message.text))
    if (await state.get_data()).get('is_editing'):
        await show_preview(message, state)
        return
    await message.answer("➕ <b>Доп. услуги для уборки:</b>", reply_markup=kb_addons([], False), parse_mode="HTML")
    await state.set_state(CalcState.addons_select)


@router.callback_query(CalcCallback.filter(F.action == "toggle_addon"))
async def step_toggle_addon(call: CallbackQuery, callback_data: CalcCallback, state: FSMContext):
    data = await state.get_data()
    selected = data.get('addons', [])
    key = callback_data.value
    if key in selected:
        selected.remove(key)
    else:
        selected.append(key)
    await state.update_data(addons=selected)
    await call.message.edit_reply_markup(reply_markup=kb_addons(selected, data.get('is_editing', False)))


@router.callback_query(CalcCallback.filter(F.action == "next_dry_cats"))
async def step_to_dry_cats(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if data.get('is_editing'):
        await show_preview(call.message, state)
        return
    await call.message.edit_text("🛋 <b>Химчистка (Дополнительно)</b>\nВыберите категорию:",
                                 reply_markup=kb_dry_categories(data.get('dry', {}), False), parse_mode="HTML")
    await state.set_state(CalcState.dry_categories)


# === НОВАЯ ЛОГИКА ХИМЧИСТКИ (КАТЕГОРИИ) ===

@router.callback_query(CalcCallback.filter(F.action == "open_cat"))
async def step_open_dry_cat(call: CallbackQuery, callback_data: CalcCallback, state: FSMContext):
    cat_key = callback_data.value
    data = await state.get_data()

    # Показываем название категории
    cat_name = DRY_CATS[cat_key]
    await call.message.edit_text(f"📂 <b>{cat_name}</b>\nВыберите позиции:",
                                 reply_markup=kb_dry_items(cat_key, data.get('dry', {})), parse_mode="HTML")
    await state.set_state(CalcState.dry_items)


@router.callback_query(CalcCallback.filter(F.action == "back_to_cats"))
async def step_back_to_cats(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    # Возвращаемся в меню категорий, сохраняя is_editing
    is_editing = data.get('is_editing', False)
    await call.message.edit_text("🛋 <b>Химчистка</b>\nВыберите категорию:",
                                 reply_markup=kb_dry_categories(data.get('dry', {}), is_editing), parse_mode="HTML")
    await state.set_state(CalcState.dry_categories)


@router.callback_query(CalcCallback.filter(F.action.in_({"dry_plus", "dry_minus"})))
async def step_dry_change_item(call: CallbackQuery, callback_data: CalcCallback, state: FSMContext):
    data = await state.get_data()
    counts = data.get('dry', {})
    item_key = callback_data.value

    current = counts.get(item_key, 0)
    if callback_data.action == "dry_plus":
        current += 1
    elif current > 0:
        current -= 1
    counts[item_key] = current

    await state.update_data(dry=counts)

    # Определяем, в какой мы категории, чтобы обновить клавиатуру
    cat_key = DRY_CLEANING[item_key]['cat']
    await call.message.edit_reply_markup(reply_markup=kb_dry_items(cat_key, counts))


# === ДАЛЕЕ ПО СЦЕНАРИЮ (Custom -> Gift -> Discount) ===

@router.callback_query(CalcCallback.filter(F.action == "next_custom"))
async def step_to_custom(call: CallbackQuery, state: FSMContext):
    if (await state.get_data()).get('is_editing'):
        await show_preview(call.message, state)
        return
    await call.message.edit_text(
        "✍️ <b>Сверх тарифа / Ручной ввод</b>\n\n"
        "Формат: <code>Услуга - Цена</code>\n"
        "Пример: <code>Кровать 2сп - 5000</code>",
        reply_markup=kb_custom_step(False), parse_mode="HTML"
    )
    await state.set_state(CalcState.custom_input)


@router.message(CalcState.custom_input)
async def step_process_custom(message: Message, state: FSMContext):
    text = message.text
    items = []
    for line in text.split('\n'):
        if '-' in line:
            parts = line.rsplit('-', 1)
            price_str = re.sub(r'\D', '', parts[1])
            if price_str: items.append({'name': parts[0].strip(), 'price': int(price_str)})

    current = (await state.get_data()).get('custom', [])
    current.extend(items)
    await state.update_data(custom=current)

    data = await state.get_data()
    await message.answer(f"✅ Добавлено {len(items)} позиций.",
                         reply_markup=kb_custom_step(data.get('is_editing', False)))


@router.callback_query(CalcCallback.filter(F.action == "go_gift"))
async def step_gift_start(call: CallbackQuery, state: FSMContext):
    if (await state.get_data()).get('is_editing'):
        await show_preview(call.message, state)
        return
    data = await state.get_data()
    await call.message.edit_text("🎁 <b>Выберите подарок:</b>", reply_markup=kb_gifts(data.get('gift'), False),
                                 parse_mode="HTML")
    await state.set_state(CalcState.gift_select)


@router.callback_query(CalcCallback.filter(F.action == "select_gift"))
async def step_gift_select(call: CallbackQuery, callback_data: CalcCallback, state: FSMContext):
    gift_key = callback_data.value
    await state.update_data(gift=gift_key)
    data = await state.get_data()
    await call.message.edit_reply_markup(reply_markup=kb_gifts(gift_key, data.get('is_editing', False)))


@router.callback_query(CalcCallback.filter(F.action == "go_discount"))
async def step_discount_start(call: CallbackQuery, state: FSMContext):
    if (await state.get_data()).get('is_editing'):
        await show_preview(call.message, state)
        return
    await call.message.edit_text("💸 <b>Размер скидки (рубли):</b>\n(0 если нет)", reply_markup=kb_discount_back(),
                                 parse_mode="HTML")
    await state.set_state(CalcState.discount_input)


@router.message(CalcState.discount_input)
async def step_discount_process(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Введите число.", reply_markup=kb_discount_back())
        return
    await state.update_data(discount=int(message.text))
    await show_preview(message, state)


# === ПРЕВЬЮ И РЕДАКТИРОВАНИЕ ===

async def show_preview(message: Message, state: FSMContext):
    await state.update_data(is_editing=True)
    await state.set_state(CalcState.confirmation)
    data = await state.get_data()

    text = "📝 <b>ПРЕДВАРИТЕЛЬНЫЙ ПРОСМОТР</b>\n\n" + generate_receipt_text(data)
    kb = kb_preview(data['mode'])

    if isinstance(message, Message):
        await message.answer(text, reply_markup=kb, parse_mode="HTML")
    else:
        await message.edit_text(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(CalcCallback.filter(F.action == "edit"))
async def step_edit_handler(call: CallbackQuery, callback_data: CalcCallback, state: FSMContext):
    target = callback_data.value
    data = await state.get_data()

    if target == "type":
        if data['mode'] == 'cleaning':
            await call.message.edit_text("Выберите тип уборки:", reply_markup=kb_cleaning_types())
            await state.set_state(CalcState.choosing_type)
        else:
            await call.answer("Недоступно", show_alert=True)

    elif target == "area":
        if data['mode'] == 'cleaning':
            await call.message.edit_text(f"🔢 <b>Введите новую площадь (м²):</b>\n(Было: {data.get('area')})",
                                         parse_mode="HTML", reply_markup=kb_discount_back())
            await state.set_state(CalcState.area_input)
        else:
            await call.answer("Недоступно", show_alert=True)

    elif target == "addons":
        if data['mode'] == 'cleaning':
            await call.message.edit_text("✏️ <b>Редактирование допов:</b>",
                                         reply_markup=kb_addons(data.get('addons', []), True), parse_mode="HTML")
            await state.set_state(CalcState.addons_select)
        else:
            await call.answer("Недоступно", show_alert=True)

    elif target == "dry_cats":
        # Редактирование химчистки ведет в категории
        await call.message.edit_text("✏️ <b>Редактирование химчистки:</b>\nВыберите категорию:",
                                     reply_markup=kb_dry_categories(data.get('dry', {}), True), parse_mode="HTML")
        await state.set_state(CalcState.dry_categories)

    elif target == "custom":
        await call.message.edit_text("✏️ <b>Добавить позиции сверх тарифа:</b>", reply_markup=kb_custom_step(True),
                                     parse_mode="HTML")
        await state.set_state(CalcState.custom_input)

    elif target == "discount":
        await call.message.edit_text(f"💸 <b>Введите новую скидку (руб):</b>", reply_markup=kb_discount_back(),
                                     parse_mode="HTML")
        await state.set_state(CalcState.discount_input)

    elif target == "gift":
        await call.message.edit_text("🎁 <b>Выберите подарок:</b>", reply_markup=kb_gifts(data.get('gift'), True),
                                     parse_mode="HTML")
        await state.set_state(CalcState.gift_select)


@router.callback_query(CalcCallback.filter(F.action == "final_confirm"))
async def step_final_confirm(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    text = generate_receipt_text(data)
    await call.message.edit_text(text, parse_mode="HTML")
    await state.clear()