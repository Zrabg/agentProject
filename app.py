"""
app.py
--------------------------------------
رابط کاربری Streamlit برای Agent (نسخه ساده - بدون حافظه بین پیام‌ها)
اجرا:
    streamlit run app.py
--------------------------------------
"""

import os
from dotenv import load_dotenv
import streamlit as st

load_dotenv()

from agent import build_agent_executor

if not os.getenv("GAPGPT_API_KEY"):
    st.error("GAPGPT_API_KEY در فایل .env پیدا نشد.")
    st.stop()

st.set_page_config(page_title="AI Telecom Operator", page_icon="📞", layout="wide")

st.markdown("<style>.stApp{direction:rtl;text-align:right;}</style>", unsafe_allow_html=True)

st.title("📞 اپراتور هوشمند")
st.caption("LangChain Agent + GapGPT (OpenAI-compatible) + FastAPI Mock")


@st.cache_resource
def load_agent():
    return build_agent_executor()


agent = load_agent()

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "سلام! من اپراتور هوشمند هستم. سوال خود را بپرسید."}
    ]

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("پیام خود را بنویسید..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("در حال بررسی..."):
            try:
                # هر سوال کاملا مستقل پردازش می‌شود (بدون حافظه از سوالات قبلی)
                result = agent.invoke({"input": prompt})
                answer = result["output"]
            except Exception as e:
                answer = f"❌ خطا: {e}"
        st.markdown(answer)

    st.session_state.messages.append({"role": "assistant", "content": answer})

with st.sidebar:
    st.header("وضعیت سیستم")
    st.success("GapGPT API ✔")
    st.info("LangChain Agent ✔")
    st.info("FastAPI Mock API: http://localhost:8000")
    if st.button("پاک کردن گفتگو"):
        st.session_state.messages = [{"role": "assistant", "content": "گفتگو پاک شد."}]
        st.rerun()