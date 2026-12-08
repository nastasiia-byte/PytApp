"""CLI на typer. Запуск: python taskhub_typer.py print -o menu.pdf"""
from argparse import ArgumentTypeError, Namespace
from enum import Enum
from typing import Optional

import typer

import taskhub

app = typer.Typer(help="TaskHub (typer) 🐱 — меню котячої кав'ярні",
                  no_args_is_help=True)


class Only(str, Enum):
    all = "all"
    available = "available"
    sold_out = "sold_out"


def parse_price(value: str) -> float:
    try:
        return taskhub.price_type(value)
    except ArgumentTypeError as e:
        raise typer.BadParameter(str(e))


@app.command("add", help="додати позицію")
def add(name: str, price: str):
    taskhub.cmd_add(Namespace(name=name, price=parse_price(price)))


@app.command("show", help="показати все меню")
def show():
    taskhub.cmd_show(Namespace())


@app.command("edit", help="змінити назву та ціну")
def edit(number: int, name: str, price: str):
    taskhub.cmd_edit(Namespace(number=number, name=name, price=parse_price(price)))


@app.command("out", help="позначити, що позиція закінчилась")
def out(number: int):
    taskhub.cmd_out(Namespace(number=number))


@app.command("restock", help="позиція знову в наявності")
def restock(number: int):
    taskhub.cmd_restock(Namespace(number=number))


@app.command("delete", help="видалити позицію")
def delete(number: int):
    taskhub.cmd_delete(Namespace(number=number))


@app.command("random", help="випадкова позиція в наявності")
def random_item():
    taskhub.cmd_random(Namespace())


@app.command("discount", help="випадкова знижка на випадкову позицію")
def discount():
    taskhub.cmd_discount(Namespace())


@app.command("print", help="зберегти меню у PDF (зі статусами та QR-кодом)")
def print_cmd(
    output: str = typer.Option(taskhub.DEFAULT_PDF, "--output", "-o",
                               help="ім'я PDF-файлу"),
    only: Only = typer.Option(Only.all, "--only", help="які позиції друкувати"),
    qr: Optional[str] = typer.Option(None, "--qr",
                                     help="текст або посилання для QR-коду"),
):
    taskhub.cmd_print(Namespace(output=output, only=only.value, qr=qr))


if __name__ == "__main__":
    app()
