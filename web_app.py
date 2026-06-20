#!/usr/bin/env python3
"""
手写体图片生成器 - Web 交互界面
启动后访问 http://localhost:8765
"""

import json
import os
import subprocess
import sys
import base64
import io
import random
import math
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

# ─── 自动安装依赖 ────────────────────────────────────────────
try:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
except ImportError:
    print("⏳ 首次运行，正在安装 Pillow 库...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow", "-q"])
    print("✓ Pillow 安装完成")

# 把当前目录加入 path，导入生成模块
sys.path.insert(0, str(Path(__file__).parent))
from handwrite import (
    find_handwriting_font, generate_handwriting,
    STYLES, INK_COLORS, PAPER_COLORS, FONT_SEARCH_PATHS
)

PORT = 8765
SCRIPT_DIR = Path(__file__).parent

# ─── 自动下载手写体字体（如果没有的话）──────────────────────
def ensure_handwriting_font():
    """如果没有手写字体，自动下载一个。"""
    if find_handwriting_font():
        return
    import urllib.request
    font_dir = SCRIPT_DIR / "fonts"
    font_dir.mkdir(exist_ok=True)
    font_path = font_dir / "MaShanZheng-Regular.ttf"
    url = "https://github.com/google/fonts/raw/main/ofl/mashanzheng/MaShanZheng-Regular.ttf"
    print("⏳ 正在下载手写体字体...")
    try:
        urllib.request.urlretrieve(url, font_path)
        print(f"✓ 字体已下载: {font_path}")
    except Exception as e:
        print(f"⚠ 字体下载失败: {e}")
        print("  你可以手动将 .ttf 手写字体放入 fonts/ 目录")

ensure_handwriting_font()

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>✍️ 手写体生成器</title>
<style>
  :root {
    --bg: #f5f0eb;
    --card: #ffffff;
    --accent: #2c5f8a;
    --accent-hover: #1d4567;
    --text: #2d2d2d;
    --text-light: #6b6b6b;
    --border: #d4cfc8;
    --shadow: 0 4px 20px rgba(0,0,0,0.08);
    --radius: 12px;
  }

  * { margin: 0; padding: 0; box-sizing: border-box; }

  body {
    font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", system-ui, sans-serif;
    background: var(--bg);
    color: var(--text);
    min-height: 100vh;
  }

  .header {
    text-align: center;
    padding: 40px 20px 28px;
    background: linear-gradient(135deg, #2c5f8a 0%, #4a90c4 100%);
    color: white;
  }
  .header h1 { font-size: 2rem; font-weight: 700; margin-bottom: 10px; }
  .header p { opacity: 0.9; font-size: 1rem; line-height: 1.4; }

  .container {
    max-width: 900px;
    margin: -30px auto 40px;
    padding: 0 20px;
    position: relative;
    z-index: 1;
  }

  .card {
    background: var(--card);
    border-radius: var(--radius);
    box-shadow: var(--shadow);
    padding: 30px;
    margin-bottom: 20px;
  }

  .card h2 {
    font-size: 1.1rem;
    margin-bottom: 18px;
    color: var(--accent);
    display: flex;
    align-items: center;
    gap: 8px;
  }

  /* 文本输入区 */
  .text-input {
    width: 100%;
    min-height: 140px;
    border: 2px solid var(--border);
    border-radius: 8px;
    padding: 14px;
    font-size: 1rem;
    font-family: inherit;
    resize: vertical;
    transition: border-color 0.2s;
    line-height: 1.6;
  }
  .text-input:focus {
    outline: none;
    border-color: var(--accent);
  }
  .text-input::placeholder { color: #b0a89e; }

  /* 选项行 */
  .options-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 20px;
  }

  .option-group label {
    display: block;
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--text-light);
    margin-bottom: 8px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }

  /* 按钮组 */
  .btn-group {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
  }
  .btn-group .btn {
    flex: 1;
    min-width: 60px;
    padding: 8px 12px;
    border: 2px solid var(--border);
    border-radius: 8px;
    background: white;
    cursor: pointer;
    font-size: 0.85rem;
    font-weight: 500;
    text-align: center;
    transition: all 0.15s;
    color: var(--text);
  }
  .btn-group .btn:hover { border-color: var(--accent); color: var(--accent); }
  .btn-group .btn.active {
    background: var(--accent);
    border-color: var(--accent);
    color: white;
  }

  /* 滑块 */
  .slider-row {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .slider-row input[type="range"] {
    flex: 1;
    accent-color: var(--accent);
    height: 6px;
  }
  .slider-val {
    min-width: 36px;
    text-align: center;
    font-weight: 700;
    font-size: 0.95rem;
    color: var(--accent);
  }

  /* 生成按钮 */
  .generate-btn {
    display: block;
    width: 100%;
    padding: 14px;
    background: linear-gradient(135deg, #2c5f8a, #4a90c4);
    color: white;
    border: none;
    border-radius: 10px;
    font-size: 1.1rem;
    font-weight: 700;
    cursor: pointer;
    transition: transform 0.1s, box-shadow 0.2s;
    box-shadow: 0 4px 14px rgba(44,95,138,0.3);
  }
  .generate-btn:hover { transform: translateY(-1px); box-shadow: 0 6px 20px rgba(44,95,138,0.4); }
  .generate-btn:active { transform: translateY(0); }
  .generate-btn:disabled {
    opacity: 0.6;
    cursor: not-allowed;
    transform: none;
  }

  /* 结果区域 */
  .result-area {
    text-align: center;
    min-height: 100px;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .result-area img {
    max-width: 100%;
    border-radius: 8px;
    box-shadow: 0 2px 12px rgba(0,0,0,0.1);
  }
  .placeholder {
    color: var(--text-light);
    font-size: 0.95rem;
  }
  .placeholder .icon { font-size: 2.5rem; margin-bottom: 8px; }

  /* 下载按钮 */
  .download-row {
    margin-top: 16px;
    display: flex;
    gap: 10px;
    justify-content: center;
    flex-wrap: wrap;
  }
  .dl-btn {
    padding: 10px 24px;
    border: 2px solid var(--accent);
    border-radius: 8px;
    background: white;
    color: var(--accent);
    font-weight: 600;
    cursor: pointer;
    transition: all 0.15s;
    font-size: 0.9rem;
  }
  .dl-btn:hover { background: var(--accent); color: white; }

  /* 加载动画 */
  .spinner {
    width: 36px; height: 36px;
    border: 3px solid var(--border);
    border-top-color: var(--accent);
    border-radius: 50%;
    animation: spin 0.7s linear infinite;
    margin: 0 auto;
  }
  @keyframes spin { to { transform: rotate(360deg); } }

  /* 预览颜色条 */
  .ink-preview {
    display: inline-block;
    width: 14px; height: 14px;
    border-radius: 50%;
    margin-right: 4px;
    vertical-align: middle;
  }

  /* 下拉选择框 */
  select {
    width: 100%;
    padding: 8px 12px;
    border: 2px solid var(--border);
    border-radius: 8px;
    font-size: 0.9rem;
    background: white;
    color: var(--text);
    cursor: pointer;
    transition: border-color 0.2s;
    appearance: none;
    -webkit-appearance: none;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8'%3E%3Cpath d='M1 1l5 5 5-5' stroke='%236b6b6b' stroke-width='1.5' fill='none'/%3E%3C/svg%3E");
    background-repeat: no-repeat;
    background-position: right 12px center;
    padding-right: 32px;
  }
  select:focus { outline: none; border-color: var(--accent); }
  select:hover { border-color: var(--accent); }

  /* 响应式 */
  @media (max-width: 600px) {
    .header { padding: 28px 16px 16px; }
    .header h1 { font-size: 1.5rem; }
    .card { padding: 20px; }
    .options-grid { grid-template-columns: 1fr; }
  }
</style>
</head>
<body>

<div class="header">
  <h1>✍️ 手写体图片生成器</h1>
  <p>输入文字，一键生成逼真的手写效果图片</p>
</div>

<div class="container">

  <!-- 文本输入 -->
  <div class="card">
    <h2>📝 输入文字</h2>
    <textarea class="text-input" id="textInput" placeholder="在这里输入你想转换的文字...&#10;支持中英文混合，自动换行。">春风又绿江南岸，明月何时照我还。
The quick brown fox jumps over the lazy dog.</textarea>
  </div>

  <!-- 样式选项 -->
  <div class="card">
    <h2>🎨 样式设置</h2>
    <div class="options-grid">

      <div class="option-group">
        <label>🔤 字体</label>
        <select id="fontSelect">
          <option value="">加载中...</option>
        </select>
      </div>

      <div class="option-group">
        <label>✍️ 手写风格</label>
        <div class="btn-group" data-option="style">
          <div class="btn" data-value="neat">工整</div>
          <div class="btn active" data-value="casual">随意</div>
          <div class="btn" data-value="messy">潦草</div>
        </div>
      </div>

      <div class="option-group">
        <label>📄 纸张样式</label>
        <div class="btn-group" data-option="paper">
          <div class="btn active" data-value="blank">空白</div>
          <div class="btn" data-value="lined">横线</div>
          <div class="btn" data-value="grid">方格</div>
        </div>
      </div>

      <div class="option-group">
        <label>🖊️ 墨水颜色</label>
        <div class="btn-group" data-option="ink">
          <div class="btn active" data-value="black">
            <span class="ink-preview" style="background:#14141e"></span>黑
          </div>
          <div class="btn" data-value="blue">
            <span class="ink-preview" style="background:#0a1e78"></span>蓝
          </div>
          <div class="btn" data-value="red">
            <span class="ink-preview" style="background:#8c1414"></span>红
          </div>
          <div class="btn" data-value="pencil">
            <span class="ink-preview" style="background:#3c3c3c"></span>铅笔
          </div>
        </div>
      </div>

    </div>

    <!-- 滑块选项 -->
    <div class="options-grid" style="margin-top: 20px;">
      <div class="option-group">
        <label>📏 字号</label>
        <div class="slider-row">
          <input type="range" id="fontSize" min="18" max="60" value="32">
          <span class="slider-val" id="fontSizeVal">32</span>
        </div>
      </div>

      <div class="option-group">
        <label>↔️ 每行字数</label>
        <div class="slider-row">
          <input type="range" id="cols" min="10" max="50" value="25">
          <span class="slider-val" id="colsVal">25</span>
        </div>
      </div>

      <div class="option-group">
        <label>🎲 随机种子</label>
        <div class="slider-row">
          <input type="range" id="seed" min="0" max="999" value="42">
          <span class="slider-val" id="seedVal">42</span>
        </div>
      </div>
    </div>
  </div>

  <!-- 生成按钮 -->
  <button class="generate-btn" id="generateBtn" onclick="generate()">
    ✨ 生成手写体图片
  </button>

  <!-- 结果展示 -->
  <div class="card" id="resultCard" style="margin-top:20px;">
    <h2>🖼️ 生成结果</h2>
    <div class="result-area" id="resultArea">
      <div class="placeholder">
        <div class="icon">✍️</div>
        <div>点击上方按钮生成图片</div>
      </div>
    </div>
    <div class="download-row" id="downloadRow" style="display:none;">
      <a class="dl-btn" id="downloadPng" download="handwriting.png">📥 下载 PNG</a>
      <button class="dl-btn" onclick="copyToClipboard()">📋 复制图片</button>
    </div>
  </div>

</div>

<script>
// ─── 按钮组切换 ───
document.querySelectorAll('.btn-group').forEach(group => {
  group.querySelectorAll('.btn').forEach(btn => {
    btn.addEventListener('click', () => {
      group.querySelectorAll('.btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
    });
  });
});

// ─── 滑块数值显示 ───
['fontSize', 'cols', 'seed'].forEach(id => {
  const slider = document.getElementById(id);
  const display = document.getElementById(id + 'Val');
  slider.addEventListener('input', () => display.textContent = slider.value);
});

// ─── 获取选项 ───
function getOptions() {
  const getActive = name => {
    const el = document.querySelector(`.btn-group[data-option="${name}"] .btn.active`);
    return el ? el.dataset.value : '';
  };
  return {
    text: document.getElementById('textInput').value,
    style: getActive('style'),
    paper: getActive('paper'),
    ink: getActive('ink'),
    font: document.getElementById('fontSelect').value || '',
    size: parseInt(document.getElementById('fontSize').value),
    cols: parseInt(document.getElementById('cols').value),
    seed: parseInt(document.getElementById('seed').value),
  };
}

// ─── 生成图片 ───
async function generate() {
  const opts = getOptions();
  if (!opts.text.trim()) {
    alert('请输入文字！');
    return;
  }

  const btn = document.getElementById('generateBtn');
  const resultArea = document.getElementById('resultArea');
  const downloadRow = document.getElementById('downloadRow');

  btn.disabled = true;
  btn.textContent = '⏳ 生成中...';
  resultArea.innerHTML = '<div class="spinner"></div>';
  downloadRow.style.display = 'none';

  try {
    const resp = await fetch('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(opts),
    });

    if (!resp.ok) throw new Error('生成失败');

    const data = await resp.json();
    const imgSrc = 'data:image/png;base64,' + data.image;

    resultArea.innerHTML = `<img src="${imgSrc}" alt="手写体图片" id="resultImg">`;

    // 设置下载链接
    document.getElementById('downloadPng').href = imgSrc;
    downloadRow.style.display = 'flex';

  } catch (err) {
    resultArea.innerHTML = `<div class="placeholder"><div class="icon">❌</div><div>生成失败: ${err.message}</div></div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = '✨ 生成手写体图片';
  }
}

// ─── 复制到剪贴板 ───
async function copyToClipboard() {
  const img = document.getElementById('resultImg');
  if (!img) return;

  try {
    const resp = await fetch(img.src);
    const blob = await resp.blob();
    await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]);
    alert('✅ 已复制到剪贴板！');
  } catch (err) {
    alert('⚠️ 复制失败，请手动右键保存图片');
  }
}

// ─── 加载字体列表 ───
async function loadFonts() {
  try {
    const resp = await fetch('/api/fonts');
    const data = await resp.json();
    const sel = document.getElementById('fontSelect');
    sel.innerHTML = '';
    if (data.fonts && data.fonts.length > 0) {
      data.fonts.forEach(f => {
        const opt = document.createElement('option');
        opt.value = f.path;
        opt.textContent = f.name;
        if (f.default) opt.selected = true;
        sel.appendChild(opt);
      });
    } else {
      sel.innerHTML = '<option value="">无字体（使用系统默认）</option>';
    }
  } catch (e) {
    document.getElementById('fontSelect').innerHTML = '<option value="">加载失败</option>';
  }
}
loadFonts();

// Ctrl+Enter 快捷键
document.getElementById('textInput').addEventListener('keydown', e => {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
    e.preventDefault();
    generate();
  }
});
</script>
</body>
</html>"""


def list_fonts():
    """扫描 fonts/ 目录，返回可用字体列表。"""
    font_dir = SCRIPT_DIR / "fonts"
    fonts = []
    if font_dir.exists():
        for f in sorted(font_dir.iterdir()):
            if f.suffix.lower() in (".ttf", ".otf", ".ttc"):
                fonts.append({
                    "name": f.stem,
                    "path": str(f),
                    "file": f.name,
                })
    # 标记第一个为默认
    if fonts:
        fonts[0]["default"] = True
    return fonts


class HandwriteHandler(SimpleHTTPRequestHandler):

    def do_GET(self):
        if self.path == '/' or self.path == '/index.html':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode('utf-8'))
        elif self.path == '/api/fonts':
            fonts = list_fonts()
            self.send_json(200, {'fonts': fonts})
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == '/api/generate':
            self.handle_generate()
        else:
            self.send_error(404)

    def handle_generate(self):
        try:
            content_len = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_len)
            opts = json.loads(body)

            text = opts.get('text', '').strip()
            if not text:
                self.send_json(400, {'error': '文本为空'})
                return

            style = opts.get('style', 'casual')
            paper = opts.get('paper', 'blank')
            ink = opts.get('ink', 'black')
            font_path = opts.get('font', '') or None
            font_size = int(opts.get('size', 32))
            max_cols = int(opts.get('cols', 25))
            seed = int(opts.get('seed', 42))

            # 生成图片到内存
            output_path = str(SCRIPT_DIR / '.tmp_output.png')
            generate_handwriting(
                text=text,
                output_path=output_path,
                font_path=font_path,
                style=style,
                paper=paper,
                ink=ink,
                font_size=font_size,
                max_chars_per_line=max_cols,
                seed=seed,
            )

            # 读取并转 base64
            with open(output_path, 'rb') as f:
                img_b64 = base64.b64encode(f.read()).decode('ascii')

            # 清理临时文件
            os.remove(output_path)

            self.send_json(200, {'image': img_b64})

        except Exception as e:
            self.send_json(500, {'error': str(e)})

    def send_json(self, code, data):
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def log_message(self, format, *args):
        # 简化日志
        print(f"  {args[0]}")


def main():
    print(f"✍️  手写体生成器 Web 界面")
    print(f"   访问地址: http://localhost:{PORT}")
    print(f"   按 Ctrl+C 停止")
    print()

    server = HTTPServer(('0.0.0.0', PORT), HandwriteHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n👋 已停止")
        server.server_close()


if __name__ == '__main__':
    main()
