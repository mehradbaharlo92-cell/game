"""Generate FrameSense PNG and Windows ICO branding assets."""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"


def render_icon(size: int) -> Image.Image:
    image = Image.new("RGBA", (size, size), (8, 13, 24, 255))
    draw = ImageDraw.Draw(image)
    scale = size / 256
    def p(value: float) -> int:
        return round(value * scale)

    draw.rounded_rectangle(
        (p(10), p(10), p(246), p(246)),
        radius=p(54), fill=(15, 27, 45, 255), outline=(48, 68, 93, 255),
        width=max(1, p(5)),
    )
    draw.line(
        [(p(128), p(37)), (p(205), p(82)), (p(205), p(174)),
         (p(128), p(219)), (p(51), p(174)), (p(51), p(82)), (p(128), p(37))],
        fill=(54, 81, 107, 255), width=max(1, p(9)), joint="curve",
    )
    points = [(68, 151), (96, 151), (113, 102), (140, 174), (158, 131), (189, 131)]
    for start, end in zip(points, points[1:]):
        draw.line((p(start[0]), p(start[1]), p(end[0]), p(end[1])),
                  fill=(96, 207, 205, 255) if end[0] <= 140 else (112, 165, 255, 255),
                  width=max(1, p(13)))
    for x, y, color in [(68, 151, (88, 216, 199, 255)), (189, 131, (117, 167, 255, 255))]:
        r = p(7)
        draw.ellipse((p(x)-r, p(y)-r, p(x)+r, p(y)+r), fill=color)
    return image


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = [render_icon(size) for size in sizes]
    images[-1].save(ASSETS / "framesense.png", format="PNG", optimize=True)
    images[-1].save(
        ASSETS / "framesense.ico",
        format="ICO",
        sizes=[(size, size) for size in sizes],
    )
    print("Generated assets/framesense.png and assets/framesense.ico")


if __name__ == "__main__":
    main()
