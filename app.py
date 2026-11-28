import streamlit as st
from recommend import load, recommend, MAJOR_MAP, GOALS

st.set_page_config(page_title="맞춤형 자격증 추천", layout="wide")
st.title("나에게 맞는 효율적인 자격증 추천 도우미")
st.caption("데이터: 한국산업인력공단 2026 국가기술자격 통계연보 (2021~2025, 검정형 종목별 시험·취득 현황)")

m = load()
c1, c2, c3 = st.columns(3)
major = c1.selectbox("전공 계열", list(MAJOR_MAP))
goal = c2.selectbox("목표", list(GOALS))
grades = c3.multiselect("등급", ["기능사", "산업기사", "기사", "서비스", "기능장", "기술사"],
                        default=["기능사", "산업기사", "기사", "서비스"])
with st.expander("점수 가중치 보기"):
    w = GOALS[goal]
    st.write(f"종합점수 = 적합도×{w['fit']} + 취득효율×{w['eff']} + 수요×{w['dem']}")

res = recommend(m, major, goal, grades, top=10)
if res.empty:
    st.warning("조건에 맞는 종목이 없어요. 등급을 더 선택해 보세요.")
else:
    st.subheader("추천 TOP 10")
    st.dataframe(res, use_container_width=True, hide_index=True)
    st.bar_chart(res.set_index("종목")[["적합도", "효율점수", "수요점수"]])

st.info("한계: 합격률은 난이도의 대리 지표일 뿐이며(응시자 구성 차이), '적합도'는 직무분야와 전공의 "
        "직접 만든 매핑에 기반한 추정입니다. 실제 취업·연봉 성과 데이터는 반영하지 않았습니다.")
