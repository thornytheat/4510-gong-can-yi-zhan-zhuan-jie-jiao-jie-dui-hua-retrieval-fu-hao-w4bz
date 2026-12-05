"""Generate replay payloads and scenario request files for the handoff review.

Reads the trusted task sample workbooks and writes derived JSON under
work/inputs. Run with: python3 -I work/scripts/make_inputs.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "work"
PAYLOAD_DIR = WORK / "inputs" / "payloads"
REQUEST_DIR = WORK / "inputs" / "requests"
PAYLOAD_DIR.mkdir(parents=True, exist_ok=True)
REQUEST_DIR.mkdir(parents=True, exist_ok=True)

updates = json.loads((ROOT / "sample_data" / "station_scope_updates.json").read_text(encoding="utf-8"))

# 1) Split the change workbook into one CLI payload per step.
for index, step in enumerate(updates["steps"], 1):
    action = step["action"]
    payload = step["payload"]
    ticket = payload.get("ticket", "no-ticket")
    path = PAYLOAD_DIR / f"{index:02d}-{action}-{ticket}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", path.relative_to(ROOT))

# 2) The conversational scenario described in the review brief.
WINDOW = {"start": 1790016000, "stop": 1790019200}

turn1 = {
    # 前文：从交接台发起的发出站询问；温控与语种是本轮明确登记的承接要件。
    "id": "turn-send-opening",
    "text": "餐单移交之后，枫桥发出站的保温袋温控记录和中文交接表格按什么规程办理？",
    "at": 1790003900,
    **WINDOW,
    "limit": 4,
    "filters": {
        "desk": "maple",
        "duty": "send",
        "temperature_log": 1,
        "form_language": "zh-cn",
    },
}

turn2 = {
    # 追问：改了口径（新说法），落到接收站；自然语言不重述温控/语种，
    # 由会话层把前一轮的 temperature_log / form_language 作为承接要件带入；
    # 站点职责按新措辞“接收站/接收台”重判，不沿用发出站规程；prior 绑定旧回执。
    "id": "turn-receive-followup",
    "text": "那么口径换成接收站：保温袋的温控记录和中文表格照旧要带，接收台现在怎么交接？",
    "at": 1790005800,
    **WINDOW,
    "limit": 4,
    "filters": {
        "desk": "maple",
        "duty": "receive",
        "temperature_log": 1,
        "form_language": "zh-cn",
    },
    "prior": "turn-send-opening",
}

turn3 = {
    # 缺项分支 A：请求无权站点 pine 的接收规程 -> 业务集合为空，结构化裁决 + 空 citations。
    "id": "turn-pine-empty",
    "text": "柏林街接收站的转介交接怎么办？",
    "at": 1790005800,
    **WINDOW,
    "limit": 4,
    "filters": {"desk": "pine", "duty": "receive", "temperature_log": 1, "form_language": "zh-cn"},
}

turn4 = {
    # 缺项分支 B：登记册只受理 zh-cn 表格，请求 en-US -> 全部条目被 FORM_LANGUAGE 拦截。
    "id": "turn-lang-missing",
    "text": "接收台转介交接需要英文表格吗？",
    "at": 1790005800,
    **WINDOW,
    "limit": 4,
    "filters": {"desk": "maple", "duty": "receive", "temperature_log": 1, "form_language": "en-US"},
}

for name, body in (("turn1-send.json", turn1), ("turn2-receive.json", turn2),
                   ("turn3-pine.json", turn3), ("turn4-language.json", turn4)):
    path = REQUEST_DIR / name
    path.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", path.relative_to(ROOT))
