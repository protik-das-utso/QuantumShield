import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_assessment_pdf_report(report_data: Dict[str, Any], output_path: Path) -> int:
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0B1120")
    cyan = colors.HexColor("#0891B2")
    slate = colors.HexColor("#334155")
    light_bg = colors.HexColor("#F1F5F9")

    title_style = ParagraphStyle("QSTitle", parent=styles["Heading1"], fontSize=18, textColor=navy, spaceAfter=4)
    subtitle_style = ParagraphStyle("QSSubtitle", parent=styles["Normal"], fontSize=9.5, textColor=cyan, spaceAfter=10)
    h2_style = ParagraphStyle("QSH2", parent=styles["Heading2"], fontSize=12, textColor=navy, spaceBefore=12, spaceAfter=6)
    body_style = ParagraphStyle("QSBody", parent=styles["Normal"], fontSize=9, leading=13, textColor=slate, spaceAfter=6)
    cell_style = ParagraphStyle("QSCell", parent=styles["Normal"], fontSize=8, leading=10.5, textColor=slate)
    hdr_style = ParagraphStyle("QSHdr", parent=styles["Normal"], fontSize=8, leading=10.5, textColor=colors.white, fontName="Helvetica-Bold")

    def _tbl(data_rows: List[List[Any]], col_widths: List[float]) -> Table:
        t = Table(data_rows, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), navy),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return t

    story: List[Any] = []

    # 1, 2, 3. Branding, Assessment ID, Date
    story.append(Paragraph("QuantumShield — PKI Security & Post-Quantum Migration Report", title_style))
    story.append(Paragraph(
        f"Assessment ID: {report_data['assessment_code']}  |  Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}  |  Use Case: {report_data['use_case']}",
        subtitle_style,
    ))
    story.append(HRFlowable(width="100%", thickness=1.5, color=cyan, spaceAfter=10))

    # 4. Executive Summary
    story.append(Paragraph("1. Executive Summary", h2_style))
    story.append(Paragraph(report_data["summary_text"], body_style))
    story.append(Paragraph(
        f"<b>Overall Risk Level:</b> {report_data['overall_risk_level']} &nbsp;|&nbsp; "
        f"<b>Migration Priority:</b> {report_data['migration_priority']} &nbsp;|&nbsp; "
        f"<b>Application Assessment Score:</b> {report_data['app_assessment_score']}/100 "
        "<i>(Application-defined heuristic; NOT an official NIST rating)</i>",
        body_style,
    ))

    # 5. Artifact Information
    story.append(Paragraph("2. PKI Artifact Information", h2_style))
    art = report_data["artifact"]
    art_rows = [
        [Paragraph("Field", hdr_style), Paragraph("Value", hdr_style)],
        [Paragraph("Filename", cell_style), Paragraph(art["original_filename"], cell_style)],
        [Paragraph("Artifact Type", cell_style), Paragraph(art["artifact_type"], cell_style)],
        [Paragraph("File Size", cell_style), Paragraph(f"{art['file_size_bytes']} bytes", cell_style)],
        [Paragraph("SHA-256 Digest", cell_style), Paragraph(art["sha256_hash"], cell_style)],
    ]
    story.append(_tbl(art_rows, [2.0 * inch, 5.2 * inch]))

    # 6. Detected Cryptographic Algorithms
    story.append(Paragraph("3. Detected Cryptographic Algorithms", h2_style))
    alg_rows = [[
        Paragraph("Algorithm", hdr_style),
        Paragraph("Function", hdr_style),
        Paragraph("Classification", hdr_style),
        Paragraph("Quantum Status", hdr_style),
        Paragraph("Standardization", hdr_style),
    ]]
    for a in report_data.get("detected_algorithms", []):
        alg_rows.append([
            Paragraph(a["algorithm_name"], cell_style),
            Paragraph(a["cryptographic_function"], cell_style),
            Paragraph(a["security_classification"], cell_style),
            Paragraph(a["quantum_vulnerability"], cell_style),
            Paragraph(a["standardization_status"], cell_style),
        ])
    story.append(_tbl(alg_rows, [1.2 * inch, 1.2 * inch, 1.1 * inch, 1.7 * inch, 2.0 * inch]))

    # 7. Certificate Details
    certs = report_data.get("certificates", [])
    if certs:
        story.append(Paragraph("4. X.509 Certificate Details", h2_style))
        cert_rows = [[
            Paragraph("Common Name", hdr_style),
            Paragraph("Public Key", hdr_style),
            Paragraph("Signature Alg", hdr_style),
            Paragraph("Valid Until", hdr_style),
            Paragraph("Size (B)", hdr_style),
        ]]
        for c in certs:
            cert_rows.append([
                Paragraph(c["common_name"], cell_style),
                Paragraph(f"{c['public_key_algorithm']} ({c.get('public_key_size') or 'N/A'})", cell_style),
                Paragraph(c.get("signature_algorithm") or "N/A", cell_style),
                Paragraph(str(c["valid_to"])[:10], cell_style),
                Paragraph(str(c["cert_size_bytes"]), cell_style),
            ])
        story.append(_tbl(cert_rows, [1.8 * inch, 1.5 * inch, 1.8 * inch, 1.1 * inch, 1.0 * inch]))

    # 8 & 9. Risk Findings & Classification
    story.append(Paragraph("5. Rule-Based Risk Findings (Automated Analysis)", h2_style))
    find_rows = [[
        Paragraph("Rule", hdr_style),
        Paragraph("Risk", hdr_style),
        Paragraph("Finding & Explanation", hdr_style),
        Paragraph("Recommended Action", hdr_style),
    ]]
    for f in report_data.get("findings", []):
        find_rows.append([
            Paragraph(f["rule_id"], cell_style),
            Paragraph(f["risk_level"], cell_style),
            Paragraph(f"<b>{f['title']}</b><br/>{f['simple_explanation']}", cell_style),
            Paragraph(f["recommended_action"], cell_style),
        ])
    story.append(_tbl(find_rows, [0.9 * inch, 0.8 * inch, 3.3 * inch, 2.2 * inch]))

    # 10, 11, 12. PQC Comparison, Application Suitability & Hybrid Considerations
    story.append(Paragraph("6. Application Suitability & Hybrid Migration Considerations", h2_style))
    suit = report_data.get("suitability", {})
    story.append(Paragraph(
        f"<b>Target Use Case:</b> {report_data['use_case']} — {suit.get('rationale', 'Refer to application profile.')}",
        body_style,
    ))
    story.append(Paragraph(
        f"<b>Hybrid Guidance:</b> {suit.get('hybrid_guidance', 'Evaluate X25519+ML-KEM-768 for key establishment and Composite/Dual ML-DSA profiles for signatures.')}",
        body_style,
    ))

    # 13. Migration Recommendations
    story.append(Paragraph("7. Prioritized Migration Recommendations", h2_style))
    rec_rows = [[
        Paragraph("Priority", hdr_style),
        Paragraph("Action", hdr_style),
        Paragraph("Proposed Alternative", hdr_style),
        Paragraph("Rule / Source", hdr_style),
    ]]
    for r in report_data.get("recommendations", []):
        rec_rows.append([
            Paragraph(r["priority"], cell_style),
            Paragraph(r["recommended_action"], cell_style),
            Paragraph(r["proposed_alternative"], cell_style),
            Paragraph(r["supporting_source_or_rule"], cell_style),
        ])
    story.append(_tbl(rec_rows, [1.0 * inch, 2.3 * inch, 2.1 * inch, 1.8 * inch]))

    # 14. Prioritized Roadmap
    roadmap = report_data.get("roadmap", {})
    if roadmap.get("phases"):
        story.append(Paragraph("8. Six-Phase PQC Migration Roadmap", h2_style))
        rm_rows = [[Paragraph("Phase", hdr_style), Paragraph("Status", hdr_style), Paragraph("Key Objectives", hdr_style)]]
        for p in roadmap["phases"]:
            rm_rows.append([
                Paragraph(p["phase_name"], cell_style),
                Paragraph(p["status"], cell_style),
                Paragraph("; ".join(p["objectives"]), cell_style),
            ])
        story.append(_tbl(rm_rows, [1.8 * inch, 1.1 * inch, 4.3 * inch]))

    # 15, 16, 17. Evidence References, Limitations, Disclaimer
    story.append(Paragraph("9. Evidence References, Limitations & Research Disclaimer", h2_style))
    story.append(Paragraph(
        "<b>Authoritative Standards Referenced:</b> NIST FIPS 203 (ML-KEM), NIST FIPS 204 (ML-DSA), "
        "NIST FIPS 205 (SLH-DSA), NIST IR 8547, RFC 5280, RFC 8446, RFC 7696.",
        body_style,
    ))
    story.append(Paragraph(
        "<b>Automated vs. Human-Reviewed Evidence:</b> Section 5 findings are generated automatically by the "
        "QuantumShield rule engine. External benchmark records in the Evidence Library are tagged with provenance and verification status.",
        body_style,
    ))
    story.append(Paragraph(
        "<b>Limitations & Disclaimer:</b> CRL and OCSP revocation status has not been checked unless explicitly enabled. "
        "QuantumShield does NOT break RSA or ECC, does NOT simulate a real quantum computer, and any numerical score "
        "or optional ML prediction is application-defined decision support rather than an official NIST security certification.",
        body_style,
    ))

    doc.build(story)
    return output_path.stat().st_size
