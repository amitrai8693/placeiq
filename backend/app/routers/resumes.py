import io
from typing import List
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

from app.core.deps import require_roles
from app.models.user import User

router = APIRouter(prefix="/resumes", tags=["resumes"])


class ResumeExportRequest(BaseModel):
    template: str = "classic"  # classic | modern | executive
    full_name: str
    email: str
    phone: str = ""
    github_url: str = ""
    linkedin_url: str = ""
    target_role: str = ""
    summary: str = ""
    branch: str = ""
    passout_year: int = 2028
    cgpa: float = 0.0
    tenth_pct: float = 0.0
    twelfth_pct: float = 0.0
    skills: List[str] = []
    projects: List[dict] = []
    internships: List[dict] = []
    certifications: List[dict] = []


@router.post("/export-pdf")
def export_resume_pdf(
    payload: ResumeExportRequest,
    _current_user: User = Depends(require_roles("student")),
):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    styles = getSampleStyleSheet()
    accent = (
        colors.HexColor("#C8173F")
        if payload.template == "executive"
        else colors.HexColor("#1E3A8A")
        if payload.template == "modern"
        else colors.HexColor("#111111")
    )

    h1 = ParagraphStyle(
        "ResH1",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=accent,
        spaceAfter=2,
    )
    meta_style = ParagraphStyle(
        "ResMeta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#333333"),
        spaceAfter=6,
    )
    sec_style = ParagraphStyle(
        "ResSec",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=accent,
        spaceBefore=8,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "ResBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#111111"),
        spaceAfter=3,
    )

    def esc(text: str) -> str:
        return (
            str(text or "")
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

    story = [Paragraph(esc(payload.full_name), h1)]
    contact_parts = [p for p in [payload.email, payload.phone, payload.linkedin_url, payload.github_url] if p]
    story.append(Paragraph(esc(" | ".join(contact_parts)), meta_style))
    if payload.target_role:
        story.append(Paragraph(f"<b>Target Role:</b> {esc(payload.target_role)}", body_style))
    story.append(HRFlowable(width="100%", thickness=1.2, color=accent, spaceAfter=6))

    if payload.summary:
        story.append(Paragraph("PROFESSIONAL SUMMARY", sec_style))
        story.append(Paragraph(esc(payload.summary), body_style))

    story.append(Paragraph("EDUCATION", sec_style))
    story.append(
        Paragraph(
            f"<b>{esc(payload.branch)} (Passout {payload.passout_year})</b> — CGPA: {payload.cgpa:.2f}/10.0 | "
            f"Class XII: {payload.twelfth_pct:.1f}% | Class X: {payload.tenth_pct:.1f}%",
            body_style,
        )
    )

    if payload.skills:
        story.append(Paragraph("TECHNICAL SKILLS", sec_style))
        story.append(Paragraph(esc(", ".join(payload.skills)), body_style))

    if payload.internships:
        story.append(Paragraph("EXPERIENCE & INTERNSHIPS", sec_style))
        for item in payload.internships:
            story.append(
                Paragraph(
                    f"<b>{esc(item.get('role', ''))}</b> — {esc(item.get('company', ''))} ({item.get('duration_months', 2)} mos)",
                    body_style,
                )
            )
            if item.get("description"):
                story.append(Paragraph(f"• {esc(item.get('description'))}", body_style))

    if payload.projects:
        story.append(Paragraph("PROJECTS", sec_style))
        for proj in payload.projects:
            tech = f" [{esc(proj.get('tech_stack'))}]" if proj.get("tech_stack") else ""
            story.append(Paragraph(f"<b>{esc(proj.get('title', ''))}</b>{tech}", body_style))
            if proj.get("description"):
                story.append(Paragraph(f"• {esc(proj.get('description'))}", body_style))

    if payload.certifications:
        story.append(Paragraph("CERTIFICATIONS", sec_style))
        for cert in payload.certifications:
            story.append(
                Paragraph(
                    f"• <b>{esc(cert.get('title', ''))}</b> — {esc(cert.get('issuer', ''))} ({cert.get('year', '')})",
                    body_style,
                )
            )

    story.append(Spacer(1, 4))
    doc.build(story)
    buf.seek(0)
    filename = f"{payload.full_name.replace(' ', '_')}_ATS_Resume.pdf"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
