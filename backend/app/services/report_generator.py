"""Report generation service producing real PDF, Excel (.xlsx), and CSV exports."""
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple
import csv
import io

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.bengaluru import LOCATION_LABEL
from app.core.config import settings
from app.models import (
    AccessibilityMetric,
    BusinessLocation,
    CompetitorLocation,
    Dataset,
    DemandIndicator,
    DemographicRecord,
    IncomeIndicator,
    LocationRecommendation,
    Neighbourhood,
    PopulationRecord,
    Report,
    SuitabilityScore,
)

REPORT_TYPES = {
    "bengaluru_market_analysis": "Bengaluru Market Analysis",
    "demographic_analysis": "Demographic Analysis",
    "competitor_analysis": "Competitor Analysis",
    "location_suitability": "Location Suitability Report",
    "expansion_opportunity": "Expansion Opportunity Report",
    "neighbourhood_comparison": "Neighbourhood Comparison Report",
    "geospatial_analysis": "Geospatial Analysis Report",
}

URBANSCOPE_PRIMARY = colors.HexColor("#3267DB")
URBANSCOPE_DARK = colors.HexColor("#17243A")
URBANSCOPE_LIGHT = colors.HexColor("#EAF1FF")
URBANSCOPE_BORDER = colors.HexColor("#E5EAF1")
URBANSCOPE_MUTED = colors.HexColor("#78869B")


def _collect_report_rows(db: Session, report_type: str, params: Dict[str, Any]) -> Tuple[str, List[str], List[List[Any]], List[str]]:
    """Build (title, headers, rows, methodology_notes) strictly from live database records."""
    title = REPORT_TYPES.get(report_type, "Bengaluru Location Intelligence Report")
    zone_filter = params.get("zone")
    nbhd_ids = params.get("neighbourhood_ids") or []

    q = db.query(Neighbourhood)
    if zone_filter and zone_filter != "All":
        q = q.filter(Neighbourhood.zone == zone_filter)
    if nbhd_ids:
        q = q.filter(Neighbourhood.id.in_(nbhd_ids))
    nbhds = q.order_by(Neighbourhood.name).all()

    notes = [
        f"Geographical Coverage: {LOCATION_LABEL} (BBMP Administrative Study Area).",
        "Population figures reflect historical Census 2011 ward baseline (198-ward BBMP vintage), NOT a 2026 census.",
        "Purchasing power figures are open-data urban proxy indices (0–100), NOT verified household income in INR.",
        "Competitor locations are sourced from OpenStreetMap (Overpass API) and may be incomplete; field verification is recommended.",
    ]

    if report_type == "demographic_analysis":
        headers = ["Ward", "Zone", "Area (km²)", "Pop 2011 (Hist.)", "Density (/km²)", "Households (2011)", "Avg HH Size", "Sex Ratio (2001/11)", "Data Vintage"]
        rows = []
        for n in nbhds:
            pop = db.query(PopulationRecord).filter(PopulationRecord.neighbourhood_id == n.id).order_by(PopulationRecord.reference_year.desc()).first()
            demo = db.query(DemographicRecord).filter(DemographicRecord.neighbourhood_id == n.id).order_by(DemographicRecord.reference_year.desc()).first()
            rows.append([
                n.name, n.zone, round(n.area_sq_km, 2),
                pop.total_population if pop else "N/A",
                round(pop.population_density_per_sq_km, 0) if pop and pop.population_density_per_sq_km else "N/A",
                pop.households if pop and pop.households else "N/A",
                round(pop.avg_household_size, 2) if pop and pop.avg_household_size else "N/A",
                round(demo.sex_ratio_f_per_1000_m, 0) if demo and demo.sex_ratio_f_per_1000_m else "N/A",
                pop.vintage_label if pop else "N/A",
            ])
        return title, headers, rows, notes

    if report_type == "competitor_analysis":
        headers = ["Ward", "Zone", "Area (km²)", "Mapped Competitors", "Competitor Density (/km²)", "All Retail POIs", "Nearest Metro (km)", "Opportunity Score"]
        rows = []
        for n in nbhds:
            comp_c = db.query(CompetitorLocation).filter(CompetitorLocation.neighbourhood_id == n.id).count()
            biz_c = db.query(BusinessLocation).filter(BusinessLocation.neighbourhood_id == n.id).count()
            acc = db.query(AccessibilityMetric).filter(AccessibilityMetric.neighbourhood_id == n.id).first()
            sc = db.query(SuitabilityScore).filter(SuitabilityScore.neighbourhood_id == n.id, SuitabilityScore.category_slug == "all_retail").first()
            rows.append([
                n.name, n.zone, round(n.area_sq_km, 2), comp_c,
                round(comp_c / max(n.area_sq_km, 0.1), 2), biz_c,
                round(acc.distance_to_nearest_metro_km, 2) if acc and acc.distance_to_nearest_metro_km is not None else "N/A",
                round(sc.competition_opportunity_score, 1) if sc else "N/A",
            ])
        rows.sort(key=lambda r: r[3], reverse=True)
        notes.append("Distances to metro are straight-line EPSG:32643 (UTM 43N) distances, not road travel distances.")
        return title, headers, rows, notes

    if report_type == "expansion_opportunity":
        headers = ["Rank", "Ward", "Zone", "Opportunity Type", "Suitability", "Cannibalization Risk", "Rationale"]
        recs = db.query(LocationRecommendation).filter(LocationRecommendation.category_slug == "all_retail").order_by(LocationRecommendation.rank).all()
        rows = []
        nbhd_map = {n.id: n for n in db.query(Neighbourhood).all()}
        for r in recs:
            n = nbhd_map.get(r.neighbourhood_id)
            if not n or (zone_filter and zone_filter != "All" and n.zone != zone_filter):
                continue
            rows.append([r.rank, n.name, n.zone, r.opportunity_type, round(r.suitability_score, 1), r.cannibalization_risk, r.rationale])
        return title, headers, rows, notes

    # Default / Market / Suitability / Comparison / Geospatial
    headers = [
        "Ward", "Zone", "Area (km²)", "Pop 2011", "Purchasing Proxy",
        "Accessibility", "Demand (Est.)", "Comp. Opp.", "Suitability", "Classification", "Market Segment",
    ]
    rows = []
    for n in nbhds:
        pop = db.query(PopulationRecord).filter(PopulationRecord.neighbourhood_id == n.id).order_by(PopulationRecord.reference_year.desc()).first()
        inc = db.query(IncomeIndicator).filter(IncomeIndicator.neighbourhood_id == n.id).first()
        acc = db.query(AccessibilityMetric).filter(AccessibilityMetric.neighbourhood_id == n.id).first()
        dem = db.query(DemandIndicator).filter(DemandIndicator.neighbourhood_id == n.id, DemandIndicator.category_slug == "all_retail").first()
        sc = db.query(SuitabilityScore).filter(SuitabilityScore.neighbourhood_id == n.id, SuitabilityScore.category_slug == "all_retail").first()
        rows.append([
            n.name, n.zone, round(n.area_sq_km, 2),
            pop.total_population if pop else "N/A",
            round(inc.purchasing_power_proxy_score, 1) if inc else "N/A",
            round(acc.accessibility_score, 1) if acc else "N/A",
            round(dem.estimated_demand_score, 1) if dem else "N/A",
            round(sc.competition_opportunity_score, 1) if sc else "N/A",
            round(sc.total_score, 1) if sc else 0.0,
            sc.category_label if sc else "Unscored",
            sc.market_segment if sc and sc.market_segment else "Unassigned",
        ])
    rows.sort(key=lambda r: float(r[8]) if isinstance(r[8], (int, float)) else 0.0, reverse=True)
    return title, headers, rows, notes


def generate_report_file(
    db: Session,
    report_type: str,
    export_format: str,
    custom_title: str = "",
    parameters: Dict[str, Any] = None,
    user_id: int = None,
) -> Report:
    params = parameters or {}
    fmt = export_format.lower().strip()
    if fmt not in ("pdf", "xlsx", "csv"):
        raise ValueError("Supported export formats are: pdf, xlsx, csv.")

    reports_dir = Path(settings.REPORTS_DIR)
    reports_dir.mkdir(parents=True, exist_ok=True)
    title, headers, rows, notes = _collect_report_rows(db, report_type, params)
    if custom_title:
        title = custom_title

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    safe_type = report_type.replace("/", "_")
    out_path = reports_dir / f"sitesphere_{safe_type}_{ts}.{fmt}"

    datasets = db.query(Dataset).filter(Dataset.status == "active").all()
    source_list = [f"{d.name} ({d.source_name}, {d.dataset_vintage}) [{d.data_classification}]" for d in datasets]

    if fmt == "csv":
        with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([f"SiteSphere — {title}"])
            writer.writerow([LOCATION_LABEL, f"Generated UTC: {datetime.now(timezone.utc).isoformat()}"])
            writer.writerow([])
            writer.writerow(headers)
            for row in rows:
                writer.writerow(row)
            writer.writerow([])
            writer.writerow(["Methodology & Limitations"])
            for note in notes:
                writer.writerow([note])

    elif fmt == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Analytics"
        ws.append([f"SiteSphere — {title}"])
        ws["A1"].font = Font(size=14, bold=True, color="17243A")
        ws.append([f"{LOCATION_LABEL}  |  Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"])
        ws.append([])
        ws.append(headers)
        header_row_idx = 4
        fill = PatternFill(start_color="3267DB", end_color="3267DB", fill_type="solid")
        for col_i in range(1, len(headers) + 1):
            cell = ws.cell(row=header_row_idx, column=col_i)
            cell.fill = fill
            cell.font = Font(bold=True, color="FFFFFF")
            cell.alignment = Alignment(horizontal="center", vertical="center")
        for row in rows:
            ws.append(row)
        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col[:40]), default=12)
            ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 3, 12), 45)

        ws_meta = wb.create_sheet("Methodology & Sources")
        ws_meta.append(["Methodology, Limitations & Data Provenance"])
        ws_meta["A1"].font = Font(size=12, bold=True, color="17243A")
        ws_meta.append([])
        for note in notes:
            ws_meta.append([note])
        ws_meta.append([])
        ws_meta.append(["Active Dataset Sources"])
        ws_meta.cell(row=ws_meta.max_row, column=1).font = Font(bold=True)
        for s in source_list:
            ws_meta.append([s])
        ws_meta.column_dimensions["A"].width = 110
        wb.save(out_path)

    else:  # PDF via ReportLab
        doc = SimpleDocTemplate(str(out_path), pagesize=landscape(A4), leftMargin=1.2 * cm, rightMargin=1.2 * cm, topMargin=1.2 * cm, bottomMargin=1.2 * cm)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("SSTitle", parent=styles["Heading1"], textColor=URBANSCOPE_DARK, fontSize=16, spaceAfter=4)
        sub_style = ParagraphStyle("SSSub", parent=styles["Normal"], textColor=URBANSCOPE_PRIMARY, fontSize=9, spaceAfter=10)
        body_style = ParagraphStyle("SSBody", parent=styles["Normal"], textColor=URBANSCOPE_DARK, fontSize=8, leading=11)
        muted_style = ParagraphStyle("SSMuted", parent=styles["Normal"], textColor=URBANSCOPE_MUTED, fontSize=7.5, leading=10)

        elements: List[Any] = [
            Paragraph(f"SiteSphere — {title}", title_style),
            Paragraph(f"{LOCATION_LABEL}  •  Find the Right Location. Build the Next Successful Store.  •  Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", sub_style),
        ]
        # Truncate very wide narrative cells for PDF legibility while keeping top 60 rows
        display_rows = [[str(v)[:60] if isinstance(v, str) and len(v) > 60 else str(v) for v in r] for r in rows[:60]]
        table_data = [headers] + display_rows
        tbl = Table(table_data, repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), URBANSCOPE_PRIMARY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 7.2),
            ("FONTSIZE", (0, 1), (-1, -1), 6.8),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, URBANSCOPE_LIGHT]),
            ("GRID", (0, 0), (-1, -1), 0.35, URBANSCOPE_BORDER),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        elements.append(tbl)
        if len(rows) > 60:
            elements.append(Spacer(1, 6))
            elements.append(Paragraph(f"Showing top 60 of {len(rows)} Bengaluru records in PDF summary. Export Excel/CSV for the complete dataset.", muted_style))
        elements.append(Spacer(1, 12))
        elements.append(Paragraph("<b>Methodology & Important Limitations</b>", body_style))
        for n in notes:
            elements.append(Paragraph(f"• {n}", muted_style))
        elements.append(Spacer(1, 8))
        elements.append(Paragraph("<b>Active Dataset Sources</b>", body_style))
        for s in source_list[:10]:
            elements.append(Paragraph(f"• {s}", muted_style))
        doc.build(elements)

    size_bytes = out_path.stat().st_size if out_path.exists() else 0
    rep = Report(
        title=title,
        report_type=report_type,
        export_format=fmt,
        file_path=str(out_path),
        file_size_bytes=size_bytes,
        parameters=params,
        summary=f"Generated {len(rows)} Bengaluru analytical records ({fmt.upper()}) on {datetime.now(timezone.utc).strftime('%Y-%m-%d')}.",
        generated_by=user_id,
    )
    db.add(rep)
    db.commit()
    db.refresh(rep)
    return rep
