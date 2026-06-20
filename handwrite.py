#!/usr/bin/env python3
"""
手写体图片生成器 (Handwriting Image Generator)
将文本转换为模拟真人手写效果的图片。

用法:
    python3 handwrite.py "要写的文字"
    python3 handwrite.py -f input.txt              # 从文件读取
    python3 handwrite.py "文字" -o output.png       # 指定输出文件
    python3 handwrite.py "文字" --style casual      # 风格: neat / casual / messy
    python3 handwrite.py "文字" --paper lined       # 纸张: blank / lined / grid
    python3 handwrite.py "文字" --ink blue          # 墨水: black / blue / red / pencil
    python3 handwrite.py "文字" --font my_font.ttf  # 自定义字体
"""

import argparse
import math
import os
import random
import subprocess
import sys
import textwrap
from pathlib import Path

# ─── 自动安装依赖 ────────────────────────────────────────────
try:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
except ImportError:
    print("⏳ 首次运行，正在安装 Pillow 库...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow", "-q"])
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    print("✓ Pillow 安装完成")

# ─── 默认配置 ───────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).parent
FONT_SEARCH_PATHS = [
    SCRIPT_DIR / "fonts",
    Path.home() / ".fonts",
    Path.home() / ".local" / "share" / "fonts",
    Path("/usr/share/fonts"),
    # Windows 字体路径
    Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts",
    Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
]

# 风格参数: (位置抖动幅度, 旋转角度范围, 字号变化范围, 基线波浪幅度)
STYLES = {
    "neat":  {"pos_jitter": 1,  "rotate": 1.5, "size_var": 0.5, "baseline_wave": 1,  "letter_spacing_var": 0.3},
    "casual": {"pos_jitter": 3,  "rotate": 4,   "size_var": 1.5, "baseline_wave": 3,  "letter_spacing_var": 1.0},
    "messy":  {"pos_jitter": 6,  "rotate": 8,   "size_var": 3.0, "baseline_wave": 6,  "letter_spacing_var": 2.0},
}

# 墨水颜色 (RGB + 可选的微小变化范围)
INK_COLORS = {
    "black":  {"base": (20, 20, 30),    "var": 15},
    "blue":   {"base": (10, 30, 120),   "var": 25},
    "red":    {"base": (140, 20, 20),   "var": 25},
    "pencil": {"base": (60, 60, 60),    "var": 20},
}

# 纸张背景色
PAPER_COLORS = {
    "blank":  (255, 252, 245),   # 米白
    "lined":  (255, 252, 245),
    "grid":   (255, 250, 240),
}


def find_handwriting_font(preferred_font=None):
    """查找可用的手写字体，优先使用用户指定的字体。"""
    if preferred_font:
        p = Path(preferred_font)
        if p.exists():
            return str(p)

    # 在脚本目录的 fonts/ 子目录中查找
    font_dir = SCRIPT_DIR / "fonts"
    if font_dir.exists():
        for f in font_dir.iterdir():
            if f.suffix.lower() in (".ttf", ".otf", ".ttc"):
                return str(f)

    # 搜索常见手写字体名称
    handwriting_names = [
        "hand", "cursive", "script", "kaiti", "kaishu", "xingkai",
        "grass", "cao", "行书", "楷书", "草书", "手写",
        "Caveat", "Dancing", "Pacifico", "Indie", "Patrick",
        "Satisfy", "Kalam", "Architects", "Coming",
    ]

    for search_path in FONT_SEARCH_PATHS:
        if not search_path.exists():
            continue
        for root, dirs, files in os.walk(search_path):
            for f in files:
                if f.lower().endswith((".ttf", ".otf", ".ttc")):
                    fl = f.lower()
                    for name in handwriting_names:
                        if name.lower() in fl:
                            return os.path.join(root, f)

    # 回退: 用系统衬线字体
    fallbacks = [
        "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    ]
    for fb in fallbacks:
        if os.path.exists(fb):
            return fb

    return None


def get_font_metrics(font):
    """获取字体的 ascent/descent 度量，用于正确定位含降部的字母。"""
    try:
        ascent, descent = font.getmetrics()
    except Exception:
        ascent = font.size
        descent = max(4, font.size // 6)

    # 很多手写字体的 declared descent 严重偏小，用实际降部字母修正
    # 测量 g/p/q/y/j 的最大降部深度
    descender_chars = "gypjq"
    max_descent = descent
    for ch in descender_chars:
        try:
            bbox = font.getbbox(ch)
            # bbox[3] 是底部坐标（相对于字体原点），超出 ascent 的部分就是降部
            actual_desc = bbox[3] - ascent
            if actual_desc > max_descent:
                max_descent = actual_desc
        except Exception:
            pass

    # 加一点安全边距
    max_descent = int(max_descent * 1.3) + 2
    return ascent, max_descent


def get_char_advance(font, char):
    """获取字符的前进宽度（用于间距计算）。"""
    try:
        return font.getlength(char)
    except Exception:
        try:
            bbox = font.getbbox(char)
            return bbox[2]
        except Exception:
            return font.getsize(char)[0]


def render_char(img, char, x, y, font, style_cfg, ink_cfg, char_seed, ascent, canvas_h):
    """
    渲染单个字符，带随机抖动效果。
    y 是行的顶部坐标，ascent 是基线以上的高度。
    canvas_h 是整个画布高度，用于安全粘贴。
    返回字符占用的宽度（用于下一个字符的 x 偏移）。
    """
    rng = random.Random(char_seed)

    # 位置抖动
    dx = rng.uniform(-style_cfg["pos_jitter"], style_cfg["pos_jitter"])
    dy = rng.uniform(-style_cfg["pos_jitter"], style_cfg["pos_jitter"])

    # 基线波浪
    wave = math.sin(x * 0.02) * style_cfg["baseline_wave"]

    # 旋转角度
    angle = rng.uniform(-style_cfg["rotate"], style_cfg["rotate"])

    # 墨水颜色微调
    base_r, base_g, base_b = ink_cfg["base"]
    v = ink_cfg["var"]
    ink_color = (
        max(0, min(255, base_r + rng.randint(-v, v))),
        max(0, min(255, base_g + rng.randint(-v, v))),
        max(0, min(255, base_b + rng.randint(-v, v))),
    )

    # 获取字符墨水边界
    try:
        bbox = font.getbbox(char)
        ink_w = bbox[2] - bbox[0]
        ink_h = bbox[3] - bbox[1]
        ink_x_off = bbox[0]  # 左侧偏移（某些字体有左侧 bearing）
    except Exception:
        ink_w, ink_h = font.getsize(char)
        ink_x_off = 0

    # 创建足够大的字符画布（含 padding 给旋转留余量）
    padding = int(max(ink_w, ink_h) * 0.4) + 6
    cw = ink_w + padding * 2
    ch = ink_h + padding * 2
    char_img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    char_draw = ImageDraw.Draw(char_img)

    # 绘制字符：从 padding 位置开始，减去 ink_x_off 补偿左侧偏移
    char_draw.text((padding - ink_x_off, padding - bbox[1]), char, font=font, fill=ink_color + (255,))

    # 旋转
    if abs(angle) > 0.1:
        char_img = char_img.rotate(angle, expand=True, resample=Image.BICUBIC)
        # 旋转后尺寸变了，需要重新计算偏移
        cw, ch = char_img.size

    # 粘贴到主画布
    # 基线在 y + ascent 处，字符 bbox[1] 是相对于基线的偏移（降部为正值）
    paste_x = int(x + dx - (cw - ink_w) / 2)
    paste_y = int(y + ascent + dy + wave - padding + bbox[1])

    # 安全粘贴（不越界）
    if paste_x >= 0 and paste_y >= 0 and paste_x + cw <= img.width and paste_y + ch <= canvas_h:
        img.paste(char_img, (paste_x, paste_y), char_img)
    else:
        # 越界时安全裁剪粘贴
        img.paste(char_img, (max(0, paste_x), max(0, paste_y)), char_img)

    # 间距: 字符前进宽度 + 随机变化
    advance = get_char_advance(font, char)
    spacing_var = rng.uniform(-style_cfg["letter_spacing_var"], style_cfg["letter_spacing_var"])
    return advance + spacing_var


def draw_paper_background(img, paper_style, line_color=None):
    """绘制纸张背景效果。"""
    w, h = img.size
    draw = ImageDraw.Draw(img)

    if paper_style == "lined":
        # 横线纸
        if line_color is None:
            line_color = (180, 210, 240, 80)
        y = 80
        while y < h - 20:
            draw.line([(40, y), (w - 40, y)], fill=line_color, width=1)
            y += 40

        # 左侧红色竖线（像作文纸）
        draw.line([(60, 30), (60, h - 30)], fill=(220, 150, 150, 100), width=2)

    elif paper_style == "grid":
        # 方格纸
        if line_color is None:
            line_color = (180, 200, 220, 60)
        cell = 35
        for gx in range(40, w - 20, cell):
            draw.line([(gx, 40), (gx, h - 20)], fill=line_color, width=1)
        for gy in range(40, h - 20, cell):
            draw.line([(40, gy), (w - 20, gy)], fill=line_color, width=1)


def wrap_text(text, max_chars_per_line=30):
    """简单的文本换行，支持中英文混合。"""
    lines = []
    for paragraph in text.split('\n'):
        if not paragraph.strip():
            lines.append('')
            continue
        # 按字符逐个累积，遇到满行就换
        current = ''
        for ch in paragraph:
            current += ch
            # 中文字符占2个宽度位，英文占1个
            width = sum(2 if ord(c) > 127 else 1 for c in current)
            if width >= max_chars_per_line:
                lines.append(current)
                current = ''
        if current:
            lines.append(current)
    return lines


def generate_handwriting(
    text,
    output_path="output.png",
    font_path=None,
    style="casual",
    paper="blank",
    ink="black",
    font_size=32,
    max_chars_per_line=25,
    seed=None,
):
    """主函数：生成手写体图片。"""
    if seed is not None:
        random.seed(seed)

    # 加载字体
    resolved_font = find_handwriting_font(font_path)
    if resolved_font:
        print(f"✓ 使用字体: {resolved_font}")
    else:
        print("⚠ 未找到手写字体，使用系统默认字体")

    try:
        if resolved_font:
            font = ImageFont.truetype(resolved_font, font_size)
        else:
            font = ImageFont.load_default(size=font_size)
    except Exception as e:
        print(f"⚠ 字体加载失败 ({e})，使用默认字体")
        font = ImageFont.load_default(size=font_size)

    style_cfg = STYLES.get(style, STYLES["casual"])
    ink_cfg = INK_COLORS.get(ink, INK_COLORS["black"])
    paper_color = PAPER_COLORS.get(paper, PAPER_COLORS["blank"])

    # 获取字体度量
    ascent, descent = get_font_metrics(font)
    print(f"  字体度量: ascent={ascent}, descent={descent}")

    # 换行
    lines = wrap_text(text, max_chars_per_line)

    # 计算画布大小
    # 行高 = ascent + descent + 行间距
    line_height = int((ascent + descent) * 1.4)
    margin_x, margin_y = 60, 50
    # 预估宽度
    est_char_width = font_size * 0.7
    canvas_w = int(margin_x * 2 + max_chars_per_line * est_char_width + 40)
    canvas_h = int(margin_y * 2 + len(lines) * line_height + 40)

    # 创建画布
    img = Image.new("RGBA", (canvas_w, canvas_h), paper_color + (255,))

    # 绘制纸张背景
    if paper != "blank":
        draw_paper_background(img, paper)

    # 逐行逐字绘制
    y = margin_y
    global_seed = seed if seed is not None else random.randint(0, 999999)

    for line_idx, line in enumerate(lines):
        x = margin_x
        if not line:
            y += line_height
            continue

        for char_idx, char in enumerate(line):
            if char == ' ':
                x += font_size * 0.4
                continue

            char_seed = global_seed + line_idx * 1000 + char_idx
            char_width = render_char(img, char, x, y, font, style_cfg, ink_cfg, char_seed, ascent, canvas_h)
            x += char_width

        y += line_height

    # 轻微模糊，模拟墨水晕染
    if style == "messy":
        img = img.filter(ImageFilter.GaussianBlur(radius=0.5))

    # 裁剪到实际内容区域（去掉底部空白）
    bbox = img.getbbox()
    if bbox:
        img = img.crop((0, 0, canvas_w, bbox[3] + margin_y))

    # 转为 RGB 保存
    output = Image.new("RGB", img.size, paper_color)
    output.paste(img, mask=img.split()[3] if img.mode == 'RGBA' else None)
    output.save(output_path, quality=95)
    print(f"✓ 已保存到: {output_path}")
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="手写体图片生成器 - 将文字转换为模拟手写效果的图片",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            示例:
              %(prog)s "你好世界"
              %(prog)s "Hello World" --style neat --ink blue --paper lined
              %(prog)s -f essay.txt --style casual --paper grid
              %(prog)s "测试" --font ~/Fonts/MyHandwriting.ttf
        """)
    )
    parser.add_argument("text", nargs="?", help="要转换的文字（也可用 -f 从文件读取）")
    parser.add_argument("-f", "--file", help="从文件读取文字")
    parser.add_argument("-o", "--output", default="output.png", help="输出文件路径 (默认: output.png)")
    parser.add_argument("--font", help="自定义字体文件路径 (.ttf/.otf)")
    parser.add_argument("--style", choices=["neat", "casual", "messy"], default="casual",
                        help="手写风格: neat(工整) / casual(随意) / messy(潦草)")
    parser.add_argument("--paper", choices=["blank", "lined", "grid"], default="blank",
                        help="纸张样式: blank(空白) / lined(横线) / grid(方格)")
    parser.add_argument("--ink", choices=["black", "blue", "red", "pencil"], default="black",
                        help="墨水颜色")
    parser.add_argument("--size", type=int, default=32, help="字号大小 (默认: 32)")
    parser.add_argument("--cols", type=int, default=25, help="每行最大字符数 (默认: 25)")
    parser.add_argument("--seed", type=int, help="随机种子（用于复现相同效果）")

    args = parser.parse_args()

    # 获取文本
    if args.file:
        with open(args.file, 'r', encoding='utf-8') as f:
            text = f.read()
    elif args.text:
        text = args.text
    else:
        parser.print_help()
        sys.exit(1)

    if not text.strip():
        print("❌ 文本为空")
        sys.exit(1)

    generate_handwriting(
        text=text,
        output_path=args.output,
        font_path=args.font,
        style=args.style,
        paper=args.paper,
        ink=args.ink,
        font_size=args.size,
        max_chars_per_line=args.cols,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
