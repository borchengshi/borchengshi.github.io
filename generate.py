#!/usr/bin/env python3
"""Fetch the Tuya air quality detector reading, append history, render index.html.

Outputs JSON summary to stdout. Runs in GitHub Actions; TUYA_API_KEY comes from the repository secret.
"""
import json
import os
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEVICE_ID = "eb8eede8e14562c279uozk"
TAIPEI = timezone(timedelta(hours=8))

QUALITY = {
    "great": ("優良", "#16a34a"),
    "mild": ("輕微", "#65a30d"),
    "good": ("良好", "#ca8a04"),
    "medium": ("中等", "#ea580c"),
    "severe": ("嚴重", "#dc2626"),
}


def fetch():
    key = os.environ["TUYA_API_KEY"]
    req = urllib.request.Request(
        f"https://openapi.tuyaus.com/v1.0/end-user/devices/{DEVICE_ID}/detail",
        headers={"Authorization": f"Bearer {key}"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode())
    if not data.get("success") or not data.get("result"):
        raise RuntimeError(f"Tuya API error: {data.get('code')} {data.get('msg')}")
    result = data["result"]
    p = result["properties"]
    ts = datetime.fromtimestamp(data["t"] / 1000, tz=TAIPEI)
    return {
        "time": ts.strftime("%Y-%m-%d %H:%M"),
        "online": bool(result.get("online")),
        "co2": p.get("co2_value"),
        "pm25": p.get("pm25_value"),
        "pm1": p.get("pm25"),
        "pm10": p.get("pm10"),
        "temp": p.get("temp_current"),
        "humidity": p.get("humidity_value"),
        "hcho": round(p["ch2o_value"] / 1000, 3) if p.get("ch2o_value") is not None else None,
        "tvoc": round(p["voc_value"] / 1000, 3) if p.get("voc_value") is not None else None,
        "quality": p.get("air_quality"),
        "battery": p.get("battery_percentage"),
    }


def load_history():
    f = HERE / "history.json"
    if f.exists():
        try:
            return json.loads(f.read_text())
        except Exception:
            return []
    return []


def card(label, value, unit, warn=False):
    color = "#dc2626" if warn else "#111827"
    return (
        f'<div class="card"><div class="value" style="color:{color}">{value}'
        f'<span class="unit"> {unit}</span></div><div class="label">{label}</div></div>'
    )


def render(reading, history):
    q_label, q_color = QUALITY.get(reading["quality"], (reading["quality"] or "-", "#374151"))
    rows = "".join(
        f"<tr><td>{h['time']}</td><td>{h['co2']}</td><td>{h['pm25']}</td>"
        f"<td>{h['temp']}</td><td>{h['humidity']}</td></tr>"
        for h in reversed(history[-12:])
    )
    cards = "".join([
        card("CO2", reading["co2"], "ppm", (reading["co2"] or 0) > 1000),
        card("PM2.5", reading["pm25"], "ug/m³", (reading["pm25"] or 0) > 35),
        card("PM1.0", reading["pm1"], "ug/m³"),
        card("PM10", reading["pm10"], "ug/m³"),
        card("溫度", reading["temp"], "°C"),
        card("濕度", reading["humidity"], "%"),
        card("甲醛 HCHO", f"{reading['hcho']:.3f}" if reading["hcho"] is not None else "-", "mg/m³"),
        card("TVOC", f"{reading['tvoc']:.3f}" if reading["tvoc"] is not None else "-", "mg/m³"),
    ])
    online = "裝置在線" if reading["online"] else "裝置離線"
    return f"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="1800">
<title>空氣品質監測</title>
<style>
body{{font-family:-apple-system,"PingFang TC","Microsoft JhengHei",sans-serif;background:#f3f6f8;color:#111827;margin:0;padding:20px}}
.wrap{{max-width:min(1650px,92vw);margin:0 auto}}
h1{{font-size:clamp(24px,2.8vw,47px);margin:8px 0 4px}}
.sub{{color:#6b7280;font-size:clamp(12px,1.1vw,19px);margin-bottom:16px}}
.quality{{display:inline-block;color:#fff;background:{q_color};border-radius:999px;padding:6px 22px;font-weight:600;font-size:clamp(15px,1.55vw,26px)}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(300px,40vw),1fr));gap:clamp(12px,1.2vw,24px)}}
.card{{background:#fff;border-radius:18px;padding:clamp(16px,1.9vw,36px) 12px;text-align:center;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
.value{{font-size:clamp(30px,4.35vw,80px);font-weight:700;line-height:1.1;white-space:nowrap}}
.unit{{font-size:clamp(12px,1.1vw,19px);color:#6b7280;font-weight:400}}
.label{{color:#6b7280;margin-top:6px;font-size:clamp(13px,1.45vw,24px)}}
table{{width:100%;border-collapse:collapse;background:#fff;border-radius:14px;overflow:hidden;margin-top:24px;font-size:clamp(12px,1.1vw,19px)}}
th,td{{padding:clamp(9px,1vw,18px) 10px;text-align:center;border-bottom:1px solid #eef2f5}}
th{{background:#e8f2f7}}
.note{{color:#6b7280;font-size:clamp(12px,1.1vw,19px);margin-top:16px;line-height:1.6}}
</style></head><body><div class="wrap">
<h1>空氣品質監測</h1>
<div class="sub">最後更新：{reading['time']}（台北時間）・{online}・電量 {reading['battery']}%・每 30 分鐘更新</div>
<p>空氣品質評級 <span class="quality">{q_label}</span></p>
<div class="grid">{cards}</div>
<table><tr><th>時間</th><th>CO2 ppm</th><th>PM2.5 ug/m³</th><th>溫度 °C</th><th>濕度 %</th></tr>{rows}</table>
<p class="note">CO2 超過 1000 ppm 或 PM2.5 超過 35 ug/m³ 時，數字會以紅色顯示。數據來自 Smart Life 空氣質量檢測儀，每 30 分鐘自動更新一次，重新整理頁面即可看到最新數據。</p>
</div></body></html>
"""


def main():
    reading = fetch()
    history = load_history()
    if not history or history[-1]["time"] != reading["time"]:
        history.append(reading)
    history = history[-96:]
    (HERE / "history.json").write_text(json.dumps(history, ensure_ascii=False, indent=2))
    (HERE / "index.html").write_text(render(reading, history))
    print(json.dumps(reading, ensure_ascii=False))


if __name__ == "__main__":
    main()
