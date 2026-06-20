# ✍️ 手写体图片生成器

将文本转换为模拟真人手写效果的图片。支持中英文混合，多种风格、纸张、墨水颜色可选。

## 效果预览

| 风格 | 效果 |
|------|------|
| Neat（工整） | 黑字空白纸 |
| Casual（随意） | 蓝墨横线纸 |
| Messy（潦草） | 铅笔方格纸 |

## 功能特点

- 🖊️ **三种手写风格** — 工整 / 随意 / 潦草
- 📄 **三种纸张样式** — 空白 / 横线 / 方格
- 🎨 **四种墨水颜色** — 黑 / 蓝 / 红 / 铅笔
- 🔤 **自定义字体** — 支持 `.ttf` / `.otf` 手写字体
- 📏 **可调参数** — 字号、每行字数、随机种子
- 🌐 **Web 界面** — 浏览器可视化操作
- 💻 **命令行** — 支持脚本批量调用

## 快速开始

### 1. 安装依赖

```bash
pip install Pillow
```

> 首次运行会自动安装，无需手动执行。

### 2. 准备字体

将手写字体（`.ttf` / `.otf`）放入 `fonts/` 目录。首次运行 Web 界面会自动下载「马善政」手写体。

### 3. 启动

**Web 界面（推荐）：**

```bash
python web_app.py
# 浏览器访问 http://localhost:8765
```

Windows 用户可双击 `start.bat` 启动。

**命令行：**

```bash
# 基本用法
python handwrite.py "你想写的文字"

# 完整参数
python handwrite.py "文字" --style casual --paper lined --ink blue --size 32 --cols 25 -o output.png

# 从文件读取
python handwrite.py -f essay.txt --style neat --paper grid
```

## 参数说明

| 参数 | 选项 | 说明 |
|------|------|------|
| `--style` | `neat` / `casual` / `messy` | 手写风格 |
| `--paper` | `blank` / `lined` / `grid` | 纸张样式 |
| `--ink` | `black` / `blue` / `red` / `pencil` | 墨水颜色 |
| `--size` | 数字 | 字号大小（默认 32） |
| `--cols` | 数字 | 每行最大字符数（默认 25） |
| `--seed` | 数字 | 随机种子，同一种子 = 同一效果 |
| `--font` | 文件路径 | 自定义字体文件 |
| `-o` | 文件路径 | 输出文件名 |
| `-f` | 文件路径 | 从文件读取文字 |

## 项目结构

```
handwriting-generator/
├── handwrite.py          # 核心生成引擎（命令行版）
├── web_app.py            # Web 交互界面
├── start.bat             # Windows 一键启动
├── requirements.txt      # Python 依赖
├── fonts/                # 字体文件目录
│   └── MaShanZheng-Regular.ttf
└── README.md
```

## 降部修复

已修复英文字母 g/p/q/y/j 下半部分被截断的问题。通过动态测量字体的真实 descent 值（而非依赖字体声明值），确保降部字母完整显示。

## License

MIT
