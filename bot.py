import asyncio
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BotCommand,
    BotCommandScopeDefault,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from config import settings
from db import (
    add_task,
    clear_done,
    delete_task,
    format_task,
    get_task,
    get_tasks,
    init_db,
    mark_done,
)


class AddTask(StatesGroup):
    title = State()
    description = State()
    due_date = State()


class ConfirmDelete(StatesGroup):
    waiting = State()


dp = Dispatcher()

COMMANDS = [
    BotCommand(command="start", description="Список команд"),
    BotCommand(command="add", description="Добавить задачу"),
    BotCommand(command="list", description="Активные задачи"),
    BotCommand(command="all", description="Все задачи"),
    BotCommand(command="done", description="Отметить выполненной (/done ID)"),
    BotCommand(command="delete", description="Удалить задачу (/delete ID)"),
    BotCommand(command="clear", description="Удалить выполненные"),
    BotCommand(command="cancel", description="Отменить ввод"),
]


@dp.message(Command("start"))
async def cmd_start(message: Message) -> None:
    await message.answer(
        "Бот для заметок и задач.\n\n"
        "/add — добавить задачу\n"
        "/list — активные задачи\n"
        "/all — все задачи\n"
        "/done <id> — отметить выполненной\n"
        "/delete <id> — удалить\n"
        "/clear — удалить выполненные\n"
        "/cancel — отменить ввод"
    )


@dp.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext) -> None:
    await state.set_state(AddTask.title)
    await message.answer("Введите название задачи (или /cancel для отмены):")


@dp.message(AddTask.title)
async def process_title(message: Message, state: FSMContext) -> None:
    await state.update_data(title=message.text)
    await state.set_state(AddTask.description)
    await message.answer("Введите описание (или '-' чтобы пропустить):")


@dp.message(AddTask.description)
async def process_description(message: Message, state: FSMContext) -> None:
    description = None if message.text == "-" else message.text
    await state.update_data(description=description)
    await state.set_state(AddTask.due_date)
    await message.answer("Введите срок в формате ДД.ММ.ГГГГ (или '-' чтобы пропустить):")


@dp.message(AddTask.due_date)
async def process_due_date(message: Message, state: FSMContext) -> None:
    text = message.text
    if text != "-":
        try:
            datetime.strptime(text, "%d.%m.%Y")
        except ValueError:
            await message.answer("Неверный формат. Пример: 31.12.2026 или '-':")
            return

    data = await state.get_data()
    due_date = None if text == "-" else text
    task_id = add_task(
        user_id=message.from_user.id,
        title=data["title"],
        description=data.get("description"),
        due_date=due_date,
    )
    await state.clear()
    await message.answer(f"Задача #{task_id} добавлена.")


@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Ввод отменён.")


@dp.message(Command("list"))
async def cmd_list(message: Message) -> None:
    tasks = get_tasks(message.from_user.id)
    if not tasks:
        await message.answer("Активных задач нет.")
        return
    await message.answer("Активные задачи:\n" + "\n".join(format_task(row) for row in tasks))


@dp.message(Command("all"))
async def cmd_all(message: Message) -> None:
    tasks = get_tasks(message.from_user.id, include_done=True)
    if not tasks:
        await message.answer("Задач нет.")
        return
    await message.answer("Все задачи:\n" + "\n".join(format_task(row) for row in tasks))


@dp.message(Command("done"))
async def cmd_done(message: Message, command: CommandObject) -> None:
    try:
        task_id = int(command.args)
    except (TypeError, ValueError):
        await message.answer("Использование: /done <id>")
        return

    if mark_done(message.from_user.id, task_id):
        await message.answer(f"Задача #{task_id} отмечена выполненной.")
    else:
        await message.answer("Задача не найдена или уже выполнена.")


@dp.message(Command("delete"))
async def cmd_delete(message: Message, command: CommandObject, state: FSMContext) -> None:
    try:
        task_id = int(command.args)
    except (TypeError, ValueError):
        await message.answer("Использование: /delete <id>")
        return

    task = get_task(message.from_user.id, task_id)
    if task is None:
        await message.answer("Задача не найдена.")
        return

    await state.set_state(ConfirmDelete.waiting)
    await state.update_data(task_id=task_id)
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Удалить", callback_data="del_yes"),
                InlineKeyboardButton(text="Отмена", callback_data="del_no"),
            ]
        ]
    )
    await message.answer(f"Удалить задачу #{task_id} — {task['title']}?", reply_markup=keyboard)


@dp.callback_query(ConfirmDelete.waiting, F.data.in_(["del_yes", "del_no"]))
async def confirm_delete(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    task_id = data["task_id"]
    if callback.data == "del_yes":
        delete_task(callback.from_user.id, task_id)
        text = f"Задача #{task_id} удалена."
    else:
        text = "Удаление отменено."
    await state.clear()
    await callback.message.edit_text(text)
    await callback.answer()


@dp.message(Command("clear"))
async def cmd_clear(message: Message) -> None:
    count = clear_done(message.from_user.id)
    await message.answer(f"Удалено выполненных задач: {count}.")


async def main() -> None:
    init_db()
    bot = Bot(token=settings.bot_token)
    await bot.set_my_commands(COMMANDS, scope=BotCommandScopeDefault())
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
