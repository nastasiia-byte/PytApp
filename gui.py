import contextlib
import io
from argparse import ArgumentTypeError, Namespace

import FreeSimpleGUI as sg

import taskhub

HEADINGS = ["№", "Назва", "Ціна, грн", "Знижка", "До сплати, грн", "Статус"]


def run_cmd(func, **kwargs):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            func(Namespace(**kwargs))
    except SystemExit:
        pass
    return buf.getvalue().strip()


def table_data():
    rows = []
    for i, it in enumerate(taskhub.load_items(), 1):
        status = "Нема кавусі" if it["sold_out"] else "В наявності"
        discount = f"-{it['discount']}%" if it["discount"] else ""
        rows.append([
            i,
            it["name"],
            taskhub.fmt(it["price"]),
            discount,
            taskhub.fmt(taskhub.final_price(it)),
            status,
        ])
    return rows


def refresh(window, status=None, ok=True):
    window["-TABLE-"].update(values=table_data())
    if status is not None:
        set_status(window, status, ok)


def set_status(window, text, ok=True):
    window["-STATUS-"].update(text, text_color="#1a7f37" if ok else "#c62828")


def read_form(values):
    name = (values["-NAME-"] or "").strip()
    if not name:
        return None, None, "😾 Назва позиції не може бути порожньою."
    try:
        price = taskhub.price_type((values["-PRICE-"] or "").strip())
    except ArgumentTypeError as e:
        return None, None, f"😾 Некоректна ціна: {e}"
    return name, price, None


def selected_number(values):
    sel = values["-TABLE-"]
    if not sel:
        return None
    return sel[0] + 1


def clear_form(window):
    window["-NAME-"].update("")
    window["-PRICE-"].update("")


def make_window():
    sg.theme("LightBrown1")
    font = ("Helvetica", 14)

    form = [
        [sg.Text("Назва", size=(8, 1)), sg.Input(key="-NAME-", size=(30, 1))],
        [sg.Text("Ціна, грн", size=(8, 1)), sg.Input(key="-PRICE-", size=(30, 1))],
    ]
    buttons_1 = [
        sg.Button("Додати", key="-ADD-"),
        sg.Button("Редагувати", key="-EDIT-"),
        sg.Button("Видалити", key="-DELETE-"),
    ]
    buttons_2 = [
        sg.Button("Нема кавусі", key="-OUT-"),
        sg.Button("Знову є", key="-RESTOCK-"),
        sg.Button("Випадкова позиція", key="-RANDOM-"),
        sg.Button("Знижка дня", key="-DISCOUNT-"),
    ]
    # окремий віджет сервісу Printer
    buttons_3 = [
        sg.Button("Друк у PDF", key="-PRINT-"),
    ]
    table = sg.Table(
        values=table_data(),
        headings=HEADINGS,
        key="-TABLE-",
        auto_size_columns=False,
        col_widths=[4, 24, 10, 8, 14, 13],
        pad=((5, 5), (8, 8)),
        justification="center",
        num_rows=12,
        select_mode=sg.TABLE_SELECT_MODE_BROWSE,
        enable_events=True,
        expand_x=True,
    )

    layout = [
        [sg.Text("☕🐱 Меню котячої кав'ярні", font=("Helvetica", 20, "bold"))],
        *form,
        buttons_1,
        [table],
        buttons_2,
        buttons_3,
        [sg.Text("", key="-STATUS-", size=(70, 2))],
        [sg.Button("Вихід", key="-EXIT-")],
    ]
    return sg.Window("TaskHub GUI", layout, font=font, finalize=True)


def main():
    window = make_window()

    while True:
        event, values = window.read()

        if event in (sg.WIN_CLOSED, "-EXIT-"):
            break

        if event == "-TABLE-":
            number = selected_number(values)
            if number is not None:
                item = taskhub.load_items()[number - 1]
                window["-NAME-"].update(item["name"])
                window["-PRICE-"].update(taskhub.fmt(item["price"]))
            continue

        if event == "-ADD-":
            name, price, error = read_form(values)
            if error:
                set_status(window, error, ok=False)
                continue
            msg = run_cmd(taskhub.cmd_add, name=name, price=price)
            clear_form(window)
            refresh(window, msg)

        elif event == "-EDIT-":
            number = selected_number(values)
            if number is None:
                set_status(window, "😾 Спочатку оберіть позицію в таблиці.", ok=False)
                continue
            name, price, error = read_form(values)
            if error:
                set_status(window, error, ok=False)
                continue
            msg = run_cmd(taskhub.cmd_edit, number=number, name=name, price=price)
            refresh(window, msg)

        elif event == "-DELETE-":
            number = selected_number(values)
            if number is None:
                set_status(window, "😾 Спочатку оберіть позицію в таблиці.", ok=False)
                continue
            if sg.popup_yes_no(f"Видалити позицію №{number}?", title="Підтвердження") != "Yes":
                continue
            msg = run_cmd(taskhub.cmd_delete, number=number)
            clear_form(window)
            refresh(window, msg)

        elif event in ("-OUT-", "-RESTOCK-"):
            number = selected_number(values)
            if number is None:
                set_status(window, "😾 Спочатку оберіть позицію в таблиці.", ok=False)
                continue
            func = taskhub.cmd_out if event == "-OUT-" else taskhub.cmd_restock
            msg = run_cmd(func, number=number)
            refresh(window, msg)

        elif event == "-RANDOM-":
            msg = run_cmd(taskhub.cmd_random)
            set_status(window, msg)
            sg.popup(msg, title="Котики радять")

        elif event == "-DISCOUNT-":
            msg = run_cmd(taskhub.cmd_discount)
            refresh(window, msg)
            sg.popup(msg, title="Акція дня")

        elif event == "-PRINT-":
            path = sg.popup_get_file(
                "Куди зберегти PDF?",
                title="Друк у PDF",
                save_as=True,
                default_extension=".pdf",
                default_path=taskhub.DEFAULT_PDF,
                file_types=(("PDF", "*.pdf"),),
            )
            if not path:
                continue
            msg = run_cmd(taskhub.cmd_print, output=path, only="all", qr=None)
            set_status(window, msg, ok=msg.startswith("🖨️"))

    window.close()


if __name__ == "__main__":
    main()
