"""Event cards use the action-card templates. Only the frame and back panel differ."""

from PIL import Image, ImageChops, ImageDraw, ImageOps

from config import BACK_PLAYING_PATH, BASE_DIR, TEMPLATES

STYLES = [
    ("painted_thick", "Painted wash (thick)"),
    ("barbed_wire", "Barbed wire"),
    ("painted_thin", "Painted wash (thin)"),
    ("stitched", "Stitched (base game)"),
    ("custom", "Custom border image"),
]

STYLE_IMAGES = {
    "painted_thick": BASE_DIR / "resources" / "borders" / "painted_thick.png",
    "barbed_wire": BASE_DIR / "resources" / "borders" / "barbed_wire.png",
    "painted_thin": BASE_DIR / "resources" / "borders" / "painted_thin.png",
}

_color_cache = {}


def hex_to_rgb(value):
    raw = (value or "").strip().lstrip("#")
    if len(raw) != 6:
        raw = "C23B2C"
    try:
        return tuple(int(raw[i : i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return (194, 59, 44)


def _source_border(style, custom_path):
    if style == "custom" and custom_path:
        return Image.open(custom_path)
    if style == "stitched":
        return Image.open(TEMPLATES[0])
    path = STYLE_IMAGES.get(style, STYLE_IMAGES["painted_thick"])
    return Image.open(path)


def _ink_mask(image):
    """Opaque frame pixels: alpha if present, otherwise distance from white."""
    rgba = image.convert("RGBA")
    red, green, blue, alpha = rgba.split()
    alpha_min, alpha_max = alpha.getextrema()
    if alpha_max > 0 and alpha_min < 250:
        return alpha
    ink = ImageChops.lighter(
        ImageChops.lighter(ImageOps.invert(red), ImageOps.invert(green)),
        ImageOps.invert(blue),
    )
    return ink.point(lambda p: 0 if p < 12 else p)


def make_face_template(size, color, style="painted_thick", custom_path=""):
    """Drop-in replacement for 0_action.png: opaque white card + chosen frame."""
    rgb = color if isinstance(color, tuple) else hex_to_rgb(color)
    key = ("face", size, rgb, style, custom_path or "")
    cached = _color_cache.get(key)
    if cached is not None:
        return cached.copy()

    source = _source_border(style, custom_path)
    ink = _ink_mask(source)
    native = source.size
    face = Image.composite(
        Image.new("RGB", native, rgb),
        Image.new("RGB", native, (255, 255, 255)),
        ink,
    ).resize(size, Image.LANCZOS).convert("RGBA")
    _color_cache[key] = face
    return face.copy()


def _panel_mask(image):
    rgb = image.convert("RGB")
    w, h = rgb.size
    mask = Image.new("L", (w, h))
    mask.putdata(
        [
            0 if (r >= 245 and g >= 245 and b >= 245) else 255
            for r, g, b in rgb.getdata()
        ]
    )
    # Mark only the exterior white margin (connected to the image edges) so
    # white highlights inside the back artwork don't punch holes in the panel.
    for x in range(w):
        if mask.getpixel((x, 0)) == 0:
            ImageDraw.floodfill(mask, (x, 0), 128)
        if mask.getpixel((x, h - 1)) == 0:
            ImageDraw.floodfill(mask, (x, h - 1), 128)
    for y in range(h):
        if mask.getpixel((0, y)) == 0:
            ImageDraw.floodfill(mask, (0, y), 128)
        if mask.getpixel((w - 1, y)) == 0:
            ImageDraw.floodfill(mask, (w - 1, y), 128)
    # Keep only the main panel connected to the center (drops stray margin specks).
    mask = mask.point(lambda p: 0 if p == 128 else 1)
    if mask.getpixel((w // 2, h // 2)) == 1:
        ImageDraw.floodfill(mask, (w // 2, h // 2), 255)
        mask = mask.point(lambda p: 255 if p == 255 else 0)
    else:
        mask = mask.point(lambda p: 255 if p else 0)
    return mask


def _artwork_rgb(art_path, size):
    src = Image.open(art_path).convert("RGBA")
    ground = Image.new("RGB", src.size, (255, 255, 255))
    ground.paste(src, mask=src.split()[-1])
    return ImageOps.fit(ground, size, Image.LANCZOS)


def fill_bang_panel(back, art_path):
    """Keep the official playing-card back; fill the BANG! panel with artwork."""
    if not art_path:
        return back
    art = _artwork_rgb(art_path, back.size)
    back.paste(art, (0, 0), _panel_mask(back))
    return back


def fill_panel_with_image(back, image_path):
    """Put an image, unaltered (only scaled to fit), into the panel of the back; the margin stays."""
    mask = _panel_mask(back)
    box = mask.getbbox()
    if not box:
        return back
    w, h = box[2] - box[0], box[3] - box[1]
    src = Image.open(image_path).convert("RGBA")
    ground = Image.new("RGB", src.size, (255, 255, 255))
    ground.paste(src, mask=src.split()[-1])
    art = ImageOps.fit(ground, (w, h), Image.LANCZOS)
    back.paste(art, (box[0], box[1]), mask.crop(box))
    return back
