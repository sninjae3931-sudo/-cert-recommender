"""자격증 추천 로직 (Streamlit 없이도 테스트 가능)

데이터 범위: 한국산업인력공단 검정형 국가기술자격(기술사·기능장·기사·산업기사·기능사·서비스).
국가전문자격(세무사, 공인중개사 등)은 통계가 없어 pro_list.csv의 '참고 종목'으로만 보여준다.
※ MAJOR_MAP, GOALS의 매핑·가중치는 팀이 직접 설계한 가정이다.
"""
import numpy as np, pandas as pd

# 전공 계열 -> main(직접 관련 직무분야), sub(간접 관련), ref(통계 없는 국가전문자격 계열명), note
MAJOR_MAP = {
 "컴퓨터·소프트웨어·정보통신": dict(main=["정보기술"], sub=["통신","방송.무선","사무"], ref=["기술지도사"]),
 "전기·전자":                  dict(main=["전기","전자"], sub=["통신","에너지.기상","정보기술","안전관리"], ref=[]),
 "기계·자동차·항공·조선":      dict(main=["기계제작","기계장비설비.설치","금형.공작기계","자동차","항공","조선"],
                                   sub=["용접","금속.재료","판금.제관.새시","철도","도장.도금","단조.주조","안전관리"], ref=[]),
 "건축·토목·도시":             dict(main=["건축","토목","건설배관"], sub=["도시.교통","조경","건설기계운전","안전관리"],
                                   ref=["주택관리사보","감정평가사","공인중개사"]),
 "화학·신소재·환경·에너지":    dict(main=["화공","환경","금속.재료","에너지.기상"], sub=["위험물","안전관리","식품","비파괴검사"],
                                   ref=["정수시설운영관리사"]),
 "안전·소방·방재":             dict(main=["안전관리","위험물"], sub=["전기","환경","건설배관","비파괴검사"],
                                   ref=["소방시설관리사","산업안전지도사","산업보건지도사","소방안전교육사"]),
 "산업경영·물류·유통":         dict(main=["경영","생산관리","사무"], sub=["영업.판매","회계","운전.운송","정보기술"],
                                   ref=["경영지도사","물류관리사","경매사","검수사","검량사","감정사"]),
 "회계·세무·금융·경제":        dict(main=["회계","사무"], sub=["경영","영업.판매"], ref=["세무사","관세사","감정평가사","손해평가사"]),
 "법·행정·정치":               dict(main=["사무"], sub=["경영","사회복지.종교"], ref=["행정사","공인노무사","가맹거래사","관세사","변리사"]),
 "식품·조리·외식":             dict(main=["식품","조리","제과.제빵"], sub=["농업","축산","안전관리"], ref=["농산물품질관리사"]),
 "농림·수산·생명":             dict(main=["농업","임업","축산","어업"], sub=["식품","환경","조경"],
                                   ref=["농산물품질관리사","수산물품질관리사","경매사","손해평가사"]),
 "디자인·미술·공예":           dict(main=["디자인","인쇄.사진","목재.가구.공예"], sub=["의복","섬유","방송","조경"],
                                   ref=["박물관 및 미술관 준학예사","국가유산수리기술자","국가유산수리기능자"]),
 "미용·패션·의류":             dict(main=["이용.미용","의복","섬유"], sub=["디자인"], ref=[]),
 "보건·의료":                  dict(main=["보건.의료"], sub=["사회복지.종교","안전관리","이용.미용"], ref=[],
                                   note="간호사·물리치료사 등 보건의료 면허는 보건복지부 소관이라 이 데이터에 없습니다."),
 "사회복지·상담·심리·청소년":  dict(main=["사회복지.종교","보건.의료"], sub=["교육.자연.과학.사회과학"],
                                   ref=["사회복지사 1급","청소년지도사","청소년상담사"]),
 "교육·사범":                  dict(main=["교육.자연.과학.사회과학"], sub=["사무","사회복지.종교"],
                                   ref=["한국어교육능력검정시험","청소년지도사"],
                                   note="교원자격증(교사 면허)은 이 데이터에 없습니다."),
 "체육·스포츠·레저":           dict(main=["숙박.여행.오락.스포츠"], sub=["보건.의료","사회복지.종교","안전관리","교육.자연.과학.사회과학"],
                                   ref=["청소년지도사","소방안전교육사"],
                                   note="생활·전문스포츠지도사 등 체육 전문 자격은 이 통계에 없어 추천 종목이 적습니다. 보조 정보로 봐주세요."),
 "관광·호텔·항공서비스":       dict(main=["숙박.여행.오락.스포츠"], sub=["영업.판매","경영","사무","항공"],
                                   ref=["관광통역안내사","국내여행안내사","호텔관리사","호텔경영사","호텔서비스사"]),
 "어문·인문·사회과학":         dict(main=["사무","교육.자연.과학.사회과학"], sub=["경영","사회복지.종교"],
                                   ref=["한국어교육능력검정시험","관광통역안내사","박물관 및 미술관 준학예사"]),
 "전공 무관(범용)":            dict(main=[], sub=[], ref=[]),
 "직접 선택(직무분야)":        dict(main=[], sub=[], ref=[]),
}

# 목표별 가중치: fit(적합도) eff(취득효율) dem(수요) grade(등급선호). fit_floor: 전공 밖 종목에 주는 최소 적합도(0이면 제외)
GRADE_PREF = {
 "취업":   {"기사":100,"산업기사":85,"서비스":70,"기능사":60,"기능장":50,"기술사":50},
 "스펙":   {"서비스":100,"기능사":90,"산업기사":60,"기사":40,"기능장":20,"기술사":10},
 "전문성": {"기술사":100,"기능장":90,"기사":80,"산업기사":50,"서비스":40,"기능사":30},
 "이직":   {"기사":90,"산업기사":80,"서비스":80,"기능사":50,"기능장":50,"기술사":60},
 "창업":   {"기능사":90,"기능장":90,"산업기사":70,"서비스":70,"기사":60,"기술사":50},
 "인기":   {},
}
GOALS = {
 "취업 준비(전공 직무)":      dict(fit=.45, eff=.20, dem=.20, grade=.15, pref="취업",   floor=0,  desc="내 전공과 직접 관련되고 채용 시장에서 통용되는 기사·산업기사 중심"),
 "학점·단기 스펙(빠르게)":    dict(fit=.20, eff=.50, dem=.10, grade=.20, pref="스펙",   floor=0,  desc="합격률이 높아 단기간에 딸 수 있는 자격증 중심"),
 "이직·커리어 전환":          dict(fit=.25, eff=.25, dem=.35, grade=.15, pref="이직",   floor=30, desc="전공 밖 분야도 포함해, 수요가 큰 자격증 중심"),
 "전문성·상위 자격":          dict(fit=.45, eff=.05, dem=.10, grade=.40, pref="전문성", floor=0,  desc="기사 이상·기술사·기능장처럼 장기적으로 전문성을 쌓는 자격증 중심"),
 "창업·자영업 준비":          dict(fit=.30, eff=.20, dem=.30, grade=.20, pref="창업",   floor=20, desc="개인이 기술로 사업할 수 있는 분야(조리·미용·제과제빵 등) 가산",
                                   boost=["조리","제과.제빵","이용.미용","건설기계운전","농업","축산","자동차","건축"]),
 "대중적 자격증(수요 우선)":  dict(fit=.30, eff=.10, dem=.60, grade=.00, pref="인기",   floor=0,  desc="많은 사람이 응시하고 응시자가 늘고 있는 자격증 중심"),
}
MIN_TAKERS = {"기술사":50, "기능장":50}   # 소수 응시 등급은 기준을 낮춤(그 외 200명)

def load(path="master.csv", term="term.csv"):
    m = pd.read_csv(path)
    import os
    if os.path.exists(term):   # fetch_term.py로 만든 취득소요기간 (없으면 자동으로 건너뜀)
        t = pd.read_csv(term)[["종목", "취득소요일", "필기1회비율"]]
        m = m.merge(t, on="종목", how="left")
    else:
        m["취득소요일"] = np.nan; m["필기1회비율"] = np.nan
    w = (m["필기합격률_3y"].fillna(0)/100).where(m["필기합격률_3y"].fillna(0) > 0, 1.0)
    p = (m["실기합격률_3y"].fillna(0)/100).where(m["실기합격률_3y"].fillna(0) > 0, 1.0)
    m["통과확률"] = (w*p*100).round(1)   # 필기 x 실기 합격률 (한 번에 통과할 확률의 근사)
    r = m["통과확률"].rank(pct=True)*100
    m["난이도(추정)"] = np.where(r >= 66, "쉬운 편", np.where(r >= 33, "보통", "어려운 편"))  # 합격률 기준 추정
    return m

def load_pro(path="pro_list.csv"):
    return pd.read_csv(path)

def pct(s):
    return s.rank(pct=True)*100

def ref_certs(pro, major):
    """통계는 없지만 해당 전공과 관련된 국가전문자격 목록"""
    keys = MAJOR_MAP[major]["ref"]
    return pro[pro["계열명"].isin(keys)]["종목명"].tolist()

# 학년/상태별 등급 선호 보정(가정): 기초 자격은 저학년에, 기사급은 고학년·졸업생에 가산
YEARS = ["선택 안 함", "1학년", "2학년", "3학년", "4학년·졸업예정", "졸업·취준생", "직장인"]
YEAR_ADJ = {
 "1학년":  {"서비스":10,"기능사":10,"산업기사":0,"기사":-10,"기능장":-20,"기술사":-30},
 "2학년":  {"서비스":10,"기능사":5,"산업기사":5,"기사":-5,"기능장":-15,"기술사":-25},
 "3학년":  {"서비스":0,"기능사":-5,"산업기사":5,"기사":10,"기능장":-10,"기술사":-20},
 "4학년·졸업예정": {"서비스":0,"기능사":-5,"산업기사":5,"기사":10,"기능장":-5,"기술사":-15},
 "졸업·취준생":    {"서비스":0,"기능사":-5,"산업기사":5,"기사":10,"기능장":0,"기술사":-10},
 "직장인": {"서비스":0,"기능사":-5,"산업기사":0,"기사":10,"기능장":10,"기술사":10},
}

def _reason(r, floor):
    p = []
    if r["적합도"] >= 100: p.append(f"전공·희망 직무와 직접 관련된 '{r['분야']}' 분야")
    elif r["적합도"] >= 80: p.append(f"관심 분야('{r['분야']}')와 관련")
    elif r["적합도"] >= 50: p.append(f"전공과 간접 관련된 '{r['분야']}' 분야")
    else: p.append(f"전공 밖 '{r['분야']}' 분야지만 목표상 포함")
    if r["효율점수"] >= 70: p.append(f"합격률 기준 한 번에 통과할 확률이 상위 {max(1, round(100-r['효율점수']))}% 수준")
    elif r["효율점수"] <= 30: p.append("합격률이 낮은 편이라 충분한 준비 필요")
    if r["수요점수"] >= 70: p.append(f"연 응시자 {int(r['필기응시_2025']):,}명으로 수요가 큰 편")
    g = r["접수증감률_21_25"]
    if pd.notna(g) and g >= 10: p.append(f"최근 5년 접수 {g:+.0f}% 증가")
    elif pd.notna(g) and g <= -10: p.append(f"최근 5년 접수 {g:+.0f}% 감소")
    if r["등급점수"] >= 85: p.append(f"목표·학년에 잘 맞는 등급({r['등급']})")
    if pd.notna(r.get("취득소요일")): p.append(f"응시자 평균 취득까지 약 {r['취득소요일']/30:.0f}개월")
    return " · ".join(p)

def recommend(m, major, goal, grades=None, top=10, custom_fields=None,
              year=None, interests=None, jobs=None):
    spec = MAJOR_MAP[major]; g = GOALS[goal]
    main, sub = list(spec["main"]), spec["sub"]
    if major == "직접 선택(직무분야)": main = list(custom_fields or [])
    interests, jobs = list(interests or []), list(jobs or [])
    thr = m["등급"].map(MIN_TAKERS).fillna(200)
    d = m[(m["필기응시_2025"] >= thr) & (m["연도수"] >= 3)].copy()
    if grades: d = d[d["등급"].isin(grades)]
    no_major = major == "전공 무관(범용)" and not (interests or jobs)
    if no_major:
        d["적합도"] = 100
    else:
        d["적합도"] = np.where(d["분야"].isin(main), 100, np.where(d["분야"].isin(sub), 50, 0))
        d["적합도"] = np.where(d["분야"].isin(interests), np.maximum(d["적합도"], 80), d["적합도"])
        d["적합도"] = np.where(d["분야"].isin(jobs), 100, d["적합도"])
        if g.get("boost"):
            d["적합도"] = np.where(d["분야"].isin(g["boost"]), d["적합도"].clip(lower=60), d["적합도"])
        d["적합도"] = d["적합도"].where(d["적합도"] > 0, g["floor"])
        d = d[d["적합도"] > 0]
    if d.empty: return d
    d["효율점수"] = pct(d["통과확률"])
    if d["취득소요일"].notna().any():   # 소요기간이 있으면 효율에 25% 반영(등급 내 비교, 짧을수록 유리)
        speed = 100 - d.groupby("등급")["취득소요일"].rank(pct=True)*100
        d["효율점수"] = np.where(speed.notna(), 0.75*d["효율점수"] + 0.25*speed, d["효율점수"])
    size = pct(np.log1p(d["필기응시_2025"]))
    grow = pct(d["접수증감률_21_25"].clip(-50, 100).fillna(0))
    d["수요점수"] = 0.7*size + 0.3*grow
    adj = YEAR_ADJ.get(year, {})
    d["등급점수"] = (d["등급"].map(GRADE_PREF[g["pref"]]).fillna(50) + d["등급"].map(adj).fillna(0)).clip(0, 100)
    d["종합점수"] = g["fit"]*d["적합도"] + g["eff"]*d["효율점수"] + g["dem"]*d["수요점수"] + g["grade"]*d["등급점수"]
    d = d.sort_values("종합점수", ascending=False).head(top).copy()
    d["추천이유"] = d.apply(lambda r: _reason(r, g["floor"]), axis=1)
    d.insert(0, "순위", range(1, len(d)+1))
    cols = ["순위","종목","등급","분야","종합점수","적합도","효율점수","수요점수","등급점수","통과확률","난이도(추정)",
            "필기합격률_2025","실기합격률_2025","필기응시_2025","접수증감률_21_25","취득소요일","추천이유"]
    return d[cols].round(1).reset_index(drop=True)

# ---------- 비교 ----------
def compare(m, names, rec=None):
    rows = {}
    for n in names:
        r = m[m["종목"] == n].iloc[0]
        f = lambda v, fmt="{:.1f}": "-" if pd.isna(v) or v == 0 else fmt.format(v)
        sc = rec[rec["종목"] == n]["종합점수"] if rec is not None else []
        rows[n] = {
            "등급": r["등급"], "직무분야": r["분야"], "난이도(합격률 기준 추정)": r["난이도(추정)"],
            "한 번에 통과할 확률(%)": f(r["통과확률"]),
            "필기 합격률 2025(%)": f(r["필기합격률_2025"]), "실기 합격률 2025(%)": f(r["실기합격률_2025"]),
            "2025 필기 응시자(명)": f(r["필기응시_2025"], "{:,.0f}"),
            "접수 증감 2021→25(%)": f(r["접수증감률_21_25"], "{:+.0f}"),
            "응시자 평균 취득 소요(일)": f(r["취득소요일"], "{:,.0f}") if pd.notna(r["취득소요일"]) else "데이터 없음",
            "추천 종합점수": f(sc.iloc[0]) if len(sc) else "-",
            "응시 자격 · 시험 과목 · 시험 일정 · 활용 분야": "Q-Net에서 확인 필요",
        }
    return pd.DataFrame(rows)

# ---------- 등급 사다리(같은 이름 계열의 하위→상위 자격) ----------
LADDER = ["기능사", "산업기사", "기사", "기능장", "기술사"]
LADDER_LABEL = {"기능사": "🔰 기초", "산업기사": "🔧 중급", "기사": "🎯 심화", "기능장": "🏆 전문", "기술사": "🏆 전문"}
def _stem(name, grade):
    return name[:-len(grade)] if name.endswith(grade) else name

def ladder(m, name):
    r = m[m["종목"] == name].iloc[0]
    if r["등급"] not in LADDER: return pd.DataFrame()
    stem = _stem(name, r["등급"])
    rows = [x for _, x in m[m["등급"].isin(LADDER)].iterrows() if _stem(x["종목"], x["등급"]) == stem]
    d = pd.DataFrame(rows)
    if d.empty: return d
    d["_o"] = d["등급"].map({g: i for i, g in enumerate(LADDER)})
    d = d.sort_values("_o")
    d.insert(0, "단계", d["등급"].map(LADDER_LABEL))
    return d[["단계","종목","등급","분야","통과확률","필기합격률_2025","실기합격률_2025","필기응시_2025","취득소요일"]].reset_index(drop=True)

def has_practical(m, name):
    r = m[m["종목"] == name].iloc[0]
    return pd.notna(r["실기응시_2025"]) and r["실기응시_2025"] > 0

# ---------- 직무분야 커버리지(부족 자격 분석) ----------
def coverage(m, field, owned, n=10):
    d = m[(m["분야"] == field) & (m["필기응시_2025"] >= m["등급"].map(MIN_TAKERS).fillna(200))]
    d = d.sort_values("필기응시_2025", ascending=False).head(n).copy()
    d["보유"] = d["종목"].isin(owned)
    pct_cov = d["보유"].mean()*100 if len(d) else 0
    gaps = d[~d["보유"]].sort_values(["통과확률", "필기응시_2025"], ascending=False)
    nxt = []   # 보유 자격의 바로 위 등급
    for o in owned:
        if o in set(m["종목"]):
            lad = ladder(m, o)
            if not lad.empty and lad["종목"].isin([o]).any():
                i = lad.index[lad["종목"] == o][0]
                nxt += [x for x in lad["종목"].iloc[i+1:i+2].tolist() if x not in owned]
    return d, pct_cov, gaps, nxt

if __name__ == "__main__":
    m = load(); pro = load_pro()
    allg = ["기능사","산업기사","기사","서비스","기능장","기술사"]
    print(f"전공 {len(MAJOR_MAP)}개 x 목표 {len(GOALS)}개")
    for major in MAJOR_MAP:
        n = []
        for goal in GOALS:
            r = recommend(m, major, goal, allg, top=10, custom_fields=["조리"])
            n.append(len(r))
        print(f"{major:<18} 추천수 {n}  참고전문자격 {len(ref_certs(pro, major))}")
