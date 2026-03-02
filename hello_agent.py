from typing import TypedDict, Annotated
import operator
from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import BaseMessage, HumanMessage
from config import GOOGLE_API_KEY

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
    
    prompt = f"""คุณเป็นนักวิเคราะห์หุ้นไทย วิเคราะห์หุ้น {ticker} แบบสั้นๆ:
    1. ธุรกิจหลักคืออะไร
    2. จุดแข็ง 2 ข้อ
    3. ความเห็นเบื้องต้น (แนะนำซื้อ/ถือ/ขาย)
    
    ตอบเป็นภาษาไทย ไม่เกิน 100 คำ"""
    
    response = llm.invoke([HumanMessage(content=prompt)])
    
    return {
        **state,
        "analysis": response.content,
        "messages": [BaseMessage(content=f"Analyzed {ticker}", type="ai")]
    }

def create_simple_graph():
    workflow = StateGraph(SimpleState)
    workflow.add_node("analyzer", analysis_agent)
    workflow.set_entry_point("analyzer")
    workflow.add_edge("analyzer", END)
    app = workflow.compile()
    return app

if __name__ == "__main__":
    print("Hello World - LangGraph Investment Agent (Google Gemini)")
    print("="*60)
    
    graph = create_simple_graph()
    
    ticker = input("ใส่รหัสหุ้น (เช่น PTT, KBANK, AOT): ").upper()
    
    initial_state = {
        "ticker": ticker,
        "messages": [],
        "analysis": ""
    }
    
    print(f"\nกำลังวิเคราะห์ {ticker}...\n")
    
    result = graph.invoke(initial_state)
    
    print("="*60)
    print(f"การวิเคราะห์ {ticker}\n")
    print(result["analysis"])
    print("="*60)

