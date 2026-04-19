import streamlit as st
from streamlit_gsheets import GSheetsConnection
import pandas as pd
from docx import Document
from datetime import time, datetime

# --- 페이지 설정 ---
st.set_page_config(page_title="시간제 정산 시스템", layout="wide")
st.title("🍻 " + "시간제 술자리 정산 시스템")

# --- 구글 시트 주소 설정 (본인의 시트 주소로 꼭 확인하세요) ---
SHEET_URL = "https://docs.google.com/spreadsheets/d/1KbFnXr_sJMc0NmQgkseEGocZUV4ZeF5eqUdxwLyouLE/edit?gid=0#gid=0"

# --- 구글 시트 연결 ---
conn = st.connection("gsheets", type=GSheetsConnection)

def get_names_from_word(file):
    doc = Document(file)
    return [p.text.strip() for p in doc.paragraphs if p.text.strip()]

# --- 사이드바: 관리자 설정 ---
with st.sidebar:
    st.header("⚙️ 관리자 설정")
    pw = st.text_input("비밀번호", type="password")
    
    if pw == "1234":
        uploaded_file = st.file_uploader("명단(Word) 업로드", type="docx")
        total_bill = st.number_input("💰 술자리 총 금액(원)", min_value=0, value=100000, step=1000)
        
        # 날짜 입력 기능 추가
        event_date = st.date_input("📅 술자리 날짜", datetime.now())
        
        start_t = st.time_input("기본 시작 시간", time(19, 0))
        end_t = st.time_input("기본 종료 시간", time(23, 0))
        
        if st.button("새 정산 시작 (데이터 초기화)"):
            if uploaded_file:
                names = get_names_from_word(uploaded_file)
                new_df = pd.DataFrame({
                    "날짜": [event_date.strftime("%Y-%m-%d")] * len(names),
                    "이름": names,
                    "입장": [start_t.strftime("%H:%M")] * len(names),
                    "퇴장": [end_t.strftime("%H:%M")] * len(names),
                    "체류분": [0] * len(names),
                    "낼금액": [0] * len(names)
                })
                conn.update(spreadsheet=SHEET_URL, worksheet="Settlement", data=new_df)
                st.success(f"{event_date.strftime('%m월 %d일')} 정산 데이터가 세팅되었습니다!")

# --- 메인 화면 ---
try:
    df = conn.read(spreadsheet=SHEET_URL, worksheet="Settlement")
    
    st.subheader("⏱️ 본인의 입장/퇴장 시간을 수정해주세요")
    
    # 웹상에서 수정 가능한 테이블
    edited_df = st.data_editor(
        df,
        column_config={
            "날짜": st.column_config.TextColumn("날짜", disabled=True),
            "이름": st.column_config.TextColumn("이름", disabled=True),
            "입장": st.column_config.TextColumn("입장 (HH:MM)"),
            "퇴장": st.column_config.TextColumn("퇴장 (HH:MM)"),
            "체류분": None, 
            "낼금액": None
        },
        use_container_width=True,
        key="editor"
    )

    # 계산 로직
    def to_min(t_str):
        try:
            h, m = map(int, str(t_str).split(':'))
            return h * 60 + m
        except: return 0

    edited_df['체류분'] = edited_df.apply(lambda row: max(0, to_min(row['퇴장']) - to_min(row['입장'])), axis=1)
    total_minutes = edited_df['체류분'].sum()
    
    if total_minutes > 0:
        price_per_min = total_bill / total_minutes
        edited_df['낼금액'] = (edited_df['체류분'] * price_per_min).round(-1).astype(int)
    else:
        edited_df['낼금액'] = 0

    st.divider()
    st.subheader("💰 최종 정산 결과")
    
    # 상단 요약 바
    c1, c2, c3 = st.columns(3)
    # 데이터프레임에서 날짜 하나 가져오기
    current_date_str = edited_df['날짜'].iloc[0] if not edited_df.empty else "-"
    c1.metric("일시", current_date_str)
    c2.metric("총 술값", f"{total_bill:,}원")
    c3.metric("총 체류 시간", f"{total_minutes}분")

    # 결과 테이블 (날짜 포함)
    result_display = edited_df[['날짜', '이름', '체류분', '낼금액']].copy()
    result_display.columns = ['날짜', '이름', '체류 시간 (분)', '정산 금액 (원)']
    st.dataframe(result_display.sort_values('정산 금액 (원)', ascending=False), use_container_width=True)

    if st.button("수정사항 및 계산결과 저장하기"):
        conn.update(spreadsheet=SHEET_URL, worksheet="Settlement", data=edited_df)
        st.toast("구글 시트에 날짜와 정산 결과가 저장되었습니다!")

except Exception as e:
    st.warning("관리자 설정에서 명단 워드 파일을 먼저 업로드해주세요.")