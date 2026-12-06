"""Generate repeatable showcase cases through the assistant's routing code."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from query_routing import route_query

CASES = [
    ("为什么一年有365天", "doubao", "地球公转周期约为365.24天，闰年用于补偿。", None),
    ("闹钟是怎么工作的", "doubao", "闹钟对比当前时间和设定时间，到点后发出提示。", None),
    ("帮我设置明天早上七点的闹钟", "xiaoai", "设备指令交给小爱处理。", None),
    ("播放音乐", "xiaoai", "播放指令交给小爱处理。", None),
    ("联网查一下国际空间站是做什么的", "doubao", "国际空间站为微重力科研和技术验证提供平台。", "https://www.nasa.gov/international-space-station/"),
]
results = []
for question, expected, response, source in CASES:
    target = route_query(question)
    if target != expected:
        raise RuntimeError(f"Routing changed for {question}: {target}")
    results.append(dict(question=question, target=target, response=response, source=source))

output = ROOT / "_site"
output.mkdir(exist_ok=True)
(output / "index.html").write_bytes((ROOT / "demo/index.html").read_bytes())
(output / "cases.js").write_text("export default " + json.dumps(results, ensure_ascii=False) + ";\n", encoding="utf-8")
