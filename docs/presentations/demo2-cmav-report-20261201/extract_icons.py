"""Extract crisp transparent-background mini-icons from Slide 9 & Slide 11 scientific figures."""

from __future__ import annotations

from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"

S09_SRC = ASSETS / "fig_slide09_cmav_scientific.png"
S11_SRC = ASSETS / "fig_slide11_mechanisms_scientific.png"

S09_CROPS: dict[str, tuple[int, int, int, int]] = {
    "office_docs": (35, 108, 136, 208),
    "prompt_icon": (46, 266, 124, 326),
    "target_green": (208, 203, 240, 234),
    "shield_blue": (208, 259, 238, 288),
    "wa_fx_doc": (468, 184, 578, 300),
    "delivery_doc": (1224, 184, 1300, 266),
    "wb_rebuild": (274, 520, 400, 600),
    "ooxml_diff": (582, 520, 720, 580),
    "judge_scale": (944, 485, 990, 524),
    "judge_docs": (888, 528, 1044, 586),
    "repair_icons": (1144, 548, 1296, 594),
}

S11_CROPS: dict[str, tuple[int, int, int, int]] = {
    "zip_xml": (65, 92, 140, 175),
    "excel_mini": (68, 412, 104, 444),
    "word_mini": (68, 464, 104, 495),
    "vba_mini": (68, 509, 104, 544),
    "slides_5strip": (52, 622, 412, 680),
    "folder_mini": (518, 148, 548, 173),
    "mask_icon": (568, 188, 611, 212),
    "three_pages": (508, 302, 696, 384),
    "ledger_doc": (714, 310, 759, 362),
    "terminal_icon": (796, 312, 854, 362),
    "scale_icon": (518, 508, 578, 566),
    "verify_seal": (509, 696, 540, 728),
    "wrench_icon": (1008, 370, 1074, 434),
    "shield_dark": (1216, 370, 1272, 434),
    "check_green_circle": (1030, 662, 1064, 695),
    "check_green_tick": (956, 688, 992, 725),
    "rollback_clock": (1218, 662, 1254, 695),
}


def remove_bg_floodfill(im: Image.Image, tol: float = 34.0, feather: float = 12.0) -> Image.Image:
    """Remove connected background matching border median color with soft anti-aliased alpha."""
    rgba = np.array(im.convert("RGBA"), dtype=np.float32)
    h, w, _ = rgba.shape
    rgb = rgba[:, :, :3]

    # Sample border pixels to estimate the exact local card/canvas background color
    border_pts = np.concatenate([rgb[0, :], rgb[-1, :], rgb[:, 0], rgb[:, -1]], axis=0)
    bg = np.median(border_pts, axis=0)

    dist = np.linalg.norm(rgb - bg[None, None, :], axis=2)

    visited = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()

    def seed(y: int, x: int) -> None:
        if not visited[y, x] and dist[y, x] <= tol:
            visited[y, x] = True
            q.append((y, x))

    for x in range(w):
        seed(0, x)
        seed(h - 1, x)
    for y in range(h):
        seed(y, 0)
        seed(y, w - 1)

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx]:
                if dist[ny, nx] <= tol:
                    visited[ny, nx] = True
                    q.append((ny, nx))

    alpha = rgba[:, :, 3].copy()
    alpha[visited] = 0.0

    # Soften 1px fringe bordering the removed background
    fringe = np.zeros((h, w), dtype=bool)
    fringe[1:, :] |= visited[:-1, :]
    fringe[:-1, :] |= visited[1:, :]
    fringe[:, 1:] |= visited[:, :-1]
    fringe[:, :-1] |= visited[:, 1:]
    fringe &= ~visited

    soft_mask = fringe & (dist < tol + feather)
    alpha[soft_mask] = np.clip((dist[soft_mask] - tol) / max(feather, 1.0), 0.0, 1.0) * 255.0

    out = rgba.copy()
    out[:, :, 3] = alpha
    pil_out = Image.fromarray(out.astype(np.uint8), mode="RGBA")
    bbox = pil_out.getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        pad = 2
        pil_out = pil_out.crop((max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + pad), min(h, y1 + pad)))
    return pil_out


def make_checker(w: int, h: int, sq: int = 8) -> Image.Image:
    yy, xx = np.indices((h, w))
    grid = ((xx // sq) + (yy // sq)) % 2
    arr = np.where(grid[:, :, None] == 0, 232, 248).astype(np.uint8)
    arr = np.repeat(arr, 3, axis=2)
    return Image.fromarray(arr, mode="RGB")


def extract_all() -> None:
    s09_im = Image.open(S09_SRC).convert("RGB")
    s11_im = Image.open(S11_SRC).convert("RGB")

    d09 = ASSETS / "icons_s09"
    d11 = ASSETS / "icons_s11"
    d09.mkdir(parents=True, exist_ok=True)
    d11.mkdir(parents=True, exist_ok=True)

    saved: list[tuple[str, Path]] = []
    for name, box in S09_CROPS.items():
        crop = s09_im.crop(box)
        icon = remove_bg_floodfill(crop, tol=36.0, feather=14.0)
        out_path = d09 / f"{name}.png"
        icon.save(out_path)
        saved.append((f"s09/{name}", out_path))

    for name, box in S11_CROPS.items():
        crop = s11_im.crop(box)
        tol = 28.0 if name == "slides_5strip" else 36.0
        icon = remove_bg_floodfill(crop, tol=tol, feather=12.0)
        out_path = d11 / f"{name}.png"
        icon.save(out_path)
        saved.append((f"s11/{name}", out_path))

    # Build contact sheet on checkerboard so we can visually inspect every icon
    cols = 7
    rows = (len(saved) + cols - 1) // cols
    cell_w, cell_h = 190, 120
    sheet = Image.new("RGB", (cols * cell_w + 20, rows * cell_h + 20), (255, 255, 255))
    dr = ImageDraw.Draw(sheet)
    for idx, (label, path) in enumerate(saved):
        r, c = divmod(idx, cols)
        x0 = 10 + c * cell_w
        y0 = 10 + r * cell_h
        chk = make_checker(cell_w - 10, cell_h - 28)
        sheet.paste(chk, (x0 + 5, y0 + 5))
        im = Image.open(path).convert("RGBA")
        im.thumbnail((cell_w - 18, cell_h - 36), Image.Resampling.LANCZOS)
        px = x0 + 5 + (cell_w - 10 - im.width) // 2
        py = y0 + 5 + (cell_h - 28 - im.height) // 2
        sheet.paste(im, (px, py), im)
        dr.rectangle([x0 + 5, y0 + 5, x0 + cell_w - 5, y0 + cell_h - 23], outline=(180, 190, 205), width=1)
        dr.text((x0 + 6, y0 + cell_h - 19), label, fill=(20, 30, 50))

    contact_path = ASSETS / "icons_contact_sheet.png"
    sheet.save(contact_path)
    print(f"Extracted {len(saved)} icons -> {contact_path} ({sheet.size})")


if __name__ == "__main__":
    extract_all()
