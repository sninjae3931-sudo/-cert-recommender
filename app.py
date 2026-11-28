import json, datetime as dt
import pandas as pd
import streamlit as st
from recommend import (load, load_pro, recommend, ref_certs, compare, ladder, has_practical, coverage,
                       MAJOR_MAP, GOALS, YEARS)

QNET = "https://www.q-net.or.kr"
STATUS = ["관심 있음", "준비 중", "취득 완료"]
ICON = {"관심 있음": "⭐", "준비 중": "📘", "취득 완료": "✅"}

st.set_page_config(page_title="맞춤형 자격증 추천", layout="wide")
st.title("나에게 맞는 효율적인 자격증 추천 도우미")
st.caption("데이터: 한국산업인력공단 2026 국가기술자격 통계연보 (2021~2025, 검정형 종목별 시험·취득 현황)")

m = load()
pro = load_pro()
fields = sorted(m["분야"].dropna().unique())
ss = st.session_state
ss.setdefault("my", {})

# ───────── 입력 (기존 구조 유지 + 내 정보 확장) ─────────
c1, c2 = st.columns(2)
major = c1.selectbox("전공 계열", list(MAJOR_MAP))
goal = c2.selectbox("목표", list(GOALS))
st.caption(f"💡 {GOALS[goal]['desc']}")

custom = None
if major == "직접 선택(직무분야)":
    custom = st.multiselect("관심 있는 직무분야를 고르세요", fields, default=["정보기술"])

grades = st.multiselect("등급", ["기능사", "산업기사", "기사", "서비스", "기능장", "기술사"],
                        default=["기능사", "산업기사", "기사", "서비스"])
with st.expander("내 정보 더 입력하기 (선택) — 학년·관심 분야·희망 직무"):
    e1, e2, e3 = st.columns(3)
    year = e1.selectbox("학년/상태", YEARS)
    interests = e2.multiselect("관심 분야 (직무분야)", fields, help="가볍게 관심 있는 분야. 적합도 80점으로 반영")
    jobs = e3.multiselect("희망 직무 (직무분야)", fields, help="꼭 하고 싶은 직무. 적합도 100점으로 반영")
    st.caption("직무분야는 한국산업인력공단의 공식 분류를 사용합니다. 학년별 등급 선호는 직접 설계한 가정입니다.")

note = MAJOR_MAP[major].get("note")
if note:
    st.warning(note)

res = recommend(m, major, goal, grades, top=20, custom_fields=custom,
                year=None if year == YEARS[0] else year, interests=interests, jobs=jobs)
names_rec = res["종목"].tolist() if not res.empty else []

tab_rec, tab_cmp, tab_road, tab_job, tab_my = st.tabs(
    ["🎯 추천", "⚖️ 비교", "🗺️ 취득 로드맵", "🧭 직무·부족 자격 분석", f"📋 내 자격증 ({len(ss.my)})"])

# ───────── 1. 추천 ─────────
with tab_rec:
    with st.expander("점수 계산 방식 보기"):
        g = GOALS[goal]
        st.write(f"종합점수 = 적합도×{g['fit']} + 취득효율×{g['eff']} + 수요×{g['dem']} + 등급선호×{g['grade']}")
        st.markdown("- **적합도**: 전공·희망 직무와 직접 관련(100) / 관심 분야(80) / 간접 관련(50)  \n"
                    "- **취득효율**: 필기×실기 합격률(최근 3년)의 백분위. 취득소요기간 데이터가 있으면 25% 반영  \n"
                    "- **수요**: 응시자 규모와 2021~2025 접수 증감의 백분위  \n"
                    "- **등급선호**: 목표·학년별로 선호하는 등급에 높은 점수  \n"
                    "※ 전공 매핑과 가중치는 직접 설계한 가정입니다.")
    if res.empty:
        st.warning("조건에 맞는 종목이 없어요. 등급이나 직무분야를 더 선택해 보세요.")
    else:
        st.subheader("추천 TOP 10")
        show = ["순위", "종목", "등급", "분야", "종합점수", "적합도", "효율점수", "수요점수", "통과확률", "난이도(추정)", "추천이유"]
        st.dataframe(res.head(10)[show], hide_index=True)
        st.bar_chart(res.head(10).set_index("종목")[["적합도", "효율점수", "수요점수"]])
        st.markdown("**내 자격증에 담기**")
        a, b, c = st.columns([4, 2, 1])
        pick = a.multiselect("담을 자격증", names_rec[:10], label_visibility="collapsed", placeholder="추천 결과에서 선택")
        st_pick = b.selectbox("상태", STATUS, label_visibility="collapsed")
        if c.button("담기"):
            for n in pick: ss.my[n] = st_pick
            st.success(f"{len(pick)}개를 '{st_pick}'으로 담았어요. '내 자격증' 탭에서 확인하세요.")
    refs = ref_certs(pro, major)
    if refs:
        with st.expander(f"참고: 통계는 없지만 관련 있는 국가전문자격 ({len(refs)}개)"):
            st.write(", ".join(refs))
            st.caption("국가전문자격은 이 통계에 응시·합격 데이터가 없어 점수화하지 않았습니다.")

# ───────── 2. 비교 ─────────
with tab_cmp:
    if not names_rec:
        st.info("먼저 추천 결과가 나오는 조건을 선택해 주세요.")
    else:
        sel = st.multiselect("추천 결과 중 비교할 자격증 (2~3개)", names_rec, default=names_rec[:2], max_selections=3)
        if len(sel) < 2:
            st.info("2개 이상 선택해 주세요.")
        else:
            st.dataframe(compare(m, sel, res), use_container_width=True)
            st.caption(f"응시 자격·시험 과목·시험 일정·활용 분야는 통계 데이터에 없어 임의로 채우지 않았습니다. "
                       f"종목명으로 [Q-Net]({QNET})에서 공식 정보를 확인하세요. '난이도'는 합격률 기준 추정이며 실제 체감 난이도와 다를 수 있어요.")

# ───────── 3. 로드맵 ─────────
with tab_road:
    allnames = names_rec + [n for n in sorted(m["종목"]) if n not in names_rec]
    target = st.selectbox("취득하고 싶은 자격증 (검색 가능)", allnames)
    lad = ladder(m, target)
    st.markdown("#### 1) 등급별 단계 (초보자는 아래 단계부터)")
    if len(lad) > 1:
        st.dataframe(lad.rename(columns={"필기합격률_2025": "필기합격률(%)", "실기합격률_2025": "실기합격률(%)",
                                         "필기응시_2025": "2025 응시자", "통과확률": "통과확률(%)"}), hide_index=True)
        st.caption("같은 이름 계열의 하위→상위 자격입니다. 상위 등급은 학력·경력 응시 조건이 있을 수 있으니 Q-Net에서 확인하세요.")
    else:
        st.info("같은 이름 계열의 다른 등급이 통계에 없어 단일 단계로 계획합니다.")
    st.markdown("#### 2) 학습 계획 만들기")
    p1, p2, p3 = st.columns(3)
    months = p1.slider("준비 기간(개월)", 1, 12, 4)
    hours = p2.slider("주당 학습 시간", 3, 30, 10)
    start = p3.date_input("시작일", dt.date.today())
    if has_practical(m, target):
        stages = [("출제기준·응시자격 확인", .07, "Q-Net에서 시험 과목·응시 자격·접수/시험 일정 확인, 교재·기출 준비"),
                  ("필기 학습", .43, "기본 개념 → 기출문제 반복. 과목 범위는 출제기준 기준으로"),
                  ("필기 접수·응시", .07, "시험 일정에 맞춰 접수 후 모의 응시, 결과 확인"),
                  ("실기 준비", .33, "필기 합격 후 실기 출제기준에 맞춰 실습·기출 풀이"),
                  ("실기 접수·응시", .10, "접수·응시 후 최종 합격 확인")]
    else:
        stages = [("출제기준·응시자격 확인", .08, "Q-Net에서 시험 과목·응시 자격·접수/시험 일정 확인, 교재·기출 준비"),
                  ("필기 학습", .65, "기본 개념 → 기출문제 반복. 과목 범위는 출제기준 기준으로"),
                  ("접수·응시", .12, "시험 일정에 맞춰 접수 후 응시"),
                  ("오답 복습·재응시 대비", .15, "틀린 문제 복습, 불합격 시 다음 회차 대비")]
    total_days = months * 30
    rows, cur = [], start
    for name, w, todo in stages:
        days = max(1, round(total_days * w)); end = cur + dt.timedelta(days=days - 1)
        rows.append({"단계": name, "기간": f"{cur:%m/%d} ~ {end:%m/%d}", "주차": round(days / 7, 1),
                     "예상 학습시간(h)": round(days / 7 * hours), "할 일": todo})
        cur = end + dt.timedelta(days=1)
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    r0 = m[m["종목"] == target].iloc[0]
    if pd.notna(r0["취득소요일"]):
        st.caption(f"참고: 응시자 평균 취득 소요 {r0['취득소요일']:,.0f}일(약 {r0['취득소요일']/30:.0f}개월, 재응시 포함).")
    st.caption("단계 비율은 일반적인 시험 준비 흐름에 맞춘 가정이며, 시험 일정은 [Q-Net](" + QNET + ")의 공식 일정을 따르세요.")
    if st.button("이 자격증을 '준비 중'으로 담기"):
        ss.my[target] = "준비 중"; st.success("내 자격증에 담았어요.")

# ───────── 4. 직무·부족 자격 분석 ─────────
with tab_job:
    owned_my = [n for n, s in ss.my.items() if s == "취득 완료"]
    jf = st.selectbox("희망 직무분야", fields, index=fields.index(jobs[0]) if jobs else 0)
    extra = st.multiselect("이미 가진 자격증 (내 자격증의 '취득 완료'는 자동 반영)", sorted(m["종목"]))
    owned = sorted(set(owned_my) | set(extra))
    d, cov, gaps, nxt = coverage(m, jf, owned)
    k1, k2 = st.columns(2)
    k1.metric(f"'{jf}' 주요 자격 {len(d)}개 중 보유", f"{int(d['보유'].sum())}개", f"{cov:.0f}%")
    k2.metric("보유 자격증", f"{len(owned)}개")
    t = d[["종목", "등급", "필기응시_2025", "통과확률", "보유"]].copy()
    t["보유"] = t["보유"].map({True: "✅", False: "—"})
    st.dataframe(t.rename(columns={"필기응시_2025": "2025 응시자", "통과확률": "통과확률(%)"}), hide_index=True)
    st.markdown("**부족한 부분 → 보완 추천**")
    if nxt: st.write("• 보유 자격의 다음 단계: " + ", ".join(nxt))
    if len(gaps): st.write("• 이 분야 주요 자격 중 아직 없는 것(통과확률 높은 순): " + ", ".join(gaps["종목"].head(5)))
    if not nxt and not len(gaps): st.success("이 분야 주요 자격을 모두 보유하고 있어요.")
    st.caption("'역량'은 공단 자격 체계(직무분야·등급·응시자 수) 기준의 대리 지표입니다. 직무별 세부 요구 역량(NCS 등)은 반영하지 않았어요.")

# ───────── 5. 내 자격증 ─────────
with tab_my:
    st.caption("⚠️ 이 목록은 브라우저를 닫거나 새로고침하면 사라져요. 아래 '내보내기'로 저장해 두고 '불러오기'로 복원하세요.")
    my = ss.my
    n_by = {s: sum(1 for v in my.values() if v == s) for s in STATUS}
    k = st.columns(3)
    for i, s in enumerate(STATUS): k[i].metric(f"{ICON[s]} {s}", n_by[s])
    total = len(my)
    st.progress(n_by["취득 완료"] / total if total else 0.0,
                text=f"취득 완료 {n_by['취득 완료']} / 담은 자격증 {total}")
    if not my:
        st.info("아직 담은 자격증이 없어요. 추천·로드맵 탭에서 담아 보세요.")
    for n, s in list(my.items()):
        a, b, c = st.columns([4, 3, 1])
        a.write(f"**{n}**")
        my[n] = b.selectbox("상태", STATUS, index=STATUS.index(s), key=f"st_{n}", label_visibility="collapsed")
        if c.button("삭제", key=f"del_{n}"):
            del my[n]; st.rerun()
    if my:
        mm = m[m["종목"].isin(my)]
        if not mm.empty:
            st.markdown("**분야별 분포**")
            st.bar_chart(mm["분야"].value_counts())
    x1, x2 = st.columns(2)
    x1.download_button("내보내기 (JSON)", json.dumps(my, ensure_ascii=False, indent=1), "my_certs.json")
    up = x2.file_uploader("불러오기 (JSON)", type="json")
    if up is not None:
        try:
            data = json.load(up)
            ok = {k: v for k, v in data.items() if v in STATUS}
            my.update(ok); st.success(f"{len(ok)}개를 불러왔어요.")
        except Exception:
            st.error("파일을 읽지 못했어요. 이 앱에서 내보낸 JSON인지 확인해 주세요.")

st.info("한계: 합격률은 난이도의 대리 지표일 뿐이며(응시자 구성 차이), '적합도'는 직무분야와 전공의 "
        "직접 만든 매핑에 기반한 추정입니다. 실제 취업·연봉 성과 데이터는 반영하지 않았습니다. "
        "응시 자격·시험 과목·시험 일정은 Q-Net 공식 안내를 확인하세요.")
