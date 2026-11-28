"""등급별 취득소요기간 현황 API -> term.csv  (공공데이터포털 '등급별 취득소요기간현황' 활용신청 후 인증키 필요)
사용법:  (윈도우)  set QNET_KEY=발급받은_인증키     python fetch_term.py
         (맥)      export QNET_KEY=발급받은_인증키   python3 fetch_term.py
"""
import os, sys, time, xml.etree.ElementTree as ET
import pandas as pd, requests

URL = "http://openapi.q-net.or.kr/api/service/rest/InquiryQualDateTermSVC/getList"
GRADES = {"10": "기술사", "20": "기능장", "30": "기사", "31": "산업기사", "40": "기능사"}

def parse_items(xml_text):
    root = ET.fromstring(xml_text)
    code = root.findtext(".//resultCode")
    if code != "00":
        raise RuntimeError(f"API 오류 {code}: {root.findtext('.//resultMsg')}")
    rows = []
    for it in root.findall(".//item"):
        g = lambda t: it.findtext(t)
        num = lambda t: float(g(t)) if g(t) not in (None, "") else None
        p1, p2, p3 = num("accumPil_1TimeExamCnt") or 0, num("accumPil_2TimeExamCnt") or 0, num("accumPil_3TimeExamCnt") or 0
        rows.append(dict(종목=g("jmNm"), 등급=g("grdNm"), 통계년도=g("statisYy"),
                         취득소요일=num("accumAcquAvgTermDays"),
                         필기1회비율=round(p1 / (p1 + p2 + p3) * 100, 1) if (p1 + p2 + p3) else None))
    total = int(root.findtext(".//totalCount") or 0)
    return rows, total

def fetch(key, year, grd, per=100):
    out, page = [], 1
    while True:
        r = requests.get(URL, params={"ServiceKey": key, "baseYY": year, "grdCd": grd, "pageNo": page, "numOfRows": per}, timeout=30)
        rows, total = parse_items(r.text)
        out += rows
        if page * per >= total: return out
        page += 1; time.sleep(0.2)

if __name__ == "__main__":
    key = os.environ.get("QNET_KEY") or (sys.argv[1] if len(sys.argv) > 1 else None)
    if not key: sys.exit("인증키가 없어요. QNET_KEY 환경변수로 넣어주세요.")
    allrows = []
    for grd, name in GRADES.items():
        for year in (2025, 2024, 2023, 2022):          # 가장 최근 연도부터 시도
            rows = fetch(key, year, grd)
            if rows: print(name, year, len(rows), "종목"); allrows += rows; break
        else: print(name, "데이터 없음")
    df = pd.DataFrame(allrows).drop_duplicates("종목")
    df.to_csv("term.csv", index=False, encoding="utf-8-sig"); print("term.csv 저장:", len(df))
