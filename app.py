import streamlit as st
import os
from typing import TypedDict, Annotated
import operator
from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import BaseMessage, HumanMessage

# --- Page Config ---
st.set_page_config(
    page_title="AI Investment Research",
    page_icon="📈",
    layout="wide"
)

# --- API Key ---
GOOGLE_API_KEY = st.secrets.get("GOOGLE_API_KEY", os.getenv("GOOGLE_API_KEY", ""))

# --- LangGraph Agent ---
class SimpleState(TypedDict):
    messages: Annotated[list[BaseMessage], operator.add]
    ticker: str
    analysis: str

def analysis_agent(state: SimpleState) -> SimpleState:
    ticker = state["ticker"]
    llm = ChatGoogleGenerativeAI(
        model="gemini-2.0-flash-exp",
        google_api_key=GOOGLE_API_KEY,
        temperature=0
    )
    prompt = f"""คุณเป็นนักวิเคราะห์หุ้นไทยระดับ Senior FA วิเคราะห์หุ้น {ticker} โดยละเอียด:

1. **ธุรกิจหลัก** — บริษัททำอะไร รายได้หลักมาจากไหน
2. **จุดแข็ง** — ข้อได้เปรียบเชิงการแข่งขัน 3 ข้อ
3. **ความเสี่ยงหลัก** — ปัจจัยเสี่ยงที่ต้องระวัง 2 ข้อ
4. **Valuation เบื้องต้น** — ราคาแพง/ถูก/เหมาะสมเมื่อเทียบกลุ่มอุตสาหกรรม
5. **คำแนะนำ** — ซื้อ / ถือ / ขาย พร้อมเหตุผลสั้นๆ

ตอบเป็นภาษาไทย กระชับ ชัดเจน ไม่เกิน 250 คำ"""

    response = llm.invoke([HumanMessage(content=prompt)])
    return {
        **state,
        "analysis": response.content,
        "messages": []
    }

@st.cache_resource
def create_graph():
    workflow = StateGraph(SimpleState)
    workflow.add_node("analyzer", analysis_agent)
    workflow.set_entry_point("analyzer")
    workflow.add_edge("analyzer", END)
    return workflow.compile()

# --- Popular SET50 Stocks ---
SET50_STOCKS = [
    "PTT", "PTTEP", "ADVANC", "KBANK", "BBL", "SCB", "AOT",
    "CPALL", "SCC", "DELTA", "BDMS", "BH", "CPN", "GULF",
    "INTUCH", "IVL", "MINT", "TOP", "TRUE", "WHA"
]

# --- UI ---
st.title("📈 AI Investment Research Agent")
st.caption("วิเคราะห์หุ้นไทยด้วย LangGraph + Google Gemini AI")

if not GOOGLE_API_KEY:
    st.error("⚠️ ยังไม่ได้ตั้งค่า GOOGLE_API_KEY — กรุณาเพิ่มใน Streamlit Secrets")
    st.code('GOOGLE_API_KEY = "your_google_api_key"', language="toml")
    st.stop()

col1, col2 = st.columns([3, 1])

with col1:
    ticker_input = st.text_input(
        "🔍 ใส่รหัสหุ้น (Ticker)",
        placeholder="เช่น PTT, KBANK, AOT, ADVANC",
        help="รองรับหุ้นในตลาดหลักทรัพย์ไทย"
    ).upper().strip()

with col2:
    st.write("")
    st.write("")
    analyze_btn = st.button("🤖 วิเคราะห์", type="primary", use_container_width=True)

# --- Quick Select ---
st.write("**หุ้นยอดนิยม SET50:**")
cols = st.columns(10)
for i, stock in enumerate(SET50_STOCKS):
    if cols[i % 10].button(stock, key=f"btn_{stock}", use_container_width=True):
        ticker_input = stock
        analyze_btn = True

st.divider()

# --- Analysis ---
if analyze_btn and ticker_input:
    with st.spinner(f"🔄 กำลังวิเคราะห์ {ticker_input} ด้วย Gemini AI..."):
        try:
            graph = create_graph()
            result = graph.invoke({
                "ticker": ticker_input,
                "messages": [],
                "analysis": ""
            })

            st.subheader(f"📊 ผลการวิเคราะห์: {ticker_input}")

            # Parse and display
            analysis_text = result["analysis"]
            st.markdown(analysis_text)

            # Download button
            st.download_button(
                label="📥 Download รายงาน (.txt)",
                data=f"การวิเคราะห์หุ้น {ticker_input}\n{'='*50}\n\n{analysis_text}",
                file_name=f"analysis_{ticker_input}.txt",
                mime="text/plain"
            )

        except Exception as e:
            st.error(f"❌ เกิดข้อผิดพลาด: {e}")

elif analyze_btn and not ticker_input:
    st.warning("กรุณาใส่รหัสหุ้นก่อนครับ")

# --- Sidebar ---
with st.sidebar:
    st.header("ℹ️ เกี่ยวกับ App")
    st.markdown("""
    **AI Investment Research Agent**

    ใช้ LangGraph + Google Gemini วิเคราะห์หุ้นไทยอัตโนมัติ

    **ครอบคลุม:**
    - ธุรกิจหลัก & รายได้
    - จุดแข็งเชิงการแข่งขัน
    - ความเสี่ยงหลัก
    - Valuation เบื้องต้น
    - คำแนะนำ ซื้อ/ถือ/ขาย
    """)
    st.divider()
    st.caption("⚠️ ข้อมูลเพื่อการศึกษาเท่านั้น ไม่ใช่คำแนะนำการลงทุน")
    st.caption("Model: Google Gemini 2.0 Flash")
    st.caption("Framework: LangGraph")
