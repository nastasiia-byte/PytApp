import contextlib
import io
import json
import uuid
from argparse import ArgumentTypeError, Namespace
from pathlib import Path

import streamlit as st

import taskhub

_tab_icon = next(
    (
        str(p)
        for ext in (".png", ".jpg", ".jpeg", ".webp")
        if (p := Path(__file__).with_name("images") / f"favicon{ext}").exists()
    ),
    None,
)
st.set_page_config(page_title="Меню", page_icon=_tab_icon or "☕", layout="wide")

IMG_DIR = Path(__file__).with_name("images")
ITEMS_DIR = IMG_DIR / "items"
PHOTOS_FILE = IMG_DIR / "photos.json"
ALLOWED_EXT = (".png", ".jpg", ".jpeg", ".webp")
MAX_IMAGE_MB = 5
ITEMS_DIR.mkdir(parents=True, exist_ok=True)


def run_cmd(func, **kwargs):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            func(Namespace(**kwargs))
    except SystemExit:
        pass
    return buf.getvalue().strip()


def table_rows(items, only=None):
    rows = []
    for i, it in enumerate(items, 1):
        if only == "available" and it["sold_out"]:
            continue
        if only == "sold_out" and not it["sold_out"]:
            continue
        rows.append({
            "№": i,
            "Назва": it["name"],
            "Ціна, грн": taskhub.fmt(it["price"]),
            "Знижка": f"-{it['discount']}%" if it["discount"] else "",
            "До сплати, грн": taskhub.fmt(taskhub.final_price(it)),
            "Статус": "Нема кавусі" if it["sold_out"] else "В наявності",
        })
    return rows


def find_image(stem):
    for ext in ALLOWED_EXT:
        path = IMG_DIR / f"{stem}{ext}"
        if path.exists():
            return str(path)
    return None


def find_banner():
    return find_image("banner")


def show_banner():
    banner = find_banner()
    if banner:
        st.image(banner)


def load_photos():
    try:
        with open(PHOTOS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_photos(data):
    with open(PHOTOS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def photo_for(name):
    filename = load_photos().get(name)
    if filename:
        path = ITEMS_DIR / filename
        if path.exists():
            return str(path)
    return None


def check_image(uploaded):
    if uploaded is None:
        return "😾 Оберіть файл із зображенням."
    if Path(uploaded.name).suffix.lower() not in ALLOWED_EXT:
        return "😾 Підтримуються лише PNG, JPG, JPEG, WEBP."
    if uploaded.size > MAX_IMAGE_MB * 1024 * 1024:
        return f"😾 Файл завеликий (максимум {MAX_IMAGE_MB} МБ)."
    try:
        from PIL import Image
        Image.open(uploaded).verify()
        uploaded.seek(0)
    except Exception:
        return "😾 Цей файл не схожий на зображення."
    return None


def delete_photo(name):
    data = load_photos()
    filename = data.pop(name, None)
    if filename:
        (ITEMS_DIR / filename).unlink(missing_ok=True)
        save_photos(data)


def save_photo(name, uploaded):
    delete_photo(name)
    filename = f"{uuid.uuid4().hex}{Path(uploaded.name).suffix.lower()}"
    with open(ITEMS_DIR / filename, "wb") as f:
        f.write(uploaded.getbuffer())
    data = load_photos()
    data[name] = filename
    save_photos(data)


def move_photo(old_name, new_name):
    if old_name == new_name:
        return
    data = load_photos()
    if old_name in data:
        data[new_name] = data.pop(old_name)
        save_photos(data)


def name_in_use(name):
    return any(it["name"] == name for it in taskhub.load_items())


def check_name(text):
    name = (text or "").strip()
    if not name:
        return None, "😾 Назва позиції не може бути порожньою."
    return name, None


def check_price(text):
    try:
        return taskhub.price_type((text or "").strip()), None
    except ArgumentTypeError as e:
        return None, f"😾 Некоректна ціна: {e}"


def flash(message, ok=True):
    st.session_state["flash"] = (message, ok)


def show_flash():
    if "flash" in st.session_state:
        message, ok = st.session_state.pop("flash")
        (st.success if ok else st.error)(message)


def page_menu():
    logo = find_image("logo")
    if logo:
        c_logo, c_title = st.columns([1, 9], vertical_alignment="center")
        c_logo.image(logo)
        c_title.title("Меню котячої кав'ярні")
    else:
        st.title("Меню котячої кав'ярні")
    items = taskhub.load_items()
    if not items:
        st.info("😺 Меню поки порожнє. Додайте позицію на сторінці «Додати».")
        return

    available = sum(not it["sold_out"] for it in items)
    discounted = sum(1 for it in items if it["discount"])
    c1, c2, c3 = st.columns(3)
    c1.metric("Усього позицій", len(items))
    c2.metric("В наявності", available)
    c3.metric("Зі знижкою", discounted)

    choice = st.radio(
        "Показати",
        ["Усі", "В наявності", "Нема кавусі"],
        horizontal=True,
    )
    only = {"Усі": None, "В наявності": "available", "Нема кавусі": "sold_out"}[choice]
    rows = table_rows(items, only)
    if not rows:
        st.info("За цим фільтром нічого немає.")
        return

    tab_cards, tab_table = st.tabs(["🖼️ Картки", "📋 Таблиця"])

    with tab_table:
        st.dataframe(rows, hide_index=True)

    with tab_cards:
        shown = [(r["№"], items[r["№"] - 1]) for r in rows]
        per_row = 3
        for start in range(0, len(shown), per_row):
            cols = st.columns(per_row)
            for col, (number, it) in zip(cols, shown[start:start + per_row]):
                with col:
                    with st.container(border=True):
                        photo = photo_for(it["name"])
                        if photo:
                            st.image(photo)
                        else:
                            st.caption("📷 Фото немає")
                        st.markdown(f"**{number}. {it['name']}**")
                        st.write(taskhub.price_str(it))
                        st.caption(
                            "❌ Нема кавусі" if it["sold_out"] else "✅ В наявності"
                        )


def page_add():
    st.title("🐾 Додати позицію")
    show_flash()

    with st.form("add_form", clear_on_submit=False):
        name_text = st.text_input("Назва")
        price_text = st.text_input("Ціна, грн", placeholder="Наприклад: 85 або 85.50")
        photo_file = st.file_uploader(
            "Фото (необов'язково)", type=[e.lstrip(".") for e in ALLOWED_EXT]
        )
        submitted = st.form_submit_button("Додати")

    if submitted:
        name, name_err = check_name(name_text)
        price, price_err = check_price(price_text)
        photo_err = check_image(photo_file) if photo_file is not None else None
        if name_err:
            st.error(name_err)
        if price_err:
            st.error(price_err)
        if photo_err:
            st.error(photo_err)
        if not name_err and not price_err and not photo_err:
            msg = run_cmd(taskhub.cmd_add, name=name, price=price)
            if photo_file is not None:
                save_photo(name, photo_file)
            flash(msg)
            st.rerun()


def page_manage():
    st.title("✏️ Керування позиціями")
    show_flash()

    items = taskhub.load_items()
    if not items:
        st.info("😺 Меню порожнє. Спочатку додайте позицію.")
        return

    number = st.selectbox(
        "Оберіть позицію",
        options=list(range(1, len(items) + 1)),
        format_func=lambda n: f"{n}. {items[n - 1]['name']}",
        key="manage_number",
    )
    item = items[number - 1]
    st.caption(
        f"{taskhub.price_str(item)} · "
        f"{'нема кавусі' if item['sold_out'] else 'в наявності'}"
    )

    st.subheader("Редагувати")
    form_key = f"edit_{number}_{item['name']}_{item['price']}"
    with st.form(form_key):
        new_name = st.text_input("Нова назва", value=item["name"])
        new_price = st.text_input("Нова ціна, грн", value=taskhub.fmt(item["price"]))
        saved = st.form_submit_button("Зберегти зміни")

    if saved:
        name, name_err = check_name(new_name)
        price, price_err = check_price(new_price)
        if name_err:
            st.error(name_err)
        if price_err:
            st.error(price_err)
        if not name_err and not price_err:
            old_name = item["name"]
            msg = run_cmd(taskhub.cmd_edit, number=number, name=name, price=price)
            if taskhub.load_items()[number - 1]["name"] == name:
                move_photo(old_name, name)
            flash(msg)
            st.rerun()

    st.subheader("Статус і видалення")
    c1, c2, c3 = st.columns(3)

    if c1.button("❌ Нема кавусі", disabled=item["sold_out"]):
        flash(run_cmd(taskhub.cmd_out, number=number))
        st.rerun()

    if c2.button("📦 Знову є", disabled=not item["sold_out"]):
        flash(run_cmd(taskhub.cmd_restock, number=number))
        st.rerun()

    with c3:
        confirm = st.checkbox("Підтверджую видалення", key=f"confirm_{number}")
        if st.button("🗑️ Видалити"):
            if not confirm:
                st.error("😾 Спочатку поставте галочку підтвердження.")
            else:
                flash(run_cmd(taskhub.cmd_delete, number=number))
                if not name_in_use(item["name"]):
                    delete_photo(item["name"])
                st.session_state.pop("manage_number", None)
                st.rerun()

    st.subheader("Фото")
    current = photo_for(item["name"])
    if current:
        st.image(current, width=250)
    else:
        st.caption("📷 Фото ще не додано.")

    upload = st.file_uploader(
        "Завантажити нове фото",
        type=[e.lstrip(".") for e in ALLOWED_EXT],
        key=f"upload_{number}_{item['name']}",
    )
    p1, p2 = st.columns(2)
    if p1.button("💾 Зберегти фото"):
        err = check_image(upload)
        if err:
            st.error(err)
        else:
            save_photo(item["name"], upload)
            flash(f"🖼️ Фото для «{item['name']}» збережено.")
            st.rerun()
    if p2.button("🗑️ Прибрати фото", disabled=current is None):
        delete_photo(item["name"])
        flash(f"🗑️ Фото для «{item['name']}» прибрано.")
        st.rerun()


def page_specials():
    st.title("🎲 Котячі акції")
    st.write("Випадкова позиція та акція дня — як у TaskHub CLI.")

    c1, c2 = st.columns(2)
    if c1.button("🎲 Випадкова позиція"):
        st.info(run_cmd(taskhub.cmd_random))
    if c2.button("🎉 Знижка дня"):
        msg = run_cmd(taskhub.cmd_discount)
        st.success(msg)

    items = taskhub.load_items()
    discounted = [r for r in table_rows(items) if r["Знижка"]]
    if discounted:
        st.subheader("Зараз діє знижка")
        st.dataframe(discounted, hide_index=True)


def page_print():
    st.title("🖨️ Друк меню у PDF")

    items = taskhub.load_items()
    if not items:
        st.info("😺 Меню порожнє — нічого друкувати.")
        return

    choice = st.radio(
        "Що друкувати",
        ["Усі", "В наявності", "Нема кавусі"],
        horizontal=True,
        key="print_filter",
    )
    only = {"Усі": None, "В наявності": "available", "Нема кавусі": "sold_out"}[choice]
    rows = table_rows(items, only)
    if not rows:
        st.info("За цим фільтром нічого немає.")
        return
    st.dataframe(rows, hide_index=True)

    file_name = st.text_input("Ім'я файлу", value=taskhub.DEFAULT_PDF)
    qr_text = st.text_input(
        "Текст або посилання для QR-коду (необов'язково)",
        placeholder="Порожньо — QR міститиме саме меню",
    )

    if st.button("🖨️ Сформувати PDF"):
        name = Path((file_name or "").strip() or taskhub.DEFAULT_PDF).name
        if not name.lower().endswith(".pdf"):
            name += ".pdf"
        msg = run_cmd(
            taskhub.cmd_print,
            output=name,
            only=only or "all",
            qr=qr_text.strip() or None,
        )
        path = Path(name)
        if msg.startswith("🖨️") and path.exists():
            st.session_state["pdf_result"] = (name, path.read_bytes(), msg)
        else:
            st.session_state.pop("pdf_result", None)
            st.error(msg or "😾 Не вдалося створити PDF.")

    if "pdf_result" in st.session_state:
        name, data, msg = st.session_state["pdf_result"]
        st.success(msg)
        st.download_button(
            "⬇️ Завантажити PDF",
            data=data,
            file_name=name,
            mime="application/pdf",
        )


pages = [
    st.Page(page_menu, title="Меню", icon="☕", url_path="menu", default=True),
    st.Page(page_add, title="Додати", icon="🐾", url_path="add"),
    st.Page(page_manage, title="Керування", icon="✏️", url_path="manage"),
    st.Page(page_specials, title="Акції", icon="🎲", url_path="specials"),
    st.Page(page_print, title="Друк PDF", icon="🖨️", url_path="print"),
]
show_banner()
st.navigation(pages).run()
