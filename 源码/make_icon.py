# -*- coding: utf-8 -*-
"""把矿大校徽做成多尺寸 .ico（供 PyInstaller --icon 用）并导出一枚 64x64 PNG（供 tk 嵌进脚本）。"""
import base64
import os
import sys

from PIL import Image

W = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(W, "favicon.ico")          # 实为 302x302 RGBA PNG
ICO_OUT = os.path.join(W, "netlogin_ui.ico")
PNG_OUT = os.path.join(W, "emblem64.png")

im = Image.open(SRC)
print("源图:", im.size, im.mode)
if im.mode != "RGBA":
    im = im.convert("RGBA")

# 1) 按 alpha 自动裁到圆形外框，抹掉四周空白，让小尺寸更饱满
alpha = im.split()[3]
bbox = alpha.getbbox()
print("alpha bbox:", bbox)
if bbox:
    im = im.crop(bbox)
print("裁后:", im.size)

# 2) 若四角仍是白底（不透明），就把外部白底抠成透明
px = im.load()
w, h = im.size
corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
print("四角像素:", corners)
if all(a > 200 and r > 200 and g > 200 and b > 200 for r, g, b, a in corners):
    # 只把"贴边的白色区域"变透明，圆形内部的白色（锤子/经纬线）必须保留
    from collections import deque
    seen = bytearray(w * h)
    q = deque()
    for cx, cy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        q.append((cx, cy))
    a = im.getchannel("A")
    ap = a.load()
    while q:
        x, y = q.popleft()
        if x < 0 or y < 0 or x >= w or y >= h:
            continue
        i = y * w + x
        if seen[i]:
            continue
        seen[i] = 1
        r, g, b, _al = px[x, y]
        if not (r > 200 and g > 200 and b > 200):
            continue
        px[x, y] = (r, g, b, 0)
        ap[x, y] = 0
        q.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    print("已抠掉外部白底")

# 3) 多尺寸 ico。
#    ★ 坑：Pillow 的 ICO 插件**不支持 append_images**（那次只写出一个 16x16、963 字节）。
#      正确写法 = 拿一张足够大的母图直接 save(sizes=[...])，插件自己按 sizes 逐个降采样。
SIZES = [16, 24, 32, 48, 64, 128, 256]
master = im.resize((256, 256), Image.LANCZOS)
master.save(ICO_OUT, format="ICO", sizes=[(s, s) for s in SIZES])
print("已写:", ICO_OUT, os.path.getsize(ICO_OUT), "字节")

# 4) 64x64 PNG（base64 内嵌到脚本里，给窗口标题栏/任务栏用）
im.resize((64, 64), Image.LANCZOS).save(PNG_OUT, format="PNG", optimize=True)
data = base64.b64encode(open(PNG_OUT, "rb").read()).decode("ascii")
print("已写:", PNG_OUT, len(data), "字符 base64")
open(os.path.join(W, "emblem64.b64.txt"), "w", encoding="ascii").write(data)

# 4b) 标题栏用的「白底圆徽」：校徽是深蓝的，直接压在深蓝标题栏上会糊成一团，
#     所以衬一个白色圆底。做成 72x72。
BADGE = os.path.join(W, "emblem_badge.png")
S = 52
PAD = 6
badge = Image.new("RGBA", (S, S), (0, 0, 0, 0))
bpx = badge.load()
c = (S - 1) / 2.0
rad = S / 2.0 - 1
for y in range(S):
    for x in range(S):
        d = ((x - c) ** 2 + (y - c) ** 2) ** 0.5
        if d <= rad:
            # 边缘 1.2px 做羽化，避免锯齿
            a = 255 if d <= rad - 1.2 else int(255 * (rad - d) / 1.2)
            bpx[x, y] = (255, 255, 255, max(0, min(255, a)))
inner = im.resize((S - PAD * 2, S - PAD * 2), Image.LANCZOS)
badge.alpha_composite(inner, (PAD, PAD))
badge.save(BADGE, format="PNG", optimize=True)
bdata = base64.b64encode(open(BADGE, "rb").read()).decode("ascii")
print("已写:", BADGE, S, "x", S, len(bdata), "字符 base64")
open(os.path.join(W, "emblem_badge.b64.txt"), "w", encoding="ascii").write(bdata)

# 5) 校验 + 拼一张预览图便于人眼确认
chk = Image.open(ICO_OUT)
print("ico 校验 sizes:", sorted(chk.info.get("sizes", [])))
prev = Image.new("RGBA", (16 + 24 + 32 + 48 + 64 + 128 + 256 + 6 * 8, 256), (245, 247, 250, 255))
x = 4
for s in SIZES:
    prev.paste(im.resize((s, s), Image.LANCZOS), (x, 256 - s - 2), None)
    x += s + 8
prev.save(os.path.join(W, "icon_preview.png"))
print("已写预览图")
