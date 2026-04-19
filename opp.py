import streamlit as st
from streamlit_gsheets import GSheetsConnection
import pandas as pd
from docx import Document
from datetime import datetime, time

# --- 페이지 설정 ---
st.set_page_config(page_title="합리적인 정산 시스템", layout="wide")
st.title("🍻 " + "시간제 술자리 정산 시스템")

# --- 구글 시트 연결 (DB 역할) ---
conn = st.connection("gsheets", type=GSheetsConnection)

# --- 함수: 워드 파일에서 명단 읽기 ---
def get_names_from_word(file):
    doc = Document(file)
    names = []
    for para in doc.paragraphs:
        name = para.text.strip()
        if name: names.append(name)
    return names

# --- 사이드바: 관리자 설정 (호스트용) ---
with st.sidebar:
    st.header("⚙️ 관리자 설정")
    admin_password = st.text_input("관리자 비번", type="password")
    
    if admin_password == "1234": # 실제 사용 시 비번 변경 권장
        st.success("인증되었습니다.")
        uploaded_file = st.file_uploader("명단 워드파일 업로드", type="docx")
        total_bill = st.number_input("총 술값(원)", min_value=0, step=1000, value=100000)
        default_start = st.time_input("기본 시작 시간", time(19, 0))
        default_end = st.time_input("기본 종료 시간", time(23, 0))
        
        if st.button("새 정산 시작 (데이터 초기화)"):
            if uploaded_file:
                names = get_names_from_word(uploaded_file)
                new_df = pd.DataFrame({
                    "이름": names,
                    "입장시간": [default_start.strftime("%H:%M")] * len(names),
                    "퇴장시간": [default_end.strftime("%H:%M")] * len(names)
                })
                conn.update(worksheet="Settlement", data=new_df)
                st.success("새로운 명단으로 세팅되었습니다!")

# --- 메인 화면: 참가자 입력 섹션 ---
st.subheader("⏱️ 본인의 입장/퇴장 시간을 확인해주세요")
st.info("아래 표에서 본인의 시간 부분을 클릭하여 수정한 뒤, 바깥쪽을 클릭하면 자동 저장됩니다.")

# 데이터 불러오기
try:
    existing_data = conn.read(worksheet="Settlement")
    
    # 참가자가 직접 수정 가능한 테이블
    edited_df = st.data_editor(
        existing_data,
        column_config={
            "입장시간": st.column_config.TextColumn("입장 (HH:MM)"),
            "퇴장시간": st.column_config.TextColumn("퇴장 (HH:MM)"),
        },
        disabled=["이름"], # 이름은 수정 불가
        use_container_width=True,
        key="data_editor"
    )

    # 데이터 변경 시 구글 시트 업데이트
    if st.button("입력 완료 (저장)"):
        conn.update(worksheet="Settlement", data=edited_df)
        st.toast("저장되었습니다!")

    # --- 계산 로직 ---
    def calc_min(t_str):
        h, m = map(int, t_str.split(':'))
        return h * 60 + m

    durations = []
    for _, row in edited_df.iterrows():
        try:
            d = calc_min(row['퇴장시간']) - calc_min(row['입장시간'])
            durations.append(max(0, d))
        except:
            durations.append(0)

    edited_df['체류분'] = durations
    total_min = sum(durations)
    
    if total_min > 0:
        price_per_min = total_bill / total_min
        edited_df['낼 금액'] = (edited_df['체류분'] * price_per_min).round(-1).astype(int)
    else:
        edited_df['낼 금액'] = 0

    # --- 최종 정산 결과 ---
    st.divider()
    st.subheader("💰 실시간 정산 결과")
    
    col1, col2 = st.columns(2)
    with col1:
        st.metric("총 금액", f"{total_bill:,}원")
    with col2:
        st.metric("총 체류 시간", f"{total_min}분")

    st.dataframe(
        edited_df[['이름', '체류분', '낼 금액']].sort_values('낼 금액', ascending=False),
        use_container_width=True
    )

except Exception as e:
    st.warning("먼저 사이드바에서 관리자 설정을 통해 명단을 업로드해주세요.")