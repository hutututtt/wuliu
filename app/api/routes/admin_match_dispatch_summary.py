def _match_dispatch_base_summary(score: float) -> str:
    if score >= 80:
        return "高匹配度，适合优先推进"
    if score >= 65:
        return "匹配度较好，建议电话确认后推进"
    if score >= 45:
        return "候选匹配，需要补信息或人工判断"
    return "低分匹配，仅作参考"


def _match_dispatch_risk_summary(risks: list[str]) -> str:
    return f"注意{'、'.join(risks[:2])}"


def _match_dispatch_summary_with_risks(summary: str, risks: list[str]) -> str:
    return f"{summary}，{_match_dispatch_risk_summary(risks)}"


def _match_dispatch_summary(score: float, risks: list[str]) -> str:
    summary = _match_dispatch_base_summary(score)
    if risks:
        summary = _match_dispatch_summary_with_risks(summary, risks)
    return summary
