import asyncio
import json
import os
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, FSInputFile
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.filters import Command
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

USERS_FILE = "users.json"
MENU_PHOTO = "IMG_8169.PNG"  # <-- сюда путь к фото

broadcast_data = {}
PHOTO_ID = None


# ===== БАЗА =====
def load_users():
    try:
        with open(USERS_FILE, "r") as f:
            return json.load(f)
    except:
        return {"users": []}


def save_users(data):
    with open(USERS_FILE, "w") as f:
        json.dump(data, f, indent=4)


def add_user(user_id):
    data = load_users()
    if user_id not in data["users"]:
        data["users"].append(user_id)
        save_users(data)


# ===== ОТПРАВКА С ФОТО =====
async def send_menu(user_id, text, keyboard):
    global PHOTO_ID

    if PHOTO_ID:
        await bot.send_photo(
            chat_id=user_id,
            photo=PHOTO_ID,
            caption=text,
            reply_markup=keyboard
        )
    else:
        photo = FSInputFile(MENU_PHOTO)
        msg = await bot.send_photo(
            chat_id=user_id,
            photo=photo,
            caption=text,
            reply_markup=keyboard
        )
        PHOTO_ID = msg.photo[-1].file_id


# ===== КНОПКИ =====
def main_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="Что такое EVS?", url="https://t.me/ff")
    kb.button(text="Отзывы", url="https://t.me/reviews_EVS")
    kb.button(text="Приобрести", callback_data="buy")
    kb.adjust(1)
    return kb.as_markup()


def admin_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="Статистика", callback_data="stats")
    kb.button(text="Сделать рассылку", callback_data="broadcast")
    kb.adjust(1)
    return kb.as_markup()


def buy_keyboard():
    kb = InlineKeyboardBuilder()
    kb.button(text="Купить навсегда", url="https://t.me/ff")
    kb.button(text="Войти по рассрочке", url="https://t.me/ff")
    kb.adjust(1)
    return kb.as_markup()


# ===== СТАРТ =====
@dp.message(Command("start"))
async def start(message: Message):
    add_user(message.from_user.id)
    await send_menu(message.from_user.id, "", main_menu())


# ===== ПОКУПКА =====
@dp.callback_query(F.data == "buy")
async def buy(callback: CallbackQuery):
    await callback.message.delete()

    kb = InlineKeyboardBuilder()
    kb.button(text="Купить навсегда", url="https://t.me/tribute/app?startapp=sTZQ")
    kb.button(text="Войти по рассрочке", url="https://t.me/tribute/app?startapp=sU1q")
    kb.button(text="Назад", callback_data="back")
    kb.adjust(1)

    await send_menu(callback.from_user.id, "1. Покупка насегда — 17.000₽\n2. Рассрочка — оплата 9.000₽ (еще 8.000₽ докидываешь через месяц)", kb.as_markup())


@dp.callback_query(F.data == "back")
async def back(callback: CallbackQuery):
    await callback.message.delete()
    await send_menu(callback.from_user.id, "", main_menu())


# ===== АДМИНКА =====
@dp.message(Command("admin"))
async def admin(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    await send_menu(message.from_user.id, "Админ-панель:", admin_menu())


@dp.callback_query(F.data == "stats")
async def stats(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        return
    data = load_users()
    await callback.message.answer(f"Пользователей: {len(data['users'])}")


# ===== РАССЫЛКА =====
@dp.callback_query(F.data == "broadcast")
async def broadcast_start(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        return

    broadcast_data[callback.from_user.id] = {"stage": "message"}
    await callback.message.answer("Отправь сообщение для рассылки")


@dp.message()
async def broadcast_handler(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    user_id = message.from_user.id
    if user_id not in broadcast_data:
        return

    data = broadcast_data[user_id]

    if data["stage"] == "message":
        data["msg"] = message
        data["stage"] = "choose_button"

        kb = InlineKeyboardBuilder()
        kb.button(text="Без кнопки", callback_data="no_btn")
        kb.button(text="Своя кнопка", callback_data="custom_btn")
        kb.button(text="Кнопка 'Оплатить'", callback_data="pay_btn")
        kb.adjust(1)

        await message.answer("Добавить кнопку?", reply_markup=kb.as_markup())
        return

    if data["stage"] == "custom_text":
        data["btn_text"] = message.text
        data["stage"] = "custom_url"
        await message.answer("Отправь ссылку")
        return

    if data["stage"] == "custom_url":
        data["btn_url"] = message.text

        kb = InlineKeyboardBuilder()
        kb.button(text=data["btn_text"], url=data["btn_url"])
        kb.adjust(1)

        data["final_kb"] = kb.as_markup()
        await preview(message)
        return


# ===== ВЫБОР КНОПОК =====
@dp.callback_query(F.data == "no_btn")
async def no_btn(callback: CallbackQuery):
    broadcast_data[callback.from_user.id]["final_kb"] = None
    await preview(callback)


@dp.callback_query(F.data == "pay_btn")
async def pay_btn(callback: CallbackQuery):
    broadcast_data[callback.from_user.id]["final_kb"] = buy_keyboard()
    await preview(callback)


@dp.callback_query(F.data == "custom_btn")
async def custom_btn(callback: CallbackQuery):
    broadcast_data[callback.from_user.id]["stage"] = "custom_text"
    await callback.message.answer("Введи текст кнопки")


# ===== ПРЕДПРОСМОТР =====
async def preview(obj):
    user_id = obj.from_user.id
    data = broadcast_data[user_id]
    msg = data["msg"]
    kb = data.get("final_kb")

    confirm = InlineKeyboardBuilder()
    confirm.button(text="Отправить", callback_data="send")
    confirm.button(text="Отмена", callback_data="cancel")
    confirm.adjust(1)

    if msg.photo:
        await bot.send_photo(user_id, msg.photo[-1].file_id,
                             caption=msg.caption or "",
                             reply_markup=kb)
    else:
        await bot.send_message(user_id, msg.text, reply_markup=kb)

    await bot.send_message(user_id, "Отправить рассылку?",
                           reply_markup=confirm.as_markup())


# ===== ОТПРАВКА =====
@dp.callback_query(F.data == "send")
async def send(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        return

    data = load_users()
    user_data = broadcast_data[callback.from_user.id]

    msg = user_data["msg"]
    kb = user_data.get("final_kb")

    success = 0

    for user_id in data["users"]:
        try:
            if msg.photo:
                await bot.send_photo(user_id, msg.photo[-1].file_id,
                                     caption=msg.caption or "",
                                     reply_markup=kb)
            else:
                await bot.send_message(user_id, msg.text,
                                       reply_markup=kb)
            success += 1
        except:
            pass

    broadcast_data.pop(callback.from_user.id, None)
    await callback.message.answer(f"Готово: {success}")


@dp.callback_query(F.data == "cancel")
async def cancel(callback: CallbackQuery):
    broadcast_data.pop(callback.from_user.id, None)
    await callback.message.answer("Отменено ❌")


# ===== ЗАПУСК =====
async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())