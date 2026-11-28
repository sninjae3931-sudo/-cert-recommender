"""자격증 추천 로직 (Streamlit 없이도 테스트 가능)"""
import numpy as np, pandas as pd

# 전공 계열 -> (주 직무분야, 보조 직무분야). 팀이 검토·수정할 가정(직접 만든 매핑표)
MAJOR_MAP = {
 "컴퓨터·소프트웨어": (["정보기술"], ["통신", "방송.무선", "사무"]),
 "전기·전자":        (["전기", "전자"], ["통신", "에너지.기상", "정보기술"]),
 "기계·자동차·항공": (["기계제작", "기계장비설비.설치", "금형.공작기계", "자동차", "항공"], ["용접", "금속.재료", "안전관리", "판금.제관.새시", "철도"]),
 "건축·토목":        (["건축", "토목", "건설배관"], ["도시.교통", "조경", "건설기계운전", "안전관리"]),
 "화학·환경·안전":   (["화공", "환경", "안전관리", "위험물"], ["에너지.기상", "식품"]),
 "경영·회계·사무":   (["경영", "회계", "사무"], ["영업.판매", "정보기술"]),
 "식품·조리":        (["식품", "조리", "제과.제빵"], ["위생", "안전관리"]),
 "디자인·예술":      (["디자인", "인쇄.사진"], ["의복", "섬유", "목재.가구.공예"]),
 "보건·복지":        (["보건.의료", "사회복지.종교"], ["이용.미용", "안전관리"]),
 "전공 무관(범용)":  ([], []),
}
GOALS = {  # 가중치: 적합도, 취득효율, 수요
 "취업 준비":      dict(fit=0.50, eff=0.25, dem=0.25),
 "학점·가산점":    dict(fit=0.25, eff=0.60, dem=0.15),
 "이직·전문성":    dict(fit=0.60, eff=0.15, dem=0.25),
}

def load(path="master.csv"):
    m = pd.read_csv(path)
    # 필기/실기 단계가 없는 종목은 해당 단계를 100%로 간주
    w = (m["필기합격률_3y"].fillna(0)/100).where(m["필기합격률_3y"].fillna(0) > 0, 1.0)
    p = (m["실기합격률_3y"].fillna(0)/100).where(m["실기합격률_3y"].fillna(0) > 0, 1.0)
    m["통과확률"] = (w*p*100).round(1)          # 필기 x 실기 합격률 (한 번에 통과할 확률의 근사)
    return m

def pct(s):  # 0~100 백분위
    return s.rank(pct=True)*100

def recommend(m, major, goal, grades=None, top=10, min_takers=200):
    d = m[(m["필기응시_2025"] >= min_takers) & (m["연도수"] >= 3)].copy()
    if grades: d = d[d["등급"].isin(grades)]
    main, sub = MAJOR_MAP[major]
    d["적합도"] = np.where(d["분야"].isin(main), 100, np.where(d["분야"].isin(sub), 50, 0))
    if major != "전공 무관(범용)":
        d = d[d["적합도"] > 0]
    else:
        d["적합도"] = 100
    if d.empty: return d
    d["효율점수"] = pct(d["통과확률"])
    size = pct(np.log1p(d["필기응시_2025"]))
    grow = pct(d["접수증감률_21_25"].clip(-50, 100).fillna(0))
    d["수요점수"] = 0.7*size + 0.3*grow
    w = GOALS[goal]
    d["종합점수"] = w["fit"]*d["적합도"] + w["eff"]*d["효율점수"] + w["dem"]*d["수요점수"]
    cols = ["종목","등급","분야","종합점수","적합도","효율점수","수요점수","통과확률","필기합격률_2025","실기합격률_2025","필기응시_2025","접수증감률_21_25"]
    return d.sort_values("종합점수", ascending=False)[cols].head(top).round(1).reset_index(drop=True)

if __name__ == "__main__":
    m = load()
    for major, goal, gr in [("컴퓨터·소프트웨어","취업 준비",["산업기사","기사","서비스"]),
                            ("기계·자동차·항공","학점·가산점",["산업기사","기사","기능사"]),
                            ("경영·회계·사무","취업 준비",None)]:
        print(f"\n== {major} / {goal} / {gr}")
        print(recommend(m, major, goal, gr, top=7).to_string())
    print(sorted(set(m["분야"]) - {x for a,b in MAJOR_MAP.values() for x in a+b}))
