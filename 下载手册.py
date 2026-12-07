import os

import requests
from pypdf import PdfReader

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
}

ITEMS = [
    ("SMC_温控器综合样本.pdf",
     "https://www2.smc.com.cn/Webpdf/zh/TemperatureControlEquipment/温控综合.pdf"),
    ("SMC_薄型气缸CQ2.pdf",
     "https://www2.smc.com.cn/Webpdf/zh/Cylinder/CompactAirCylinders/CQ2.pdf"),
    ("SMC_带导杆薄型气缸CQM.pdf",
     "https://www2.smc.com.cn/Webpdf/zh/Cylinder/CompactAirCylinders/CQM.pdf"),
    ("明纬_封闭型开关电源_安装手册.pdf",
     "https://www.meanwell.com.cn/Upload/PDF/Enclosed_Type_CH.pdf"),
    ("明纬_DCDC转换器_安装手册.pdf",
     "https://www.meanwell.com.cn/Upload/PDF/DC-DC_CH.pdf"),
    ("明纬_LED驱动电源_安装手册.pdf",
     "https://www.meanwell.com.cn/Upload/PDF/LED_CH.pdf"),
]

os.makedirs("手册", exist_ok=True)

for name, url in ITEMS:
    path = os.path.join("手册", name)
    if os.path.exists(path):
        print(f"[已有] {name}，跳过")
        continue
    try:
        r = requests.get(url, headers=UA, timeout=180)
    except Exception as e:
        print(f"[网络失败] {name}: {e}")
        continue

    if r.status_code != 200 or not r.content.startswith(b"%PDF"):
        print(f"[不是 PDF] {name}  status={r.status_code}  size={len(r.content)}")
        continue

    with open(path, "wb") as f:
        f.write(r.content)

    try:
        reader = PdfReader(path)
        pages = len(reader.pages)
        sample = 0
        for p in reader.pages[:5]:
            sample += len(p.extract_text() or "")
        print(f"[OK] {name}  {len(r.content)/1024/1024:.1f} MB  {pages} 页  前5页 {sample} 字")
        if sample < 100:
            os.remove(path)
            print(f"     ↑ 抽不出文字（扫描版），已删除")
    except Exception as e:
        os.remove(path)
        print(f"[坏文件] {name}: {type(e).__name__}  已删除")
