from src.rag.bm25_retrieval import (
    _cybersecurity_detail_count,
    _cybersecurity_evidence_tier,
    _is_cybersecurity_evidence,
    _CYBER_QUERY_RE,
    _is_cybersecurity_boilerplate,
)


def test_cybersecurity_query_detection():
    assert _CYBER_QUERY_RE.search("What cybersecurity risks does the company discuss?")
    assert _CYBER_QUERY_RE.search("How does information security work?")
    assert not _CYBER_QUERY_RE.search("What are the company's liquidity risks?")


def test_direct_cybersecurity_risk_evidence_is_tier_two():
    passage = (
        "Cybersecurity risks include evolving cyber attacks, vulnerabilities, "
        "phishing and security breaches that may disrupt operations."
    )
    assert _is_cybersecurity_evidence(passage)
    assert _cybersecurity_evidence_tier(passage) == 2
    assert _cybersecurity_detail_count(passage) >= 3


def test_cybersecurity_governance_is_retained_below_direct_evidence():
    passage = (
        "The cybersecurity risk sub-committee reviews cyber security policies "
        "and oversees the information security programme."
    )
    assert _is_cybersecurity_evidence(passage)
    assert _cybersecurity_evidence_tier(passage) == 1


def test_incidental_cyber_mentions_are_excluded():
    passages = [
        "The board discussed cybersecurity as part of its general agenda.",
        "AI-enabled cybersecurity foundations support technology modernisation.",
        "Data and cybersecurity foundations support AI use cases.",
        "Cybersecurity services represent a business opportunity for the company.",
        "The enterprise risk profile covers strategic, operational and financial risks.",
    ]
    assert all(not _is_cybersecurity_evidence(p) for p in passages)


def test_tcs_style_direct_risk_text_is_tier_two():
    passage = (
        "Risks of cyber-attacks are on a constant rise. Security breaches could "
        "result in reputational damage, penalties and legal and financial liabilities."
    )
    assert _cybersecurity_evidence_tier(passage) == 2


def test_tcs_style_committee_text_is_governance_tier():
    passage = (
        "The risk management committee reviews cyber security risks, data privacy "
        "risks and intellectual property infringement risks."
    )
    assert _cybersecurity_evidence_tier(passage) == 1


def test_tcs_style_risk_and_business_consequence_is_direct_evidence():
    passage = (
        "Risks to service delivery, business continuity, cybersecurity, "
        "sanctions compliance may increase costs and impact revenue growth."
    )
    assert _cybersecurity_evidence_tier(passage) == 2


def test_cybersecurity_opportunity_mention_is_not_risk_evidence():
    assert _cybersecurity_evidence_tier(
        "Cybersecurity services are a growing business opportunity."
    ) == 0


def test_disclaimer_and_glossary_passages_are_detected_as_boilerplate():
    assert _is_cybersecurity_boilerplate(
        "This document contains forward-looking statements and actual results may differ."
    )
    assert _is_cybersecurity_boilerplate(
        "A security operations centre is defined as a dedicated function for monitoring."
    )
    assert not _is_cybersecurity_boilerplate(
        "Cyber attacks and security breaches may disrupt business continuity."
    )
