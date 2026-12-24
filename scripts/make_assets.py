"""Генерация ресурсов VOID Tools из icon.png (запускается перед сборкой).

Создаёт:
  assets/icon.png      — уменьшенная копия 1024×1024 для окна и трея
  assets/void.ico      — многоразмерная иконка для .exe (16…256 px)
  assets/check.png     — галочка для чекбоксов QSS
  assets/chevron.png   — стрелка выпадающих списков QSS
"""

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)


def make_icon() -> None:
    src = Image.open(ROOT / "icon.png").convert("RGB")
    src = src.resize((1024, 1024), Image.LANCZOS)
    src.save(ASSETS / "icon.png")
    sizes = [(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)]
    src.save(ASSETS / "void.ico", format="ICO", sizes=sizes)


def make_check() -> None:
    img = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.line([(5, 12), (10, 17), (19, 7)], fill=(255, 255, 255, 255), width=3, joint="curve")
    img.save(ASSETS / "check.png")


def make_chevron() -> None:
    img = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.line([(2, 4), (6, 8), (10, 4)], fill=(160, 160, 190, 255), width=2, joint="curve")
    img.save(ASSETS / "chevron.png")


if __name__ == "__main__":
    make_icon()
    make_check()
    make_chevron()
    print("assets ready:", ", ".join(sorted(p.name for p in ASSETS.iterdir())))
