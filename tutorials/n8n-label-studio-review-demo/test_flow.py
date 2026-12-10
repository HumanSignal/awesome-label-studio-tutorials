"""End-to-end test of the demo: send an extraction result, review the low-confidence fields, check the final output.

    python test_flow.py            # reviewer answers via the Label Studio API (fast check)
    python test_flow.py --ui       # only send the invoice, then review by hand at http://localhost:8081
"""
import base64
import io
import json
import sys
import time
import urllib.request

from PIL import Image, ImageDraw, ImageFont

N8N = "http://localhost:5678"
LS = "http://localhost:8081"
HDR = {"Authorization": "Token demo0token0aipf0n8n0labelstudio00", "Content-Type": "application/json"}


def crop(label, text):
    """Fake 'region crop' of a scanned invoice: what the reviewer sees next to the extracted value."""
    img = Image.new("RGB", (520, 70), (250, 248, 240))
    d = ImageDraw.Draw(img)
    try:
        f1, f2 = ImageFont.truetype("arial.ttf", 14), ImageFont.truetype("cour.ttf", 26)
    except OSError:
        f1 = f2 = ImageFont.load_default()
    d.text((10, 6), label, fill=(90, 90, 90), font=f1)
    d.text((10, 28), text, fill=(20, 20, 60), font=f2)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def call(url, data=None, method=None, headers=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                 headers=headers or {"Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req) as r:
        body = r.read()
        return json.loads(body) if body else None


def main():
    inv_id = f"INV-{int(time.time()) % 100000}"
    invoice = {"invoice_id": inv_id, "fields": [
        {"name": "vendor", "value": "Northwind Supplies Ltd", "confidence": 0.97, "crop": crop("Vendor", "Northwind Supplies Ltd")},
        {"name": "invoice_number", "value": "NW-20931", "confidence": 0.93, "crop": crop("Invoice #", "NW-20931")},
        # OCR read 1,248.00 as 1,240.00 -> reviewer must fix it
        {"name": "total", "value": "1,240.00", "confidence": 0.62, "crop": crop("Total due (USD)", "1,248.00")},
        # low confidence but actually right -> reviewer confirms
        {"name": "due_date", "value": "2026-12-31", "confidence": 0.71, "crop": crop("Due date", "31 Dec 2026")},
    ]}
    call(f"{N8N}/webhook/invoice-in", invoice)
    print("sent", inv_id)
    time.sleep(3)
    tasks = call(f"{LS}/api/tasks?project=1&fields=all&page_size=1000", headers=HDR)
    tasks = tasks.get("tasks", tasks) if isinstance(tasks, dict) else tasks
    mine = [t for t in tasks if t["data"].get("invoice_id") == inv_id]
    print("review tasks created:", [t["data"]["field"] for t in mine])
    if "--ui" in sys.argv:
        print("Now review them in Label Studio:", f"{LS}/projects/1/data")
        return
    for t in mine:
        wrong = t["data"]["field"] == "total"
        result = [{"from_name": "verdict", "to_name": "extracted", "type": "choices",
                   "value": {"choices": ["Wrong" if wrong else "Correct"]}}]
        if wrong:
            result.append({"from_name": "fixed", "to_name": "extracted", "type": "textarea",
                           "value": {"text": ["1,248.00"]}})
        call(f"{LS}/api/tasks/{t['id']}/annotations", {"result": result}, "POST", HDR)
        print("reviewed", t["data"]["field"])
        time.sleep(2)
    print("waiting for n8n to resume ...")
    time.sleep(6)


if __name__ == "__main__":
    main()
