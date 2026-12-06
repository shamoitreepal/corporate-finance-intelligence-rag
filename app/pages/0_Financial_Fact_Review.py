
from pathlib import Path
from datetime import date

import pandas as pd
import streamlit as st
import pymupdf


# ---------------------------------------------------------
# PATHS
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]

REVIEW_FILE = ROOT / "reports" / "financial_fact_value_review.csv"
MANIFEST_FILE = ROOT / "reports" / "source_manifest.csv"
PDF_ROOT = ROOT / "data" / "raw" / "annual_reports"


# ---------------------------------------------------------
# PAGE CONFIGURATION
# ---------------------------------------------------------

st.set_page_config(
    page_title="Financial Fact Verification",
    layout="wide"
)

st.title("Financial Fact Verification")
st.caption(
    "Verify extracted financial facts against the original annual reports. "
    "Only explicitly approved facts can enter the financial database."
)


# ---------------------------------------------------------
# LOAD DATA
# ---------------------------------------------------------

@st.cache_data
def load_data():

    review = pd.read_csv(
        REVIEW_FILE,
        dtype=str
    ).fillna("")

    manifest = pd.read_csv(
        MANIFEST_FILE,
        dtype=str
    ).fillna("")

    return review, manifest


if not REVIEW_FILE.exists() or not MANIFEST_FILE.exists():
    st.error("Required review or source manifest file is missing.")
    st.stop()

review, manifest = load_data()

required = [
    "company",
    "financial_year",
    "line_item",
    "source_file",
    "document_id",
    "pdf_page",
    "reviewer_decision"
]

missing = [c for c in required if c not in review.columns]

if missing:
    st.error(f"Review file is missing columns: {missing}")
    st.stop()


# ---------------------------------------------------------
# REVIEW STATUS SUMMARY
# ---------------------------------------------------------

decisions = review["reviewer_decision"].str.upper()

approved_count = int((decisions == "APPROVE").sum())
rejected_count = int((decisions == "REJECT").sum())
held_count = int((decisions == "HOLD").sum())
pending_count = len(review) - approved_count - rejected_count - held_count

a, b, c, d = st.columns(4)

a.metric("Total candidates", len(review))
b.metric("Approved", approved_count)
c.metric("Rejected", rejected_count)
d.metric("Pending / held", pending_count)

st.divider()


# ---------------------------------------------------------
# FILTERS
# ---------------------------------------------------------

col1, col2, col3 = st.columns(3)

with col1:
    companies = ["All"] + sorted(
        review["company"].unique().tolist()
    )

    selected_company = st.selectbox(
        "Company",
        companies
    )

with col2:
    years = ["All"] + sorted(
        review["financial_year"].unique().tolist()
    )

    selected_year = st.selectbox(
        "Financial year",
        years
    )

with col3:
    status_options = [
        "Pending",
        "Approved",
        "Rejected",
        "Hold",
        "All"
    ]

    selected_status = st.selectbox(
        "Review status",
        status_options
    )


# ---------------------------------------------------------
# FILTER DATA
# ---------------------------------------------------------

filtered = review.copy()

if selected_company != "All":
    filtered = filtered[
        filtered["company"] == selected_company
    ]

if selected_year != "All":
    filtered = filtered[
        filtered["financial_year"] == selected_year
    ]

if selected_status == "Pending":
    filtered = filtered[
        ~filtered["reviewer_decision"].str.upper().isin(
            ["APPROVE", "REJECT", "HOLD"]
        )
    ]

elif selected_status in ["Approved", "Rejected", "Hold"]:
    filtered = filtered[
        filtered["reviewer_decision"].str.upper()
        == selected_status.upper()
    ]

if filtered.empty:
    st.info("No candidates match these filters.")
    st.stop()


# ---------------------------------------------------------
# SELECT FACT
# ---------------------------------------------------------

st.subheader("Candidate review")

# Original dataframe row positions are retained as identifiers.
filtered_positions = filtered.index.tolist()

selected_position = st.selectbox(
    "Select financial fact",
    filtered_positions,
    format_func=lambda i: (
        f"{review.loc[i, 'company']} | "
        f"{review.loc[i, 'financial_year']} | "
        f"{review.loc[i, 'line_item']} | "
        f"PDF page {review.loc[i, 'pdf_page']}"
    )
)

row = review.loc[selected_position].to_dict()

# ---------------------------------------------------------
# FACT DETAILS
# ---------------------------------------------------------

left, right = st.columns([1, 1])

with left:

    st.markdown("### Extracted information")

    st.write("**Company:**", row["company"])
    st.write("**Financial year:**", row["financial_year"])
    st.write("**Statement:**", row.get("statement_type", ""))
    st.write("**Metric:**", row["line_item"])
    st.write("**Matched report label:**", row.get("matched_label", ""))

    st.write(
        "**Candidate current-year value:**",
        row.get("current_year_value_candidate", "")
    )

    st.write(
        "**Candidate comparative value:**",
        row.get("comparative_year_value_candidate", "")
    )

    st.write(
        "**Candidate unit:**",
        row.get("unit_evidence", "")
    )

    st.write(
        "**Automated audit status:**",
        row.get("audit_status", "")
    )

    st.write(
        "**Audit page title:**",
        row.get("source_page_title", "")
    )

    with st.expander("Extracted source context"):
        st.text(
            row.get("audit_page_text_excerpt", "")
            or row.get("source_line_context", "")
            or row.get("context_lines", "")
        )

with right:

    st.markdown("### Original annual report")

    document = manifest[
        manifest["document_id"] == row["document_id"]
    ]

    if document.empty:
        st.error("Document ID not found in source manifest.")

    else:

        relative_path = document.iloc[0]["relative_path"]

        pdf_path = (
            PDF_ROOT /
            relative_path.replace("\\", "/")
        )

        if not pdf_path.exists():
            st.error(f"PDF not found: {pdf_path}")

        else:

            try:

                pdf_page = int(row["pdf_page"])

                with pymupdf.open(pdf_path) as pdf:

                    if pdf_page < 1 or pdf_page > len(pdf):
                        st.error("PDF page number is outside the document.")

                    else:

                        page = pdf[pdf_page - 1]

                        pix = page.get_pixmap(
                            matrix=pymupdf.Matrix(1.5, 1.5),
                            alpha=False
                        )

                        st.image(
                            pix.tobytes("png"),
                            caption=(
                                f"{row['source_file']} — "
                                f"PDF page {pdf_page}"
                            ),
                            use_container_width=True
                        )

            except Exception as exc:
                st.error(f"Could not render PDF page: {exc}")


# ---------------------------------------------------------
# REVIEW FORM
# ---------------------------------------------------------

st.divider()
st.subheader("Reviewer verification")

st.warning(
    "Approve only after checking the original PDF. "
    "Confirm the statement, reporting basis, financial-year column, "
    "metric, value, sign and unit."
)

with st.form("financial_fact_review_form"):

    c1, c2 = st.columns(2)

    with c1:

        verified_value = st.text_input(
            "Verified current-year value (exactly as printed)",
            value=row.get(
                "verified_current_year_value_as_printed", ""
            )
        )

        verified_comparative = st.text_input(
            "Verified comparative value (if applicable)",
            value=row.get(
                "verified_comparative_value_as_printed", ""
            )
        )

        verified_unit = st.text_input(
            "Verified reporting unit (exactly as printed)",
            value=row.get(
                "verified_unit_as_printed", ""
            )
        )

        reporting_basis = st.selectbox(
            "Reporting basis",
            ["CONSOLIDATED", "STANDALONE", "UNCLEAR"],
            index=(
                ["CONSOLIDATED", "STANDALONE", "UNCLEAR"].index(
                    row["verified_reporting_basis"]
                )
                if row.get("verified_reporting_basis")
                in ["CONSOLIDATED", "STANDALONE", "UNCLEAR"]
                else 0
            )
        )

    with c2:

        framework = st.selectbox(
            "Accounting framework",
            ["Ind AS", "IFRS", "Other / unclear"],
            index=(
                ["Ind AS", "IFRS", "Other / unclear"].index(
                    row["verified_accounting_framework"]
                )
                if row.get("verified_accounting_framework")
                in ["Ind AS", "IFRS", "Other / unclear"]
                else 0
            )
        )

        year_column = st.text_input(
            "Verified financial-year column heading",
            value=row.get(
                "verified_financial_year_column", ""
            )
        )

        verified_page = st.number_input(
            "Verified PDF page (1-based)",
            min_value=1,
            value=(
                int(row["verified_pdf_page"])
                if row.get("verified_pdf_page", "").isdigit()
                else int(row["pdf_page"])
                if str(row["pdf_page"]).isdigit()
                else 1
            )
        )

        reviewer = st.text_input(
            "Reviewer name",
            value=row.get("reviewer_name", "")
        )

    comments = st.text_area(
        "Verification notes and evidence",
        value=row.get("reviewer_comments", ""),
        placeholder=(
            "Example: Consolidated balance sheet; "
            "FY2025 column; value and unit checked against the PDF."
        )
    )

    decision = st.radio(
        "Decision",
        ["HOLD", "APPROVE", "REJECT"],
        horizontal=True,
        index=(
            ["HOLD", "APPROVE", "REJECT"].index(
                row["reviewer_decision"].upper()
            )
            if row.get("reviewer_decision", "").upper()
            in ["HOLD", "APPROVE", "REJECT"]
            else 0
        )
    )

    submitted = st.form_submit_button(
        "Save verification decision",
        type="primary"
    )


# ---------------------------------------------------------
# SAVE REVIEW DECISION
# ---------------------------------------------------------

if submitted:

    if decision == "APPROVE":

        errors = []

        if not verified_value.strip():
            errors.append("Verified current-year value is required.")

        if not verified_unit.strip():
            errors.append("Verified unit is required.")

        if reporting_basis != "CONSOLIDATED":
            errors.append("Only consolidated facts can be approved.")

        if framework != "Ind AS":
            errors.append("Ind AS confirmation is required.")

        if not year_column.strip():
            errors.append("Financial-year column heading is required.")

        if not reviewer.strip():
            errors.append("Reviewer name is required.")

        if not comments.strip():
            errors.append("Verification notes are required.")

        if errors:
            for error in errors:
                st.error(error)

            st.stop()

    review.loc[
        selected_position,
        "reviewer_decision"
    ] = decision

    review.loc[
        selected_position,
        "verified_current_year_value_as_printed"
    ] = verified_value.strip()

    review.loc[
        selected_position,
        "verified_comparative_value_as_printed"
    ] = verified_comparative.strip()

    review.loc[
        selected_position,
        "verified_unit_as_printed"
    ] = verified_unit.strip()

    review.loc[
        selected_position,
        "verified_reporting_basis"
    ] = reporting_basis

    review.loc[
        selected_position,
        "verified_accounting_framework"
    ] = framework

    review.loc[
        selected_position,
        "verified_financial_year_column"
    ] = year_column.strip()

    review.loc[
        selected_position,
        "verified_pdf_page"
    ] = str(int(verified_page))

    review.loc[
        selected_position,
        "reviewer_comments"
    ] = comments.strip()

    review.loc[
        selected_position,
        "reviewer_name"
    ] = reviewer.strip()

    review.loc[
        selected_position,
        "review_date"
    ] = date.today().isoformat()

    if decision == "APPROVE":

        review.loc[
            selected_position,
            "validation_status"
        ] = "hand_verified"

        review.loc[
            selected_position,
            "approved_for_database"
        ] = "True"

    else:

        review.loc[
            selected_position,
            "validation_status"
        ] = "parsed_unverified"

        review.loc[
            selected_position,
            "approved_for_database"
        ] = "False"

    # Persist reviewer decisions to the original review queue.
    review.to_csv(
        REVIEW_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    st.cache_data.clear()

    st.success(
        f"Decision saved: {decision}. "
        "The review CSV has been updated."
    )

    st.rerun()
