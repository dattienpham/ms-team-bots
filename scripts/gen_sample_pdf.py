"""Generate a small sample policy PDF for testing PDF ingestion."""
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

OUT = Path(__file__).parent.parent / "tests" / "fixtures" / "sample-policy.pdf"
OUT.parent.mkdir(parents=True, exist_ok=True)

doc = SimpleDocTemplate(str(OUT), pagesize=A4)
styles = getSampleStyleSheet()
flow = []

flow.append(Paragraph("<b>Chinh sach nghi phep cong ty NOIS</b>", styles["Title"]))
flow.append(Spacer(1, 12))

flow.append(Paragraph("<b>1. Phep nam</b>", styles["Heading1"]))
flow.append(Paragraph(
    "Nhan vien chinh thuc duoc 15 ngay phep/nam. "
    "Phep duoc cong don theo thang (1.25 ngay/thang). "
    "Phep chua dung co the chuyen sang nam sau toi da 5 ngay.",
    styles["BodyText"]
))
flow.append(Spacer(1, 12))

flow.append(Paragraph("<b>2. Nghi om</b>", styles["Heading1"]))
flow.append(Paragraph(
    "Nhan vien duoc nghi om huong luong toi da 30 ngay/nam, "
    "co chung tu y te. Nghi om dai ngay (>3 ngay) phai nop don cho HR.",
    styles["BodyText"]
))
flow.append(Spacer(1, 12))

flow.append(Paragraph("<b>3. Nghi thai san</b>", styles["Heading1"]))
flow.append(Paragraph(
    "Nu nhan vien duoc nghi thai san 6 thang (180 ngay) theo BHXH. "
    "Trong thoi gian nghi, huong 100% luong qua BHXH.",
    styles["BodyText"]
))

doc.build(flow)
print(f"Generated: {OUT}")
