import re
from aiogram import Router, F, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery

# Импортируем настройки и клавиатуры (обратите внимание на пути!)
from config import RATES, ADDONS, DRY_CLEANING, DESCRIPTIONS, TYPE_NAMES
from keyboards.cleaning_calc import (
    kb_start, kb_addons, kb_dry, kb_skip_custom, kb_restart, CalcCallback
)

router = Router()


# === МАШИНА СОСТОЯНИЙ (Steps) ===
class CalcState(StatesGroup):
    area_input = State()  # Ждем площадь
    addons_select = State()  # Ждем галочки допов
    dry_select = State()  # Ждем химчистку
    custom_input = State()  # Ждем ручной ввод


# === 1. СТАРТ ===
@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👋 Привет! Я бот для расчета стоимости клининга.\n"
        "Выберите тип уборки, чтобы начать:",
        reply_markup=kb_start()
    )


# Обработка кнопки "Рестарт"
@router.callback_query(CalcCallback.filter(F.action == "restart"))
async def restart_process(call: CallbackQuery, state: FSMContext):
    await cmd_start(call.message, state)


# === 2. ВЫБОР ТИПА -> ЗАПРОС ПЛОЩАДИ ===
@router.callback_query(CalcCallback.filter(F.action == "type"))
async def step_type(call: CallbackQuery, callback_data: CalcCallback, state: FSMContext):
    # Инициализируем данные в памяти
    await state.update_data(
        type=callback_data.value,
        addons=[],
        dry={},
        custom=[]
    )

    # Берем первую строчку описания (Название)
    clean_name = TYPE_NAMES[callback_data.value]

    await call.message.edit_text(
        f"Выбрано: <b>{clean_name}</b>\n\n"
        "🔢 <b>Напишите площадь помещения (м²):</b>\n"
        "<i>Отправьте просто число, например: 45</i>",
        parse_mode="HTML"
    )
    await state.set_state(CalcState.area_input)


# === 3. ВВОД ПЛОЩАДИ -> ВЫБОР ДОПОВ ===
@router.message(CalcState.area_input)
async def step_area(message: Message, state: FSMContext):
    text = message.text.strip()

    if not text.isdigit():
        await message.answer("❌ Пожалуйста, введите только целое число (квадратные метры).")
        return

    await state.update_data(area=int(text))

    await message.answer(
        "➕ <b>Дополнительные услуги:</b>\n"
        "Нажмите на кнопку, чтобы добавить или убрать услугу:",
        reply_markup=kb_addons([]),
        parse_mode="HTML"
    )
    await state.set_state(CalcState.addons_select)


# === 4. ЛОГИКА ДОПОВ (ГАЛОЧКИ) ===
@router.callback_query(CalcCallback.filter(F.action == "toggle_addon"))
async def step_toggle_addon(call: CallbackQuery, callback_data: CalcCallback, state: FSMContext):
    data = await state.get_data()
    selected = data.get('addons', [])
    key = callback_data.value

    # Логика переключения (если есть - удаляем, нет - добавляем)
    if key in selected:
        selected.remove(key)
    else:
        selected.append(key)

    await state.update_data(addons=selected)
    # Обновляем клавиатуру, чтобы показать новые галочки
    await call.message.edit_reply_markup(reply_markup=kb_addons(selected))


@router.callback_query(CalcCallback.filter(F.action == "next_dry"))
async def step_to_dry(call: CallbackQuery, state: FSMContext):
    await call.message.edit_text(
        "🛋 <b>Химчистка мебели и ковров</b>\n"
        "Выберите количество (мест или м²):",
        reply_markup=kb_dry({}),
        parse_mode="HTML"
    )
    await state.set_state(CalcState.dry_select)


# === 5. ЛОГИКА ХИМЧИСТКИ (+ / -) ===
@router.callback_query(CalcCallback.filter(F.action.in_({"dry_plus", "dry_minus"})))
async def step_dry_change(call: CallbackQuery, callback_data: CalcCallback, state: FSMContext):
    data = await state.get_data()
    counts = data.get('dry', {})
    key = callback_data.value
    current = counts.get(key, 0)

    if callback_data.action == "dry_plus":
        current += 1
    elif current > 0:
        current -= 1

    counts[key] = current
    await state.update_data(dry=counts)
    await call.message.edit_reply_markup(reply_markup=kb_dry(counts))


@router.callback_query(CalcCallback.filter(F.action == "next_custom"))
async def step_to_custom(call: CallbackQuery, state: FSMContext):
    await call.message.edit_text(
        "✍️ <b>Загрязненность сверх тарифа (Ручной ввод)</b>\n\n"
        "Если есть нестандартные задачи, напишите их в формате:\n"
        "<code>Услуга - Цена</code>\n"
        "(Каждую с новой строки)\n\n"
        "<i>Пример:</i>\n"
        "Панорамные окна - 1500\n"
        "Мойка лотка кота - 300\n\n"
        "👇 Напишите список или нажмите кнопку 'Рассчитать', если добавлять нечего.",
        reply_markup=kb_skip_custom(),
        parse_mode="HTML"
    )
    await state.set_state(CalcState.custom_input)


# === 6. РУЧНОЙ ВВОД ===
@router.message(CalcState.custom_input)
async def step_process_custom(message: Message, state: FSMContext):
    text = message.text
    items = []

    # Парсим текст (Ищем строки где есть тире и цифры)
    for line in text.split('\n'):
        if '-' in line:
            parts = line.rsplit('-', 1)  # Делим по последнему тире
            name = parts[0].strip()
            # Ищем цифры в правой части
            price_str = re.sub(r'\D', '', parts[1])
            if price_str:
                items.append({'name': name, 'price': int(price_str)})

    # Добавляем к уже существующим (если вдруг ввел два сообщения)
    current_custom = (await state.get_data()).get('custom', [])
    current_custom.extend(items)
    await state.update_data(custom=current_custom)

    await message.answer(
        f"✅ Принято {len(items)} позиций.\n"
        "Нажмите кнопку, чтобы сформировать чек:",
        reply_markup=kb_skip_custom()
    )


# === 7. ФИНАЛ - ГЕНЕРАЦИЯ ЧЕКА ===
@router.callback_query(CalcCallback.filter(F.action == "finish"))
async def step_finish(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()

    # --- МАТЕМАТИКА ---
    area = data['area']
    c_type = data['type']
    rate = RATES[c_type]

    base_price = area * rate
    real_total = base_price  # Это реальная сумма, которую мы считаем

    # Считаем допы, химчистку и ручные позиции
    # 1. Допы
    for key in data.get('addons', []):
        real_total += ADDONS[key]['price']

    # 2. Химчистка
    dry_counts = data.get('dry', {})
    for key, count in dry_counts.items():
        real_total += DRY_CLEANING[key]['price'] * count

    # 3. Ручные
    for item in data.get('custom', []):
        real_total += item['price']

    # --- ЛОГИКА СКИДКИ ---
    # Добавляем 2000 к цене, чтобы потом их "скинуть"
    FAKE_DISCOUNT = 2000
    fake_total_price = real_total + FAKE_DISCOUNT

    # --- СБОРКА ТЕКСТА ---
    text = f"Смотрите, {TYPE_NAMES[c_type].lower()} квартиры <b>{area} м²</b> с учетом ваших пожеланий будет стоить:\n\n"

    # Показываем зачеркнутую или просто "Цену по прайсу"
    text += f"💳 <b>Общая стоимость по прайсу: {fake_total_price}₽</b>\n\n"

    # Основной блок
    clean_name = TYPE_NAMES[c_type]
    text += f"✅ <b>{clean_name} — {base_price}₽</b>\n"

    # Описание базы
    raw_desc = DESCRIPTIONS[c_type]
    desc_body_start = raw_desc.find("В уборку входит")
    if desc_body_start != -1:
        text += raw_desc[desc_body_start:] + "\n\n"
    else:
        text += raw_desc + "\n\n"

    # Допы
    addons_list = data.get('addons', [])
    if addons_list:
        text += "➕ <b>Дополнительные услуги:</b>\n"
        for key in addons_list:
            item = ADDONS[key]
            text += f"• {item['name']} — {item['price']}₽\n"
        text += "\n"

    # Химчистка
    has_dry = False
    dry_text_block = ""
    for key, count in dry_counts.items():
        if count > 0:
            has_dry = True
            item = DRY_CLEANING[key]
            sum_dry = item['price'] * count
            dry_text_block += f"➕ <b>{item['name']} ({count} шт) — {sum_dry}₽</b>\n"
            if 'desc' in item:
                dry_text_block += f"{item['desc']}\n"
            dry_text_block += "\n"

    if has_dry:
        text += dry_text_block

    # Ручные
    custom_list = data.get('custom', [])
    if custom_list:
        text += "➕ <b>Индивидуальные особенности:</b>\n"
        for item in custom_list:
            text += f"• {item['name']} — {item['price']}₽\n"
        text += "\n"

    # ИТОГ
    text += "⸻\n\n"
    text += f"🎁 <b>Делаем для вас скидку: -{FAKE_DISCOUNT}₽</b>\n"
    text += f"✅ <b>Итого к оплате: {real_total}₽</b>\n\n"

    text += (
        "➕ <b>Озонирование в подарок 💙🙌🏻</b>\n"
        "(убирает запахи, дезинфицирует и освежает воздух)"
    )

    await call.message.answer(text, reply_markup=kb_restart(), parse_mode="HTML")
    await state.clear()