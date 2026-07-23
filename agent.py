"""
agent.py
------------------------------------------------------
Agent مبتنی بر LangChain که جایگزین اپراتور انسانی می‌شود.
هر Tool فقط وظیفه فراخوانی یک API و برگرداندن نتیجه را دارد.
LLM تشخیص می‌دهد کدام Tool(ها) را با چه ترتیبی صدا بزند.

نسخه ساده‌شده: بدون حافظه بین پیام‌ها (بدون thread_id/checkpointer).
هر سوال کاملا مستقل پردازش می‌شود؛ اگر یک سوال به چند Tool پشت‌سرهم
نیاز داشته باشد (مثلا اول پیدا کردن مشتری، بعد اجرای عملیات روی او)،
Agent همان‌جا و در همان یک اجرا این زنجیره را انجام می‌دهد.

سازگار با: langchain>=1.0 (langchain.agents.create_agent)

اجرا:
    python agent.py
------------------------------------------------------
"""

import os
import requests
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langchain_core.tools import tool

load_dotenv()

GAPGPT_API_KEY = os.environ.get("GAPGPT_API_KEY")
GAPGPT_BASE_URL = os.environ.get("GAPGPT_BASE_URL", "https://api.gapgpt.app/v1")
MODEL_NAME = os.environ.get("MODEL_NAME", "gpt-4o-mini")

BASE_URL = "http://localhost:8000"


# ==========================================================
# ابزار کمکی داخلی برای صدا زدن API (فقط برای کاهش تکرار کد)
# ==========================================================
def _get(path, params=None):
    r = requests.get(f"{BASE_URL}{path}", params=params or {})
    return r.json() if r.status_code == 200 else f"خطا {r.status_code}: {r.text}"

def _post(path, body=None):
    r = requests.post(f"{BASE_URL}{path}", json=body or {})
    return r.json() if r.status_code == 200 else f"خطا {r.status_code}: {r.text}"

def _put(path, body=None):
    r = requests.put(f"{BASE_URL}{path}", json=body or {})
    return r.json() if r.status_code == 200 else f"خطا {r.status_code}: {r.text}"


# ==========================================================
# 1) CUSTOMER / ACCOUNT
# ==========================================================
@tool
def search_customer(phone: str) -> str:
    """جستجوی مشتری با شماره موبایل. خروجی: customer_id و نام مشتری."""
    return str(_post("/customers/search", {"phone": phone}))

@tool
def get_customer_info(customer_id: str) -> str:
    """اطلاعات کامل مشتری (سیم، قفل پین، آدرس و ...) بر اساس customer_id."""
    return str(_get(f"/customers/{customer_id}"))

@tool
def get_balance(customer_id: str) -> str:
    """موجودی حساب/اعتبار مشتری بر اساس customer_id."""
    return str(_get(f"/customers/{customer_id}/balance"))

@tool
def get_subscription(customer_id: str) -> str:
    """نوع اشتراک (اعتباری/دائمی) و وضعیت خط مشتری بر اساس customer_id."""
    return str(_get(f"/customers/{customer_id}/subscription"))

@tool
def block_line(customer_id: str) -> str:
    """مسدود کردن موقت خط مشتری (مثلا در صورت مفقودی یا سرقت گوشی)."""
    return str(_post(f"/customers/{customer_id}/block"))

@tool
def unblock_line(customer_id: str) -> str:
    """رفع مسدودیت و فعال‌سازی مجدد خط مشتری."""
    return str(_post(f"/customers/{customer_id}/unblock"))

@tool
def update_address(customer_id: str, address: str) -> str:
    """به‌روزرسانی آدرس ثبت‌شده مشتری."""
    return str(_put(f"/customers/{customer_id}/address", {"address": address}))


# ==========================================================
# 2) SIM
# ==========================================================
@tool
def recover_sim_pin(customer_id: str) -> str:
    """بازیابی/ریست پین کد سیم‌کارت مشتری."""
    return str(_post("/sim/pin/recover", {"customer_id": customer_id}))

@tool
def recover_puk(customer_id: str) -> str:
    """دریافت کد PUK سیم‌کارت مشتری (وقتی پین چند بار اشتباه زده شده)."""
    return str(_post("/sim/puk/recover", {"customer_id": customer_id}))

@tool
def replace_sim(customer_id: str, reason: str) -> str:
    """ثبت درخواست تعویض سیم‌کارت. reason یکی از: lost, damaged, stolen."""
    return str(_post("/sim/replace", {"customer_id": customer_id, "reason": reason}))

@tool
def sim_status(serial: str) -> str:
    """وضعیت فعال‌سازی سیم‌کارت بر اساس شماره سریال سیم‌کارت."""
    return str(_get(f"/sim/{serial}/status"))

@tool
def esim_qr(customer_id: str) -> str:
    """دریافت کد QR برای فعال‌سازی eSIM مشتری."""
    return str(_post("/sim/esim/qr", {"customer_id": customer_id}))


# ==========================================================
# 3) BILLING
# ==========================================================
@tool
def get_invoices(customer_id: str, from_date: str = "", to_date: str = "") -> str:
    """لیست فاکتورهای مشتری. from_date/to_date اختیاری، فرمت YYYY-MM-DD."""
    params = {}
    if from_date: params["from_date"] = from_date
    if to_date: params["to_date"] = to_date
    return str(_get(f"/invoices/{customer_id}", params))

@tool
def pay_invoice(invoice_id: str, amount: int) -> str:
    """پرداخت یک فاکتور مشخص بر اساس invoice_id و مبلغ."""
    return str(_post(f"/invoices/{invoice_id}/pay", {"amount": amount}))

@tool
def get_payments(customer_id: str) -> str:
    """تاریخچه پرداخت‌های مشتری."""
    return str(_get(f"/customers/{customer_id}/payments"))

@tool
def dispute_invoice(invoice_id: str, customer_id: str, subject: str, description: str) -> str:
    """ثبت اعتراض مشتری به مبلغ یک فاکتور."""
    return str(_post(f"/invoices/{invoice_id}/dispute",
                      {"customer_id": customer_id, "subject": subject, "description": description}))

@tool
def invoice_copy(invoice_id: str) -> str:
    """دریافت رونوشت/کپی یک فاکتور."""
    return str(_get(f"/invoices/{invoice_id}/copy"))


# ==========================================================
# 4) PACKAGES / BUNDLES
# ==========================================================
@tool
def list_available_packages() -> str:
    """لیست بسته‌های قابل خرید (اینترنت، مکالمه، پیامک)."""
    return str(_get("/packages/available"))

@tool
def activate_package(customer_id: str, package_id: str) -> str:
    """فعال‌سازی یک بسته برای مشتری. package_id را از list_available_packages بگیر."""
    return str(_post("/packages/activate", {"customer_id": customer_id, "package_id": package_id}))

@tool
def deactivate_package(customer_id: str, package_id: str) -> str:
    """غیرفعال‌سازی یک بسته فعال مشتری."""
    return str(_post("/packages/deactivate", {"customer_id": customer_id, "package_id": package_id}))

@tool
def active_packages(customer_id: str) -> str:
    """لیست بسته‌های فعال فعلی مشتری."""
    return str(_get(f"/customers/{customer_id}/packages/active"))

@tool
def package_usage(customer_id: str) -> str:
    """گزارش میزان مصرف بسته‌های فعال مشتری (باقیمانده گیگ/دقیقه)."""
    return str(_get(f"/customers/{customer_id}/packages/usage"))


# ==========================================================
# 5) ROAMING
# ==========================================================
@tool
def activate_roaming(customer_id: str) -> str:
    """فعال‌سازی رومینگ بین‌الملل برای مشتری."""
    return str(_post("/roaming/activate", {"customer_id": customer_id}))

@tool
def roaming_status(customer_id: str) -> str:
    """وضعیت فعال بودن رومینگ مشتری."""
    return str(_get(f"/customers/{customer_id}/roaming/status"))

@tool
def roaming_charges(customer_id: str) -> str:
    """هزینه‌های رومینگ مشتری."""
    return str(_get(f"/customers/{customer_id}/roaming/charges"))


# ==========================================================
# 6) NETWORK / TECHNICAL
# ==========================================================
@tool
def network_status(city: str = "") -> str:
    """وضعیت کلی شبکه در یک شهر (نام شهر به انگلیسی مثل tehran, isfahan, mashhad, shiraz)
    یا اگر شهر داده نشود وضعیت همه شهرها."""
    return str(_get("/network/status", {"city": city} if city else {}))

@tool
def report_network_issue(customer_id: str, city: str, description: str) -> str:
    """ثبت گزارش قطعی یا اختلال شبکه برای یک شهر مشخص."""
    return str(_post("/network/issues/report",
                      {"customer_id": customer_id, "city": city, "description": description}))

@tool
def network_coverage(city: str) -> str:
    """بررسی سطح پوشش آنتن‌دهی (2G/3G/4G/4.5G) یک شهر (نام انگلیسی شهر)."""
    return str(_get("/network/coverage", {"city": city}))


# ==========================================================
# 7) VALUE ADDED SERVICES
# ==========================================================
@tool
def activate_caller_id(customer_id: str) -> str:
    """فعال‌سازی سرویس نمایش شماره تماس‌گیرنده (کالر آیدی)."""
    return str(_post("/vas/caller-id/activate", {"customer_id": customer_id}))

@tool
def deactivate_voicemail(customer_id: str) -> str:
    """غیرفعال‌سازی سرویس صندوق صوتی مشتری."""
    return str(_post("/vas/voicemail/deactivate", {"customer_id": customer_id}))

@tool
def credit_transfer(from_customer_id: str, to_phone: str, amount: int) -> str:
    """انتقال اعتبار از یک مشتری به یک شماره موبایل دیگر."""
    return str(_post("/credit/transfer",
                      {"from_customer_id": from_customer_id, "to_phone": to_phone, "amount": amount}))


# ==========================================================
# 8) SALES / REPORTS
# ==========================================================
@tool
def get_products_sold(from_date: str = "", to_date: str = "") -> str:
    """لیست محصولات فروخته‌شده بین دو تاریخ (YYYY-MM-DD)، هر دو پارامتر اختیاری."""
    params = {}
    if from_date: params["from_date"] = from_date
    if to_date: params["to_date"] = to_date
    return str(_get("/products/sold", params))

@tool
def top_selling_products(limit: int = 3) -> str:
    """پرفروش‌ترین محصولات (پیش‌فرض ۳ مورد)."""
    return str(_get("/products/top-selling", {"limit": limit}))

@tool
def report_complaint(customer_id: str, subject: str, description: str) -> str:
    """ثبت شکایت مشتری."""
    return str(_post("/complaints/report",
                      {"customer_id": customer_id, "subject": subject, "description": description}))


TOOLS = [
    search_customer, get_customer_info, get_balance, get_subscription, block_line, unblock_line, update_address,
    recover_sim_pin, recover_puk, replace_sim, sim_status, esim_qr,
    get_invoices, pay_invoice, get_payments, dispute_invoice, invoice_copy,
    list_available_packages, activate_package, deactivate_package, active_packages, package_usage,
    activate_roaming, roaming_status, roaming_charges,
    network_status, report_network_issue, network_coverage,
    activate_caller_id, deactivate_voicemail, credit_transfer,
    get_products_sold, top_selling_products, report_complaint,
]


SYSTEM_PROMPT = (
    "شما یک اپراتور پشتیبانی هوشمند یک شرکت مخابراتی هستید. "
    "درخواست مشتری را بخوانید، Tool(های) مناسب را انتخاب کنید، پارامترهای لازم "
    "(شماره موبایل، customer_id، تاریخ، شهر و ...) را از متن استخراج کنید و آن‌ها را "
    "به ترتیب صحیح اجرا کنید. اگر برای اجرای یک عملیات ابتدا نیاز به customer_id دارید "
    "و کاربر فقط شماره موبایل داده، اول از search_customer برای پیدا کردن customer_id "
    "استفاده کنید و سپس Tool اصلی را با آن customer_id صدا بزنید. "
    "در پایان فقط یک پاسخ نهایی، ساده، فارسی و قابل فهم برای مشتری بنویسید؛ "
    "جزئیات فنی مثل نام Tool یا ساختار JSON را در پاسخ نهایی نیاورید."
)


def build_agent_executor():
    llm = ChatOpenAI(
        model=MODEL_NAME,
        temperature=0,
        api_key=GAPGPT_API_KEY,
        base_url=GAPGPT_BASE_URL,
    )
    agent = create_agent(model=llm, tools=TOOLS, system_prompt=SYSTEM_PROMPT)
    return AgentRunner(agent)


class AgentRunner:
    """رابط ساده invoke({"input": ...}) -> {"output": ...} بدون حافظه بین پیام‌ها."""

    def __init__(self, agent):
        self.agent = agent

    def invoke(self, payload: dict) -> dict:
        user_text = payload["input"]
        result = self.agent.invoke({"messages": [{"role": "user", "content": user_text}]})
        final_message = result["messages"][-1]
        output_text = getattr(final_message, "content", str(final_message))
        return {"output": output_text}


if __name__ == "__main__":
    if not GAPGPT_API_KEY:
        print("لطفا ابتدا GAPGPT_API_KEY را در فایل .env ست کنید.")
        exit(1)

    executor = build_agent_executor()
    print("Agent آماده است. برای خروج 'exit' را تایپ کنید.\n")

    while True:
        user_input = input("مشتری: ")
        if user_input.strip().lower() in ("exit", "quit"):
            break
        result = executor.invoke({"input": user_input})
        print("\nAgent:", result["output"], "\n")