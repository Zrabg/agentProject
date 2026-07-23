"""
mock_api.py
------------------------------------------------------
API شبیه‌سازی‌شده سامانه اپراتور تلفن همراه.
پوشش‌دهنده دسته‌های اصلی عملیات یک اپراتور واقعی:
حساب مشتری، سیم‌کارت، صورت‌حساب، بسته‌ها، رومینگ، شبکه/فنی،
خدمات ارزش‌افزوده و گزارش فروش.

مستندات خودکار OpenAPI/Swagger:
    http://localhost:8000/docs
    http://localhost:8000/openapi.json

اجرا:
    uvicorn mock_api:app --reload --port 8000
------------------------------------------------------
"""

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
import random

app = FastAPI(
    title="Telecom Operator API (Mock)",
    description="مجموعه API های شبیه‌سازی‌شده برای جایگزینی عملیات دستی اپراتورهای انسانی",
    version="2.0.0",
)

# ==========================================================
# دیتابیس ساختگی در حافظه
# ==========================================================
CUSTOMERS_DB = {
    "09121234567": {
        "customer_id": "C1001", "name": "علی رضایی", "sim_serial": "8998111234567890123",
        "sim_status": "active", "pin_locked": True, "balance": 25000,
        "subscription_type": "postpaid", "status": "active", "address": "تهران، خیابان ولیعصر",
    },
    "09351112233": {
        "customer_id": "C1002", "name": "سارا محمدی", "sim_serial": "8998111234567890456",
        "sim_status": "active", "pin_locked": False, "balance": 130000,
        "subscription_type": "prepaid", "status": "active", "address": "اصفهان، خیابان چهارباغ",
    },
    "09901234599": {
        "customer_id": "C1003", "name": "محمد کریمی", "sim_serial": "8998111234567890789",
        "sim_status": "suspended", "pin_locked": False, "balance": 0,
        "subscription_type": "postpaid", "status": "suspended", "address": "مشهد، بلوار وکیل‌آباد",
    },
    "09171239876": {
        "customer_id": "C1004", "name": "نگار احمدی", "sim_serial": "8998111234567891012",
        "sim_status": "active", "pin_locked": True, "balance": 8000,
        "subscription_type": "prepaid", "status": "active", "address": "شیراز، خیابان زند",
    },
}
CUSTOMERS_BY_ID = {v["customer_id"]: {**v, "phone": k} for k, v in CUSTOMERS_DB.items()}

INVOICES_DB = {
    "C1001": [
        {"invoice_id": "INV-001", "date": "2026-05-01", "amount": 150000, "paid": True},
        {"invoice_id": "INV-002", "date": "2026-06-01", "amount": 170000, "paid": False},
    ],
    "C1002": [{"invoice_id": "INV-101", "date": "2026-06-15", "amount": 90000, "paid": True}],
    "C1003": [{"invoice_id": "INV-201", "date": "2026-06-01", "amount": 220000, "paid": False}],
    "C1004": [{"invoice_id": "INV-301", "date": "2026-06-20", "amount": 40000, "paid": True}],
}

PAYMENTS_DB = {
    "C1001": [{"payment_id": "PAY-1", "date": "2026-05-03", "amount": 150000}],
    "C1002": [{"payment_id": "PAY-2", "date": "2026-06-16", "amount": 90000}],
}

AVAILABLE_PACKAGES = [
    {"package_id": "PKG-INT-10", "name": "بسته اینترنت ۱۰ گیگ ۳۰ روزه", "price": 120000, "type": "internet"},
    {"package_id": "PKG-INT-30", "name": "بسته اینترنت ۳۰ گیگ ۳۰ روزه", "price": 250000, "type": "internet"},
    {"package_id": "PKG-CALL-500", "name": "بسته ۵۰۰ دقیقه مکالمه", "price": 90000, "type": "voice"},
    {"package_id": "PKG-SMS-1000", "name": "بسته ۱۰۰۰ پیامک", "price": 40000, "type": "sms"},
]

ACTIVE_PACKAGES_DB = {
    "C1001": [{"package_id": "PKG-INT-10", "activated_on": "2026-06-01", "remaining_gb": 3.2}],
    "C1002": [{"package_id": "PKG-CALL-500", "activated_on": "2026-06-10", "remaining_minutes": 210}],
}

ROAMING_DB = {
    "C1001": {"active": False, "charges": 0},
    "C1002": {"active": True, "charges": 350000},
}

PRODUCTS_SOLD = [
    {"product": "بسته اینترنت 10 گیگ", "date": "2026-06-01", "count": 120},
    {"product": "بسته اینترنت 30 گیگ", "date": "2026-06-05", "count": 80},
    {"product": "شارژ 50 هزار تومانی", "date": "2026-06-10", "count": 300},
    {"product": "بسته ۵۰۰ دقیقه مکالمه", "date": "2026-06-12", "count": 65},
]

NETWORK_STATUS = {"tehran": "normal", "isfahan": "degraded", "mashhad": "outage", "shiraz": "normal"}
COVERAGE_DB = {"tehran": "4.5G", "isfahan": "4G", "mashhad": "3G", "shiraz": "4.5G"}
COMPLAINTS_LOG = []


def _in_range(date_str, from_date, to_date):
    d = datetime.strptime(date_str, "%Y-%m-%d").date()
    if from_date and d < datetime.strptime(from_date, "%Y-%m-%d").date():
        return False
    if to_date and d > datetime.strptime(to_date, "%Y-%m-%d").date():
        return False
    return True


def _get_customer_or_404(customer_id: str):
    c = CUSTOMERS_BY_ID.get(customer_id)
    if not c:
        raise HTTPException(status_code=404, detail="مشتری یافت نشد")
    return c


# ==========================================================
# مدل‌های ورودی
# ==========================================================
class PhoneSearchRequest(BaseModel):
    phone: str = Field(..., example="09121234567")

class CustomerIdRequest(BaseModel):
    customer_id: str = Field(..., example="C1001")

class AddressUpdateRequest(BaseModel):
    address: str

class SimReplaceRequest(BaseModel):
    customer_id: str
    reason: str = Field(..., example="lost")  # lost, damaged, stolen

class PayInvoiceRequest(BaseModel):
    amount: int

class PackageActionRequest(BaseModel):
    customer_id: str
    package_id: str

class ComplaintRequest(BaseModel):
    customer_id: str
    subject: str
    description: str

class NetworkIssueReport(BaseModel):
    customer_id: str
    city: str
    description: str

class CreditTransferRequest(BaseModel):
    from_customer_id: str
    to_phone: str
    amount: int


# ==========================================================
# 1) CUSTOMER / ACCOUNT
# ==========================================================
@app.post("/customers/search", tags=["Customer"])
def search_customer(req: PhoneSearchRequest):
    """جستجوی مشتری با شماره موبایل و بازگرداندن customer_id و نام."""
    c = CUSTOMERS_DB.get(req.phone)
    if not c:
        raise HTTPException(status_code=404, detail="مشتری با این شماره یافت نشد")
    return {"customer_id": c["customer_id"], "name": c["name"]}


@app.get("/customers/{customer_id}", tags=["Customer"])
def get_customer(customer_id: str):
    """دریافت اطلاعات کامل مشتری."""
    return _get_customer_or_404(customer_id)


@app.get("/customers/{customer_id}/balance", tags=["Customer"])
def get_balance(customer_id: str):
    """دریافت موجودی حساب/اعتبار مشتری."""
    c = _get_customer_or_404(customer_id)
    return {"customer_id": customer_id, "balance": c["balance"]}


@app.get("/customers/{customer_id}/subscription", tags=["Customer"])
def get_subscription(customer_id: str):
    """دریافت نوع اشتراک (اعتباری/دائمی) و وضعیت خط."""
    c = _get_customer_or_404(customer_id)
    return {"customer_id": customer_id, "subscription_type": c["subscription_type"], "status": c["status"]}


@app.post("/customers/{customer_id}/block", tags=["Customer"])
def block_line(customer_id: str):
    """مسدود کردن موقت خط (در صورت مفقودی یا سرقت گوشی/سیم‌کارت)."""
    c = _get_customer_or_404(customer_id)
    c["status"] = "blocked"
    return {"customer_id": customer_id, "status": "blocked", "message": "خط با موفقیت مسدود شد"}


@app.post("/customers/{customer_id}/unblock", tags=["Customer"])
def unblock_line(customer_id: str):
    """رفع مسدودیت خط."""
    c = _get_customer_or_404(customer_id)
    c["status"] = "active"
    return {"customer_id": customer_id, "status": "active", "message": "خط با موفقیت فعال شد"}


@app.put("/customers/{customer_id}/address", tags=["Customer"])
def update_address(customer_id: str, req: AddressUpdateRequest):
    """به‌روزرسانی آدرس مشتری."""
    c = _get_customer_or_404(customer_id)
    c["address"] = req.address
    return {"customer_id": customer_id, "address": c["address"], "message": "آدرس بروزرسانی شد"}


# ==========================================================
# 2) SIM
# ==========================================================
@app.post("/sim/pin/recover", tags=["SIM"])
def recover_pin(req: CustomerIdRequest):
    """بازیابی پین کد سیم‌کارت."""
    c = _get_customer_or_404(req.customer_id)
    if c["pin_locked"]:
        return {"customer_id": req.customer_id, "method": "PUK_REQUIRED",
                "message": "سیم‌کارت قفل شده؛ مشتری باید با کد PUK اقدام کند."}
    new_pin = str(random.randint(1000, 9999))
    return {"customer_id": req.customer_id, "method": "SMS_RESET",
            "message": "پین جدید پیامک شد.", "new_pin": new_pin}


@app.post("/sim/puk/recover", tags=["SIM"])
def recover_puk(req: CustomerIdRequest):
    """دریافت کد PUK سیم‌کارت مشتری."""
    c = _get_customer_or_404(req.customer_id)
    puk = f"{random.randint(10000000, 99999999)}"
    return {"customer_id": req.customer_id, "puk": puk, "message": "کد PUK پس از احراز هویت ارائه شد"}


@app.post("/sim/replace", tags=["SIM"])
def replace_sim(req: SimReplaceRequest):
    """ثبت درخواست تعویض سیم‌کارت (مفقود/آسیب‌دیده/سرقت)."""
    _get_customer_or_404(req.customer_id)
    ticket = f"SIM-REQ-{random.randint(1000,9999)}"
    return {"ticket_id": ticket, "customer_id": req.customer_id, "reason": req.reason,
            "message": "درخواست تعویض سیم‌کارت ثبت شد. سیم جدید ظرف ۴۸ ساعت آماده تحویل است."}


@app.get("/sim/{serial}/status", tags=["SIM"])
def sim_status(serial: str):
    """وضعیت فعال‌سازی سیم‌کارت بر اساس شماره سریال."""
    for c in CUSTOMERS_BY_ID.values():
        if c["sim_serial"] == serial:
            return {"serial": serial, "status": c["sim_status"]}
    raise HTTPException(status_code=404, detail="سیم‌کارتی با این سریال یافت نشد")


@app.post("/sim/esim/qr", tags=["SIM"])
def esim_qr(req: CustomerIdRequest):
    """درخواست کد QR برای فعال‌سازی eSIM."""
    _get_customer_or_404(req.customer_id)
    return {"customer_id": req.customer_id, "qr_code_url": f"https://esim.example.com/qr/{req.customer_id}.png"}


# ==========================================================
# 3) BILLING
# ==========================================================
@app.get("/invoices/{customer_id}", tags=["Billing"])
def get_invoices(customer_id: str, from_date: Optional[str] = Query(None), to_date: Optional[str] = Query(None)):
    """دریافت لیست فاکتورهای مشتری، در صورت نیاز فیلتر شده بر اساس بازه تاریخ."""
    invoices = INVOICES_DB.get(customer_id)
    if invoices is None:
        raise HTTPException(status_code=404, detail="فاکتوری برای این مشتری یافت نشد")
    return [inv for inv in invoices if _in_range(inv["date"], from_date, to_date)]


@app.post("/invoices/{invoice_id}/pay", tags=["Billing"])
def pay_invoice(invoice_id: str, req: PayInvoiceRequest):
    """پرداخت یک فاکتور."""
    for invs in INVOICES_DB.values():
        for inv in invs:
            if inv["invoice_id"] == invoice_id:
                inv["paid"] = True
                return {"invoice_id": invoice_id, "status": "paid", "amount": req.amount}
    raise HTTPException(status_code=404, detail="فاکتور یافت نشد")


@app.get("/customers/{customer_id}/payments", tags=["Billing"])
def get_payments(customer_id: str):
    """تاریخچه پرداخت‌های مشتری."""
    return PAYMENTS_DB.get(customer_id, [])


@app.post("/invoices/{invoice_id}/dispute", tags=["Billing"])
def dispute_invoice(invoice_id: str, req: ComplaintRequest):
    """ثبت اعتراض به مبلغ فاکتور."""
    ticket = f"DISPUTE-{random.randint(1000,9999)}"
    return {"ticket_id": ticket, "invoice_id": invoice_id, "message": "اعتراض شما ثبت و در حال بررسی است"}


@app.get("/invoices/{invoice_id}/copy", tags=["Billing"])
def invoice_copy(invoice_id: str):
    """دریافت رونوشت/کپی فاکتور."""
    for invs in INVOICES_DB.values():
        for inv in invs:
            if inv["invoice_id"] == invoice_id:
                return {**inv, "copy_url": f"https://billing.example.com/invoices/{invoice_id}.pdf"}
    raise HTTPException(status_code=404, detail="فاکتور یافت نشد")


# ==========================================================
# 4) PACKAGES / BUNDLES
# ==========================================================
@app.get("/packages/available", tags=["Packages"])
def list_available_packages():
    """لیست بسته‌های قابل خرید (اینترنت، مکالمه، پیامک)."""
    return AVAILABLE_PACKAGES


@app.post("/packages/activate", tags=["Packages"])
def activate_package(req: PackageActionRequest):
    """فعال‌سازی یک بسته برای مشتری."""
    _get_customer_or_404(req.customer_id)
    pkg = next((p for p in AVAILABLE_PACKAGES if p["package_id"] == req.package_id), None)
    if not pkg:
        raise HTTPException(status_code=404, detail="بسته یافت نشد")
    ACTIVE_PACKAGES_DB.setdefault(req.customer_id, []).append(
        {"package_id": req.package_id, "activated_on": datetime.now().strftime("%Y-%m-%d")}
    )
    return {"customer_id": req.customer_id, "package_id": req.package_id, "message": "بسته با موفقیت فعال شد"}


@app.post("/packages/deactivate", tags=["Packages"])
def deactivate_package(req: PackageActionRequest):
    """غیرفعال‌سازی یک بسته فعال مشتری."""
    active = ACTIVE_PACKAGES_DB.get(req.customer_id, [])
    ACTIVE_PACKAGES_DB[req.customer_id] = [p for p in active if p["package_id"] != req.package_id]
    return {"customer_id": req.customer_id, "package_id": req.package_id, "message": "بسته غیرفعال شد"}


@app.get("/customers/{customer_id}/packages/active", tags=["Packages"])
def active_packages(customer_id: str):
    """لیست بسته‌های فعال مشتری."""
    return ACTIVE_PACKAGES_DB.get(customer_id, [])


@app.get("/customers/{customer_id}/packages/usage", tags=["Packages"])
def package_usage(customer_id: str):
    """گزارش میزان مصرف بسته‌های فعال مشتری."""
    return ACTIVE_PACKAGES_DB.get(customer_id, [])


# ==========================================================
# 5) ROAMING
# ==========================================================
@app.post("/roaming/activate", tags=["Roaming"])
def activate_roaming(req: CustomerIdRequest):
    """فعال‌سازی رومینگ بین‌الملل."""
    _get_customer_or_404(req.customer_id)
    ROAMING_DB.setdefault(req.customer_id, {"active": False, "charges": 0})["active"] = True
    return {"customer_id": req.customer_id, "roaming": "active"}


@app.get("/customers/{customer_id}/roaming/status", tags=["Roaming"])
def roaming_status(customer_id: str):
    """وضعیت فعال بودن رومینگ."""
    return ROAMING_DB.get(customer_id, {"active": False, "charges": 0})


@app.get("/customers/{customer_id}/roaming/charges", tags=["Roaming"])
def roaming_charges(customer_id: str):
    """هزینه‌های رومینگ مشتری."""
    return {"customer_id": customer_id, "charges": ROAMING_DB.get(customer_id, {}).get("charges", 0)}


# ==========================================================
# 6) NETWORK / TECHNICAL
# ==========================================================
@app.get("/network/status", tags=["Network"])
def network_status(city: Optional[str] = Query(None)):
    """وضعیت کلی شبکه در یک شهر یا همه شهرها."""
    if city:
        key = city.strip().lower()
        if key not in NETWORK_STATUS:
            raise HTTPException(status_code=404, detail="شهر یافت نشد")
        return {"city": city, "status": NETWORK_STATUS[key]}
    return NETWORK_STATUS


@app.post("/network/issues/report", tags=["Network"])
def report_network_issue(req: NetworkIssueReport):
    """ثبت گزارش قطعی یا اختلال شبکه."""
    ticket = f"NET-ISSUE-{random.randint(1000,9999)}"
    return {"ticket_id": ticket, "city": req.city, "message": "گزارش اختلال شبکه ثبت شد"}


@app.get("/network/coverage", tags=["Network"])
def network_coverage(city: str = Query(...)):
    """بررسی سطح پوشش آنتن‌دهی (2G/3G/4G/4.5G) در یک شهر."""
    key = city.strip().lower()
    if key not in COVERAGE_DB:
        raise HTTPException(status_code=404, detail="شهر یافت نشد")
    return {"city": city, "coverage": COVERAGE_DB[key]}


# ==========================================================
# 7) VALUE ADDED SERVICES
# ==========================================================
@app.post("/vas/caller-id/activate", tags=["VAS"])
def activate_caller_id(req: CustomerIdRequest):
    """فعال‌سازی سرویس نمایش شماره تماس‌گیرنده."""
    _get_customer_or_404(req.customer_id)
    return {"customer_id": req.customer_id, "service": "caller_id", "status": "activated"}


@app.post("/vas/voicemail/deactivate", tags=["VAS"])
def deactivate_voicemail(req: CustomerIdRequest):
    """غیرفعال‌سازی سرویس صندوق صوتی."""
    _get_customer_or_404(req.customer_id)
    return {"customer_id": req.customer_id, "service": "voicemail", "status": "deactivated"}


@app.post("/credit/transfer", tags=["VAS"])
def credit_transfer(req: CreditTransferRequest):
    """انتقال اعتبار از یک مشتری به شماره دیگر."""
    c = _get_customer_or_404(req.from_customer_id)
    if c["balance"] < req.amount:
        raise HTTPException(status_code=400, detail="اعتبار کافی نیست")
    c["balance"] -= req.amount
    return {"from_customer_id": req.from_customer_id, "to_phone": req.to_phone,
            "amount": req.amount, "message": "انتقال اعتبار با موفقیت انجام شد"}


# ==========================================================
# 8) SALES / REPORTS
# ==========================================================
@app.get("/products/sold", tags=["Sales"])
def products_sold(from_date: Optional[str] = Query(None), to_date: Optional[str] = Query(None)):
    """لیست محصولات فروخته‌شده بین دو تاریخ مشخص."""
    return [p for p in PRODUCTS_SOLD if _in_range(p["date"], from_date, to_date)]


@app.get("/products/top-selling", tags=["Sales"])
def top_selling_products(limit: int = Query(3)):
    """پرفروش‌ترین محصولات."""
    return sorted(PRODUCTS_SOLD, key=lambda p: p["count"], reverse=True)[:limit]


@app.post("/complaints/report", tags=["Sales"])
def report_complaint(req: ComplaintRequest):
    """ثبت شکایت مشتری."""
    ticket = f"COMPLAINT-{random.randint(1000,9999)}"
    COMPLAINTS_LOG.append({"ticket_id": ticket, **req.dict()})
    return {"ticket_id": ticket, "message": "شکایت شما ثبت شد و ظرف ۴۸ ساعت بررسی می‌شود"}


@app.get("/complaints/report", tags=["Sales"])
def list_complaints():
    """لیست شکایات ثبت‌شده (برای گزارش‌گیری داخلی)."""
    return COMPLAINTS_LOG


@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "message": "Telecom Operator Mock API در حال اجراست"}