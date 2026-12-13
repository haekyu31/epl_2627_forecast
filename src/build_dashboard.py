"""템플릿에 분석 JSON을 넣어 dashboard.html 한 파일을 만든다.

실행: python -m src.build_dashboard
"""
import json
from pathlib import Path

from src.load import PROCESSED, ROOT

PLACEHOLDER = "/*__DATA__*/null"


def render(template_path, data_path, out_path) -> None:
    data = json.loads(Path(data_path).read_text(encoding="utf-8"))
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = Path(template_path).read_text(encoding="utf-8")
    if PLACEHOLDER not in html:
        raise ValueError(f"template has no {PLACEHOLDER}")
    Path(out_path).write_text(html.replace(PLACEHOLDER, payload), encoding="utf-8")


if __name__ == "__main__":
    render(ROOT / "dashboard_template.html", PROCESSED / "dashboard_data.json", ROOT / "dashboard.html")
    print(f"saved: {ROOT / 'dashboard.html'}")
