import argparse
import json
import math
import random
import shlex
import sys
from pathlib import Path

DATA_FILE = Path(__file__).with_name("tasks.json")
DEFAULT_PDF = "menu.pdf"
DISCOUNTS = [0, 5, 10, 15, 20, 25, 30]
DISCOUNT_WEIGHTS = [40, 25, 15, 9, 6, 3, 2]

def normalize(item):
    return {
        "name": item.get("name", item.get("text", "")),
        "price": item.get("price", 0),
        "sold_out": item.get("sold_out", item.get("done", False)),
        "discount": item.get("discount", 0),
    }


def load_items():
    if not DATA_FILE.exists():
        return []
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return [normalize(i) for i in json.load(f)]
    except (json.JSONDecodeError, OSError, AttributeError):
        print("😿 Файл даних пошкоджено, починаємо з порожнього меню.")
        return []


def save_items(items):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)


def clean_name(text):
    text = (text or "").strip()
    if not text:
        print("😾 Помилка: назва позиції не може бути порожньою.")
        sys.exit(1)
    return text


def price_type(value):
    try:
        number = float(value.replace(",", "."))
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"'{value}' — це не число. Приклад: 85 або 85.50"
        )
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("ціна має бути більшою за 0")
    return round(number, 2)


def get_index(items, number):
    if not items:
        print("😿 Меню порожнє.")
        sys.exit(1)
    if number < 1 or number > len(items):
        print(f"😾 Помилка: невалідний номер {number}. Доступні: 1–{len(items)}.")
        sys.exit(1)
    return number - 1


def fmt(price):
    return f"{price:.2f}".rstrip("0").rstrip(".")


def final_price(item):
    return round(item["price"] * (1 - item["discount"] / 100), 2)


def price_str(item):
    if item["discount"]:
        return (f"{fmt(item['price'])} → {fmt(final_price(item))} грн "
                f"(-{item['discount']}%)")
    return f"{fmt(item['price'])} грн"


def cmd_add(args):
    name = clean_name(args.name)
    items = load_items()
    items.append({"name": name, "price": args.price, "sold_out": False, "discount": 0})
    save_items(items)
    print(f"🐾 Додано позицію №{len(items)}: {name} — {fmt(args.price)} грн")


def cmd_show(args):
    items = load_items()
    if not items:
        print("😺 Меню поки порожнє. Додайте позицію: add \"назва\" ціна")
        return
    print("☕🐱 Меню котячої кав'ярні:")
    for i, it in enumerate(items, 1):
        if it["sold_out"]:
            print(f"  {i}. ❌ {it['name']} — {price_str(it)} (нема кавусі)")
        else:
            mark = "🎉" if it["discount"] else "☕"
            print(f"  {i}. {mark} {it['name']} — {price_str(it)}")
    available = sum(not it["sold_out"] for it in items)
    print(f"В наявності: {available}/{len(items)}")


def cmd_edit(args):
    items = load_items()
    idx = get_index(items, args.number)
    items[idx]["name"] = clean_name(args.name)
    items[idx]["price"] = args.price
    items[idx]["discount"] = 0
    save_items(items)
    print(f"✏️ Позицію №{args.number} змінено: "
          f"{items[idx]['name']} — {fmt(args.price)} грн")


def cmd_out(args):
    items = load_items()
    idx = get_index(items, args.number)
    items[idx]["sold_out"] = True
    save_items(items)
    print(f"❌ Нема кавусі: {items[idx]['name']}")


def cmd_restock(args):
    items = load_items()
    idx = get_index(items, args.number)
    items[idx]["sold_out"] = False
    save_items(items)
    print(f"📦 Знову в наявності: {items[idx]['name']}")


def cmd_delete(args):
    items = load_items()
    idx = get_index(items, args.number)
    removed = items.pop(idx)
    save_items(items)
    print(f"🗑️ Видалено: {removed['name']}")


def available_items(items):
    return [(i, it) for i, it in enumerate(items, 1) if not it["sold_out"]]


def cmd_random(args):
    items = load_items()
    if not items:
        print("😿 Меню порожнє — нічого обирати.")
        return
    available = available_items(items)
    if not available:
        print("😿 Усе закінчилось, котики чекають на поставку!")
        return
    number, item = random.choice(available)
    print(f"🎲 Котики радять №{number}: {item['name']} — {price_str(item)}")


def cmd_discount(args):
    items = load_items()
    if not items:
        print("😿 Меню порожнє — знижку давати нема на що.")
        return
    available = available_items(items)
    if not available:
        print("😿 Усе закінчилось — знижку давати нема на що.")
        return
    for it in items:
        it["discount"] = 0
    percent = random.choices(DISCOUNTS, weights=DISCOUNT_WEIGHTS)[0]
    if percent == 0:
        save_items(items)
        print("😼 Сьогодні без знижки. Спробуйте щастя іншого разу!")
        return
    number, item = random.choice(available)
    item["discount"] = percent
    save_items(items)
    print(f"🎉 Акція дня! №{number}: {item['name']} — {price_str(item)}")


def cmd_print(args):
    """Зберігає меню у PDF (сервіс Printer). Працює для CLI, REPL, GUI і WEB."""
    output = getattr(args, "output", None) or DEFAULT_PDF
    only = getattr(args, "only", None) or "all"
    qr = getattr(args, "qr", None)

    items = load_items()
    if not items:
        print("😿 Меню порожнє — нічого друкувати.")
        return
    try:
        from printer import Printer
    except ImportError as e:
        print("😾 Для друку потрібні бібліотеки: "
              f"pip install -r requirements.txt ({e})")
        return
    try:
        printer = Printer(items, only=None if only == "all" else only, qr_data=qr)
        path = printer.save(output)
    except ValueError as e:
        print(f"😿 {e}")
        return
    except (RuntimeError, OSError) as e:
        print(f"😾 Не вдалося створити PDF: {e}")
        return
    print(f"🖨️ PDF збережено: {path}")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="taskhub", description="TaskHub CLI 🐱 — меню котячої кав'ярні"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("add", help="додати позицію")
    p.add_argument("name", help="назва позиції")
    p.add_argument("price", type=price_type, help="ціна, грн")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("show", help="показати все меню")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("edit", help="змінити назву та ціну")
    p.add_argument("number", type=int, help="номер позиції")
    p.add_argument("name", help="нова назва")
    p.add_argument("price", type=price_type, help="нова ціна, грн")
    p.set_defaults(func=cmd_edit)

    p = sub.add_parser("out", help="позначити, що позиція закінчилась")
    p.add_argument("number", type=int, help="номер позиції")
    p.set_defaults(func=cmd_out)

    p = sub.add_parser("restock", help="позиція знову в наявності")
    p.add_argument("number", type=int, help="номер позиції")
    p.set_defaults(func=cmd_restock)

    p = sub.add_parser("delete", help="видалити позицію")
    p.add_argument("number", type=int, help="номер позиції")
    p.set_defaults(func=cmd_delete)

    p = sub.add_parser("random", help="випадкова позиція в наявності")
    p.set_defaults(func=cmd_random)

    p = sub.add_parser("discount", help="випадкова знижка на випадкову позицію")
    p.set_defaults(func=cmd_discount)

    p = sub.add_parser("print", help="зберегти меню у PDF (зі статусами та QR-кодом)")
    p.add_argument("-o", "--output", default=DEFAULT_PDF,
                   help=f"ім'я PDF-файлу (за замовчуванням {DEFAULT_PDF})")
    p.add_argument("--only", choices=["all", "available", "sold_out"], default="all",
                   help="які позиції друкувати")
    p.add_argument("--qr", default=None,
                   help="текст або посилання для QR-коду (за замовчуванням — меню)")
    p.set_defaults(func=cmd_print)

    return parser


HELP_TEXT = """
☕🐱 Ласкаво просимо до котячої кав'ярні!
Команди:
  add                       — додати позицію
  show                      — показати меню
  edit                      — змінити позицію
  out                       — позиція закінчилась
  restock                   — позиція знову є
  delete                    — видалити позицію
  random                    — випадкова позиція в наявності
  discount                  — випадкова знижка (акція дня)
  print [-o файл.pdf]       — зберегти меню у PDF з QR-кодом
                              (--only available|sold_out, --qr "текст")
  help                      — показати цю підказку
  exit                      — вийти
"""


def interactive():
    """Інтерактивний режим (REPL): запускається, якщо не передано аргументів."""
    parser = build_parser()
    print(HELP_TEXT)
    while True:
        try:
            line = input("🐱> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n😺 До зустрічі!")
            break
        if not line:
            continue
        if line.lower() in ("exit", "quit", "q"):
            print("😺 До зустрічі!")
            break
        if line.lower() in ("help", "?"):
            print(HELP_TEXT)
            continue
        try:
            args = parser.parse_args(shlex.split(line))
            args.func(args)
        except SystemExit:
            pass
        except ValueError:
            print("😾 Помилка: незакриті лапки в команді.")


def main():
    if len(sys.argv) == 1:
        interactive()
    else:
        args = build_parser().parse_args()
        args.func(args)


if __name__ == "__main__":
    main()
