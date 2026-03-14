import os
import io
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import interpolate

from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    BufferedInputFile
)
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

# ──────────────────────────────────────────────
TOKEN = os.getenv("BOT_TOKEN", "8637873001:AAE2T8yZV2yMgWAug6JL8d_zNy_Ejw9iqlI")
# ──────────────────────────────────────────────

bot = Bot(token=TOKEN)
dp  = Dispatcher(storage=MemoryStorage())


# ═══════════════════════════════════════════════
#  STATES
# ═══════════════════════════════════════════════
class GraphState(StatesGroup):
    waiting_x     = State()
    waiting_y     = State()
    waiting_title = State()
    waiting_xlabel= State()
    waiting_ylabel= State()

class InterpState(StatesGroup):
    waiting_points = State()
    waiting_method = State()
    waiting_target = State()

class CalcState(StatesGroup):
    waiting_formula = State()
    waiting_values  = State()


# ═══════════════════════════════════════════════
#  KEYBOARDS
# ═══════════════════════════════════════════════
def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📈 Построить график",   callback_data="graph")],
        [InlineKeyboardButton(text="〰 Интерполяция",        callback_data="interp")],
        [InlineKeyboardButton(text="⚙️ Инженерный расчёт",  callback_data="calc")],
        [InlineKeyboardButton(text="📄 Сформировать отчёт", callback_data="report")],
    ])

def back_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Главное меню", callback_data="menu")]
    ])

def interp_method_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📏 Линейная",          callback_data="m_linear")],
        [InlineKeyboardButton(text="〰 Кубический сплайн", callback_data="m_cubic")],
    ])

def calc_formula_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔥 Тепловая мощность  Q = m·c·ΔT", callback_data="f_thermal")],
        [InlineKeyboardButton(text="⚡ КПД  η = A_пол/A_затр×100%",    callback_data="f_eff")],
        [InlineKeyboardButton(text="💨 Давление  P = F/A",              callback_data="f_pressure")],
        [InlineKeyboardButton(text="🔩 Момент силы  M = F·r",           callback_data="f_torque")],
        [InlineKeyboardButton(text="◀️ Назад",                          callback_data="menu")],
    ])


# ═══════════════════════════════════════════════
#  MATPLOTLIB STYLE
# ═══════════════════════════════════════════════
def apply_style():
    plt.style.use("dark_background")
    plt.rcParams.update({
        "figure.facecolor": "#0c0f1a",
        "axes.facecolor":   "#111827",
        "axes.edgecolor":   "#1e2a3a",
        "grid.color":       "#1e2a3a",
        "text.color":       "#e2e8f0",
        "axes.labelcolor":  "#94a3b8",
        "xtick.color":      "#64748b",
        "ytick.color":      "#64748b",
        "font.family":      "monospace",
    })


# ═══════════════════════════════════════════════
#  /start
# ═══════════════════════════════════════════════
@dp.message(CommandStart())
async def cmd_start(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer(
        "👋 Привет! Я <b>Помощник студента</b> 🎓\n\n"
        "Помогу быстро:\n"
        "• построить <b>график</b> по данным\n"
        "• сделать <b>интерполяцию</b>\n"
        "• выполнить <b>инженерный расчёт</b>\n"
        "• сформировать <b>блок отчёта</b>\n\n"
        "Выбери действие 👇",
        parse_mode="HTML",
        reply_markup=main_menu()
    )

@dp.message(Command("menu"))
async def cmd_menu(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Главное меню 👇", reply_markup=main_menu())

@dp.callback_query(F.data == "menu")
async def cb_menu(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.message.edit_text("Главное меню 👇", reply_markup=main_menu())


# ═══════════════════════════════════════════════
#  GRAPH
# ═══════════════════════════════════════════════
@dp.callback_query(F.data == "graph")
async def cb_graph(cb: CallbackQuery, state: FSMContext):
    await state.set_state(GraphState.waiting_x)
    await cb.message.edit_text(
        "📈 <b>Построение графика</b>\n\n"
        "Шаг 1/5 · Введи значения оси <b>X</b> через пробел или запятую:\n"
        "<code>0 1 2 3 4 5</code>",
        parse_mode="HTML", reply_markup=back_menu()
    )

@dp.message(GraphState.waiting_x)
async def graph_x(msg: Message, state: FSMContext):
    try:
        xs = list(map(float, msg.text.replace(",", " ").split()))
        if len(xs) < 2: raise ValueError
    except:
        await msg.answer("❌ Не распознал числа. Попробуй ещё раз:\n<code>0 1 2 3 4 5</code>", parse_mode="HTML")
        return
    await state.update_data(xs=xs)
    await state.set_state(GraphState.waiting_y)
    await msg.answer(
        f"✅ X принят: {xs}\n\n"
        f"Шаг 2/5 · Введи значения <b>Y</b> ({len(xs)} чисел):",
        parse_mode="HTML"
    )

@dp.message(GraphState.waiting_y)
async def graph_y(msg: Message, state: FSMContext):
    data = await state.get_data()
    xs = data["xs"]
    try:
        ys = list(map(float, msg.text.replace(",", " ").split()))
        if len(ys) != len(xs): raise ValueError(f"нужно {len(xs)} чисел, получено {len(ys)}")
    except ValueError as e:
        await msg.answer(f"❌ Ошибка: {e}\nПопробуй ещё раз:")
        return
    await state.update_data(ys=ys)
    await state.set_state(GraphState.waiting_title)
    await msg.answer("Шаг 3/5 · Название графика (или напиши <code>-</code> чтобы пропустить):", parse_mode="HTML")

@dp.message(GraphState.waiting_title)
async def graph_title(msg: Message, state: FSMContext):
    await state.update_data(title=msg.text if msg.text != "-" else "")
    await state.set_state(GraphState.waiting_xlabel)
    await msg.answer("Шаг 4/5 · Подпись оси X (или <code>-</code>):", parse_mode="HTML")

@dp.message(GraphState.waiting_xlabel)
async def graph_xlabel(msg: Message, state: FSMContext):
    await state.update_data(xlabel=msg.text if msg.text != "-" else "X")
    await state.set_state(GraphState.waiting_ylabel)
    await msg.answer("Шаг 5/5 · Подпись оси Y (или <code>-</code>):", parse_mode="HTML")

@dp.message(GraphState.waiting_ylabel)
async def graph_build(msg: Message, state: FSMContext):
    await state.update_data(ylabel=msg.text if msg.text != "-" else "Y")
    data = await state.get_data()
    xs, ys = data["xs"], data["ys"]

    apply_style()
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(xs, ys, color="#00e5b0", linewidth=2.5, marker="o",
            markersize=6, markerfacecolor="#0c0f1a", markeredgecolor="#00e5b0", markeredgewidth=2)
    ax.set_title(data.get("title", ""), color="#e2e8f0", fontsize=14, pad=12)
    ax.set_xlabel(data.get("xlabel", "X"))
    ax.set_ylabel(data.get("ylabel", "Y"))
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    plt.close(fig)
    buf.seek(0)

    caption = (
        f"📈 <b>{data.get('title') or 'График'}</b>\n"
        f"X: {xs}\nY: {ys}"
    )
    await msg.answer_photo(
        BufferedInputFile(buf.read(), filename="graph.png"),
        caption=caption, parse_mode="HTML", reply_markup=main_menu()
    )
    await state.clear()


# ═══════════════════════════════════════════════
#  INTERPOLATION
# ═══════════════════════════════════════════════
@dp.callback_query(F.data == "interp")
async def cb_interp(cb: CallbackQuery, state: FSMContext):
    await state.set_state(InterpState.waiting_points)
    await cb.message.edit_text(
        "〰 <b>Интерполяция</b>\n\n"
        "Введи точки — каждая с новой строки в формате <code>x,y</code>:\n\n"
        "<code>0,0\n1,1\n2,4\n3,9\n4,16</code>",
        parse_mode="HTML", reply_markup=back_menu()
    )

@dp.message(InterpState.waiting_points)
async def interp_points(msg: Message, state: FSMContext):
    pts = []
    for line in msg.text.strip().splitlines():
        parts = line.replace(";", ",").replace(" ", ",").split(",")
        try:
            pts.append((float(parts[0]), float(parts[1])))
        except:
            pass
    if len(pts) < 2:
        await msg.answer("❌ Нужно минимум 2 точки в формате <code>x,y</code>", parse_mode="HTML")
        return
    await state.update_data(pts=pts)
    await state.set_state(InterpState.waiting_method)
    await msg.answer("Выбери метод интерполяции:", reply_markup=interp_method_kb())

@dp.callback_query(F.data.in_({"m_linear", "m_cubic"}))
async def interp_method(cb: CallbackQuery, state: FSMContext):
    method = "linear" if cb.data == "m_linear" else "cubic"
    await state.update_data(method=method)
    await state.set_state(InterpState.waiting_target)
    await cb.message.edit_text(
        f"Метод: <b>{'линейная' if method == 'linear' else 'кубический сплайн'}</b>\n\n"
        "Введи значение <b>X</b>, для которого найти Y:",
        parse_mode="HTML"
    )

@dp.message(InterpState.waiting_target)
async def interp_compute(msg: Message, state: FSMContext):
    try:
        tx = float(msg.text.replace(",", "."))
    except:
        await msg.answer("❌ Введи число:")
        return

    data = await state.get_data()
    pts    = sorted(data["pts"], key=lambda p: p[0])
    method = data["method"]
    xs_raw = [p[0] for p in pts]
    ys_raw = [p[1] for p in pts]

    kind = "linear" if method == "linear" else "cubic"
    f    = interpolate.interp1d(xs_raw, ys_raw, kind=kind, fill_value="extrapolate")
    ty   = float(f(tx))

    # curve
    x_curve = np.linspace(min(xs_raw), max(xs_raw), 300)
    y_curve = f(x_curve)

    apply_style()
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(x_curve, y_curve, color="#0ea5e9", linewidth=2.5, label="интерполяция")
    ax.scatter(xs_raw, ys_raw, color="#00e5b0", zorder=5, s=60, label="исходные точки")
    ax.axvline(tx, color="#f59e0b", linestyle="--", linewidth=1.5, label=f"x={tx}")
    ax.scatter([tx], [ty], color="#f59e0b", zorder=6, s=80)
    ax.set_title(f"Интерполяция ({kind})", color="#e2e8f0", fontsize=13)
    ax.set_xlabel("X"); ax.set_ylabel("Y")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(fontsize=10)
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    plt.close(fig)
    buf.seek(0)

    caption = (
        f"〰 <b>Результат интерполяции</b>\n"
        f"Метод: {kind}\n\n"
        f"f(<code>{tx}</code>) ≈ <b>{ty:.5f}</b>"
    )
    await msg.answer_photo(
        BufferedInputFile(buf.read(), filename="interp.png"),
        caption=caption, parse_mode="HTML", reply_markup=main_menu()
    )
    await state.clear()


# ═══════════════════════════════════════════════
#  CALC
# ═══════════════════════════════════════════════
FORMULAS = {
    "f_thermal": {
        "name": "Тепловая мощность",
        "formula": "Q = m · c · ΔT",
        "fields": ["m (масса, кг)", "c (теплоёмкость, Дж/кг·К)", "dT (ΔT, К)"],
        "keys": ["m", "c", "dT"],
        "compute": lambda v: (v["m"] * v["c"] * v["dT"], "Дж",
                              f"Q = {v['m']} · {v['c']} · {v['dT']}"),
    },
    "f_eff": {
        "name": "КПД",
        "formula": "η = A_пол / A_затр × 100%",
        "fields": ["Au (полезная работа, Дж)", "Ai (затраченная работа, Дж)"],
        "keys": ["Au", "Ai"],
        "compute": lambda v: (v["Au"] / v["Ai"] * 100, "%",
                              f"η = {v['Au']} / {v['Ai']} × 100"),
    },
    "f_pressure": {
        "name": "Давление",
        "formula": "P = F / A",
        "fields": ["F (сила, Н)", "A (площадь, м²)"],
        "keys": ["F", "A"],
        "compute": lambda v: (v["F"] / v["A"], "Па",
                              f"P = {v['F']} / {v['A']}"),
    },
    "f_torque": {
        "name": "Момент силы",
        "formula": "M = F · r",
        "fields": ["F (сила, Н)", "r (плечо, м)"],
        "keys": ["F", "r"],
        "compute": lambda v: (v["F"] * v["r"], "Н·м",
                              f"M = {v['F']} · {v['r']}"),
    },
}

@dp.callback_query(F.data == "calc")
async def cb_calc(cb: CallbackQuery, state: FSMContext):
    await state.set_state(CalcState.waiting_formula)
    await cb.message.edit_text(
        "⚙️ <b>Инженерный расчёт</b>\n\nВыбери формулу:",
        parse_mode="HTML", reply_markup=calc_formula_kb()
    )

@dp.callback_query(F.data.startswith("f_"))
async def calc_formula_chosen(cb: CallbackQuery, state: FSMContext):
    fkey = cb.data
    if fkey not in FORMULAS:
        return
    f = FORMULAS[fkey]
    await state.update_data(fkey=fkey, field_idx=0, values={})
    await state.set_state(CalcState.waiting_values)
    fields_txt = "\n".join(f"  {i+1}. {fi}" for i, fi in enumerate(f["fields"]))
    await cb.message.edit_text(
        f"⚙️ <b>{f['name']}</b>\n"
        f"Формула: <code>{f['formula']}</code>\n\n"
        f"Введи значения по одному.\n\n"
        f"Шаг 1 · <b>{f['fields'][0]}</b>:",
        parse_mode="HTML"
    )

@dp.message(CalcState.waiting_values)
async def calc_values(msg: Message, state: FSMContext):
    data  = await state.get_data()
    fkey  = data["fkey"]
    f     = FORMULAS[fkey]
    idx   = data["field_idx"]
    vals  = data["values"]

    try:
        v = float(msg.text.replace(",", "."))
    except:
        await msg.answer(f"❌ Введи число для: <b>{f['fields'][idx]}</b>", parse_mode="HTML")
        return

    key = f["keys"][idx]
    vals[key] = v
    idx += 1
    await state.update_data(field_idx=idx, values=vals)

    if idx < len(f["fields"]):
        await msg.answer(
            f"✅ Принято: {key} = {v}\n\n"
            f"Шаг {idx+1} · <b>{f['fields'][idx]}</b>:",
            parse_mode="HTML"
        )
    else:
        result, unit, expr = f["compute"](vals)
        answer = (
            f"⚙️ <b>{f['name']}</b>\n"
            f"Формула: <code>{f['formula']}</code>\n\n"
            f"Подстановка: <code>{expr} = {result:.4f} {unit}</code>\n\n"
            f"<b>Результат: {result:.4f} {unit}</b>"
        )
        await msg.answer(answer, parse_mode="HTML", reply_markup=main_menu())
        await state.clear()


# ═══════════════════════════════════════════════
#  REPORT (stub)
# ═══════════════════════════════════════════════
@dp.callback_query(F.data == "report")
async def cb_report(cb: CallbackQuery):
    await cb.message.edit_text(
        "📄 <b>Генерация отчёта</b>\n\n"
        "🔧 Функция в разработке.\n\n"
        "Скоро: бот будет формировать готовый блок текста с формулами и выводом, "
        "который можно вставить прямо в Word/PDF.",
        parse_mode="HTML", reply_markup=back_menu()
    )


# ═══════════════════════════════════════════════
#  RUN
# ═══════════════════════════════════════════════
async def main():
    print("🤖 Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
