"""将期末汇报网页、讲稿、字体和图片打包成一个离线 HTML 文件。"""

import base64
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/presentation"
OUTPUT = ROOT / "dist/AgentOS-期末汇报.html"


def data_url(path: Path, media_type: str) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{media_type};base64,{encoded}"


def build() -> str:
    html = (SOURCE / "index.html").read_text(encoding="utf-8")
    for name in ("style.css", "presenter.css"):
        css = (SOURCE / name).read_text(encoding="utf-8")
        css = re.sub(
            r"assets/fonts/[\w.-]+\.woff2",
            lambda m: data_url(SOURCE / m[0], "font/woff2"),
            css,
        )
        html = html.replace(f'<link rel="stylesheet" href="{name}">', f"<style>\n{css}</style>")

    # 同一张操作台截图用于局部展示和全屏放大，打包时只嵌入一份。
    images: dict[str, str] = {}

    def embed_image(match: re.Match[str]) -> str:
        name = match[1]
        if name not in images:
            images[name] = data_url(SOURCE / "assets/images" / name, "image/png")
        return f'data-image="{name}"'

    html = re.sub(r'src="assets/images/([\w.-]+\.png)"', embed_image, html)
    script = (SOURCE / "slides.js").read_text(encoding="utf-8")
    html = html.replace('<script src="slides.js"></script>', f"<script>\n{script}</script>")
    if re.search(r"<(?:script|img)\b[^>]*\bsrc\s*=|<link\b[^>]*stylesheet|assets/", html):
        raise ValueError("汇报网页仍有外部资源引用，请检查脚本、样式和素材路径")

    license_text = (SOURCE / "assets/fonts/OFL.txt").read_text(encoding="utf-8")
    resources = f"""<!--
{license_text}-->
<script>
const images = {json.dumps(images, indent=2)};
for (const img of document.querySelectorAll("img[data-image]")) {{
  img.src = images[img.dataset.image];
}}
</script>"""
    return html.replace("</body>", f"{resources}\n</body>")


if __name__ == "__main__":
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(build(), encoding="utf-8", newline="\n")
    print(OUTPUT)
