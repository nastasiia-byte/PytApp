"""CLI на click. Запуск: python taskhub_click.py print -o menu.pdf"""
from argparse import ArgumentTypeError, Namespace

import click

import taskhub


class PriceType(click.ParamType):
    name = "ціна"

    def convert(self, value, param, ctx):
        try:
            return taskhub.price_type(str(value))
        except ArgumentTypeError as e:
            self.fail(str(e), param, ctx)


PRICE = PriceType()


@click.group(help="TaskHub (click) 🐱 — меню котячої кав'ярні")
def cli():
    pass


@cli.command("add", help="додати позицію")
@click.argument("name")
@click.argument("price", type=PRICE)
def add(name, price):
    taskhub.cmd_add(Namespace(name=name, price=price))


@cli.command("show", help="показати все меню")
def show():
    taskhub.cmd_show(Namespace())


@cli.command("edit", help="змінити назву та ціну")
@click.argument("number", type=int)
@click.argument("name")
@click.argument("price", type=PRICE)
def edit(number, name, price):
    taskhub.cmd_edit(Namespace(number=number, name=name, price=price))


@cli.command("out", help="позначити, що позиція закінчилась")
@click.argument("number", type=int)
def out(number):
    taskhub.cmd_out(Namespace(number=number))


@cli.command("restock", help="позиція знову в наявності")
@click.argument("number", type=int)
def restock(number):
    taskhub.cmd_restock(Namespace(number=number))


@cli.command("delete", help="видалити позицію")
@click.argument("number", type=int)
def delete(number):
    taskhub.cmd_delete(Namespace(number=number))


@cli.command("random", help="випадкова позиція в наявності")
def random_item():
    taskhub.cmd_random(Namespace())


@cli.command("discount", help="випадкова знижка на випадкову позицію")
def discount():
    taskhub.cmd_discount(Namespace())


@cli.command("print", help="зберегти меню у PDF (зі статусами та QR-кодом)")
@click.option("-o", "--output", default=taskhub.DEFAULT_PDF, show_default=True,
              type=click.Path(dir_okay=False), help="ім'я PDF-файлу")
@click.option("--only", type=click.Choice(["all", "available", "sold_out"]),
              default="all", show_default=True, help="які позиції друкувати")
@click.option("--qr", default=None, help="текст або посилання для QR-коду")
def print_cmd(output, only, qr):
    taskhub.cmd_print(Namespace(output=output, only=only, qr=qr))


if __name__ == "__main__":
    cli()
