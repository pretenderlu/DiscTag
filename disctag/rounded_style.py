from __future__ import annotations

from typing import TYPE_CHECKING

from PIL import Image, ImageDraw, ImageTk

if TYPE_CHECKING:
    from .ui.palette import Palette


def apply_rounded_styles(root, style, scale: float, colors: Palette) -> list[ImageTk.PhotoImage]:
    images: list[ImageTk.PhotoImage] = []
    size = max(96, round(96 * scale))
    minimum = max(16, round(16 * scale))
    border = max(6, round(6 * scale))

    # 按钮和输入框都放在卡片上，圆角外侧填卡片底色。
    def rounded_image(fill: str, outline: str, radius: int = 5, corner: str | None = colors.card) -> ImageTk.PhotoImage:
        background = corner if corner else (0, 0, 0, 0)
        image = Image.new("RGBA", (size, size), background)
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle(
            (0, 0, size - 1, size - 1),
            radius=max(4, round(radius * scale)),
            fill=fill,
            outline=outline,
            width=1,
        )
        photo = ImageTk.PhotoImage(image, master=root)
        images.append(photo)
        return photo

    def solid(color: str, corner: str = colors.card) -> ImageTk.PhotoImage:
        return rounded_image(color, color, corner=corner)

    button = solid(colors.button)
    button_active = solid(colors.button_hover)
    button_pressed = solid(colors.button_pressed)
    button_disabled = solid(colors.button_disabled)
    accent = solid(colors.accent)
    accent_active = solid(colors.accent_hover)
    accent_pressed = solid(colors.accent_pressed)
    accent_disabled = solid(colors.accent_disabled)
    # 标题栏上的按钮：圆角外侧填标题栏底色。
    header_button = solid(colors.header_button, corner=colors.header)
    header_button_active = solid(colors.header_button_hover, corner=colors.header)
    header_button_pressed = solid(colors.header_button_pressed, corner=colors.header)
    header_button_disabled = solid(colors.header_button_disabled, corner=colors.header)
    field = rounded_image(colors.field, colors.border)
    field_focus = rounded_image(colors.field_focus, colors.accent)
    field_disabled = rounded_image(colors.field_disabled, colors.disabled_border)

    style.element_create(
        "DiscTag.Button.border",
        "image",
        button,
        ("pressed", button_pressed),
        ("active", button_active),
        ("disabled", button_disabled),
        border=border,
        sticky="nsew",
        width=minimum,
        height=minimum,
    )
    style.element_create(
        "DiscTagAccent.Button.border",
        "image",
        accent,
        ("pressed", accent_pressed),
        ("active", accent_active),
        ("disabled", accent_disabled),
        border=border,
        sticky="nsew",
        width=minimum,
        height=minimum,
    )
    style.element_create(
        "DiscTagHeader.Button.border",
        "image",
        header_button,
        ("pressed", header_button_pressed),
        ("active", header_button_active),
        ("disabled", header_button_disabled),
        border=border,
        sticky="nsew",
        width=minimum,
        height=minimum,
    )
    for element_name in ("DiscTag.Entry.field", "DiscTag.Combobox.field"):
        style.element_create(
            element_name,
            "image",
            field,
            ("focus", field_focus),
            ("disabled", field_disabled),
            border=border,
            sticky="nsew",
            width=minimum,
            height=minimum,
        )

    def button_layout(element_name: str):
        return [
            (
                element_name,
                {
                    "sticky": "nswe",
                    "children": [
                        (
                            "Button.padding",
                            {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]},
                        )
                    ],
                },
            )
        ]

    style.layout("TButton", button_layout("DiscTag.Button.border"))
    style.layout("Accent.TButton", button_layout("DiscTagAccent.Button.border"))
    style.layout("Convert.TButton", button_layout("DiscTagAccent.Button.border"))
    style.layout("Header.TButton", button_layout("DiscTagHeader.Button.border"))
    style.layout(
        "TEntry",
        [
            (
                "DiscTag.Entry.field",
                {
                    "sticky": "nswe",
                    "children": [
                        (
                            "Entry.padding",
                            {"sticky": "nswe", "children": [("Entry.textarea", {"sticky": "nswe"})]},
                        )
                    ],
                },
            )
        ],
    )
    style.layout(
        "TCombobox",
        [
            (
                "DiscTag.Combobox.field",
                {
                    "sticky": "nswe",
                    "children": [
                        ("Combobox.downarrow", {"side": "right", "sticky": "ns"}),
                        (
                            "Combobox.padding",
                            {"sticky": "nswe", "children": [("Combobox.textarea", {"sticky": "nswe"})]},
                        )
                    ],
                },
            )
        ],
    )
    style.layout("Card.TFrame", [("Frame.border", {"sticky": "nswe"})])
    style.layout(
        "Treeview",
        [("Treeview.padding", {"sticky": "nswe", "children": [("Treeview.treearea", {"sticky": "nswe"})]})],
    )
    style.configure("TButton", anchor="center")
    style.configure("TEntry", borderwidth=0, relief="flat", background=colors.card)
    style.configure(
        "TCombobox",
        borderwidth=0,
        lightcolor=colors.field,
        darkcolor=colors.field,
    )
    return images
