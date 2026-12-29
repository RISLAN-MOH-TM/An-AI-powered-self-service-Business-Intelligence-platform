import json
from typing import Any, Optional

from app.services.llm import LLMProvider, get_llm_provider

_FREQ_WORDS = {"D": "daily", "W": "weekly", "M": "monthly"}
_FEATURE_LABELS = {
    "lag_1": "previous period value",
    "lag_2": "2 periods ago",
    "lag_3": "3 periods ago",
    "lag_4": "4 weeks ago",
    "lag_7": "same day last week",
    "lag_12": "same month last year",
    "rolling_mean_3": "recent 3-period average",
    "rolling_std_3": "recent 3-period volatility",
    "rolling_mean_7": "recent 7-day average",
    "day_of_week": "day of week",
    "is_weekend": "weekend indicator",
    "month": "month of year",
    "quarter": "quarter of year",
    "trend_index": "overall time trend",
}


def _strip_json_fences(raw_text: str) -> str:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def build_forecast_digest(run_data: dict[str, Any], dataset_name: str = "dataset") -> dict[str, Any]:
    """Summarize a ForecastRun into compact, exact numbers for grounded LLM prompts."""
    freq_word = _FREQ_WORDS.get(run_data.get("frequency", "D"), "daily")
    target = run_data.get("target_column", "value")
    if target == "__row_count__":
        target_label = "record count"
    elif target == "__computed_revenue__":
        target_label = "total revenue (Quantity × Unit Price)"
    else:
        target_label = target

    history = (run_data.get("forecast_series_json") or {}).get("history") or []
    future = (run_data.get("forecast_series_json") or {}).get("future") or []
    baseline = run_data.get("baseline_metrics_json") or {}
    rf = run_data.get("rf_metrics_json") or {}
    shap_data = run_data.get("shap_summary_json") or {}

    recent_slice = history[-min(len(history), int(run_data.get("horizon", 14))):]
    recent_avg = (
        round(sum(float(p.get("actual", 0)) for p in recent_slice) / len(recent_slice), 2)
        if recent_slice
        else 0.0
    )
    future_vals = [float(p.get("predicted", 0)) for p in future]
    future_avg = round(sum(future_vals) / len(future_vals), 2) if future_vals else 0.0
    future_total = round(sum(future_vals), 2)
    pct_change = (
        round(((future_avg - recent_avg) / recent_avg) * 100, 1)
        if recent_avg > 0
        else 0.0
    )
    peak_point = max(future, key=lambda p: float(p.get("predicted", 0))) if future else None
    low_point = min(future, key=lambda p: float(p.get("predicted", 0))) if future else None

    top_drivers = [
        {
            "feature": _FEATURE_LABELS.get(item["feature"], item["feature"]),
            "raw_name": item["feature"],
            "mean_abs_shap": item["mean_abs_shap"],
        }
        for item in (shap_data.get("global_importance") or [])[:5]
    ]

    return {
        "dataset_name": dataset_name,
        "date_column": run_data.get("date_column"),
        "target": target_label,
        "frequency": freq_word,
        "horizon": run_data.get("horizon"),
        "baseline_mae": baseline.get("mae"),
        "baseline_rmse": baseline.get("rmse"),
        "rf_mae": rf.get("mae"),
        "rf_rmse": rf.get("rmse"),
        "comparison": rf.get("comparison", ""),
        "train_periods": rf.get("train_periods"),
        "test_periods": rf.get("test_periods"),
        "recent_actual_avg": recent_avg,
        "future_predicted_avg": future_avg,
        "future_predicted_total": future_total,
        "change_vs_recent_pct": pct_change,
        "peak_forecast": peak_point,
        "low_forecast": low_point,
        "top_shap_drivers": top_drivers,
        "sample_explanation": shap_data.get("sample_explanation"),
        "data_quality_notes": rf.get("data_quality_notes") or {},
    }


def _fallback_summary(digest: dict[str, Any]) -> dict[str, Any]:
    direction = "increase" if digest["change_vs_recent_pct"] > 1 else "decrease" if digest["change_vs_recent_pct"] < -1 else "remain steady"
    top_driver = digest["top_shap_drivers"][0]["feature"] if digest["top_shap_drivers"] else "recent history"
    peak = digest["peak_forecast"]
    low = digest["low_forecast"]
    rf_better = (digest.get("rf_rmse") or 9e9) < (digest.get("baseline_rmse") or 0)

    actions = [
        f"Plan capacity and stock around the projected {digest['frequency']} average of {digest['future_predicted_avg']} {digest['target']} (total {digest['future_predicted_total']} over the next {digest['horizon']} periods).",
    ]
    if peak:
        actions.append(f"Prepare extra resources for the peak projected date ({peak['date']}, ~{peak['predicted']}).")
    if low:
        actions.append(f"Use the quieter projected date ({low['date']}, ~{low['predicted']}) for maintenance, promotions, or restocking.")
    if not rf_better:
        actions.append("Treat this forecast cautiously because the naïve baseline matched or beat Random Forest; collect more historical data.")

    return {
        "headline": f"{digest['target'].capitalize()} is projected to {direction} ({digest['change_vs_recent_pct']:+.1f}% vs. recent average)",
        "summary": (
            f"Over the next {digest['horizon']} {digest['frequency']} periods, the Random Forest model forecasts an average of "
            f"{digest['future_predicted_avg']} {digest['target']} per period (compared to {digest['recent_actual_avg']} recently). "
            f"{digest['comparison']} The strongest model signal was {top_driver}."
        ),
        "recommended_actions": actions,
        "confidence_note": (
            f"Model RMSE is {digest['rf_rmse']} vs. baseline {digest['baseline_rmse']}. "
            "SHAP values show model contribution, not real-world causation."
        ),
        "source": "deterministic_fallback",
        "provider": "",
        "model": "",
    }


def generate_forecast_ai_summary(
    run_data: dict[str, Any],
    dataset_name: str = "dataset",
    provider_name: Optional[str] = None,
    model_name: Optional[str] = None,
    provider_instance: Optional[LLMProvider] = None,
) -> dict[str, Any]:
    """Use the active LLM to turn forecast metrics + SHAP into a clear business summary & action plan."""
    digest = build_forecast_digest(run_data, dataset_name)
    prompt = f"""You are a clear, practical Business Intelligence advisor explaining a sales/volume forecast to a non-technical small-business owner.

Based ONLY on the verified forecast numbers below, return a valid JSON object with these exact keys:
{{
  "headline": "One crisp sentence describing the main forecast takeaway",
  "summary": "2 to 3 plain-English sentences explaining what the prediction says, whether Random Forest beat the baseline, and what SHAP drivers mattered most",
  "recommended_actions": [
    "Specific, practical action 1 grounded in the numbers",
    "Specific, practical action 2",
    "Specific, practical action 3"
  ],
  "confidence_note": "One honest sentence about accuracy/limitations (remind the user SHAP explains model contribution, not causation)"
}}

Rules:
- Never invent numbers not present in the JSON below.
- If the baseline beat or tied Random Forest, be honest and advise caution.
- Keep language simple and friendly for someone who does not know machine learning.

Forecast facts:
{json.dumps(digest, indent=2)}
"""
    try:
        provider = provider_instance or get_llm_provider(provider_name)
        res = provider.generate(prompt, model=model_name)
        parsed = json.loads(_strip_json_fences(res.raw_text))
        if isinstance(parsed, dict) and parsed.get("summary"):
            actions = parsed.get("recommended_actions")
            if not isinstance(actions, list) or not actions:
                actions = _fallback_summary(digest)["recommended_actions"]
            return {
                "headline": str(parsed.get("headline") or _fallback_summary(digest)["headline"]).strip(),
                "summary": str(parsed.get("summary")).strip(),
                "recommended_actions": [str(a).strip() for a in actions[:5] if str(a).strip()],
                "confidence_note": str(parsed.get("confidence_note") or "").strip(),
                "source": "llm",
                "provider": res.provider,
                "model": res.model,
            }
    except Exception:
        pass

    return _fallback_summary(digest)


def answer_forecast_question(
    run_data: dict[str, Any],
    dataset_name: str,
    question: str,
    chat_history: Optional[list[dict[str, str]]] = None,
    provider_name: Optional[str] = None,
    model_name: Optional[str] = None,
    provider_instance: Optional[LLMProvider] = None,
) -> dict[str, Any]:
    """Answer user doubts about the forecast run in plain English using grounded metrics and SHAP."""
    digest = build_forecast_digest(run_data, dataset_name)
    recent_turns = (chat_history or [])[-6:]
    history_text = "\n".join(
        f"{t.get('role', 'user').capitalize()}: {t.get('content', '').strip()}"
        for t in recent_turns
        if t.get("content")
    )
    history_block = f"\nRecent conversation:\n{history_text}\n" if history_text else ""

    prompt = f"""You are a helpful AI Business Intelligence assistant clearing a non-technical user's doubts about their forecast results.

Return ONLY a valid JSON object with these exact keys:
{{
  "answer": "Clear, helpful plain-English answer (2 to 5 concise sentences, grounded strictly in the forecast facts)",
  "suggested_followups": [
    "Short follow-up question 1?",
    "Short follow-up question 2?"
  ]
}}

Rules:
- Use ONLY the exact numbers from Forecast facts below. Never invent external facts.
- Explain terms like MAE, RMSE, baseline, lag features, or SHAP in everyday words if asked.
- Never claim SHAP proves real-world causation; describe it as model contribution.
- Give practical next-step advice when the user asks what to do.

Forecast facts:
{json.dumps(digest, indent=2)}
{history_block}
User doubt / question:
{question.strip()}
"""
    try:
        provider = provider_instance or get_llm_provider(provider_name)
        res = provider.generate(prompt, model=model_name)
        parsed = json.loads(_strip_json_fences(res.raw_text))
        if isinstance(parsed, dict) and parsed.get("answer"):
            followups = parsed.get("suggested_followups")
            if not isinstance(followups, list):
                followups = []
            return {
                "answer": str(parsed["answer"]).strip(),
                "suggested_followups": [str(f).strip() for f in followups[:3] if str(f).strip()],
                "source": "llm",
                "provider": res.provider,
                "model": res.model,
            }
    except Exception:
        pass

    active_provider = (provider_name or "").strip().lower()
    if not active_provider:
        try:
            from app.core.config import get_settings

            active_provider = (get_settings().LLM_PROVIDER or "").strip().lower()
        except Exception:
            active_provider = ""
    if active_provider == "ollama":
        provider_hint = "Ensure Ollama is running for live conversational replies."
    elif active_provider:
        provider_hint = f"Check {active_provider.title()} API availability and configuration for live conversational replies."
    else:
        provider_hint = "Verify your configured AI provider for live conversational replies."

    fb = _fallback_summary(digest)
    return {
        "answer": f"Based on the saved forecast numbers: {fb['summary']} {fb['confidence_note']} ({provider_hint})",
        "suggested_followups": [
            "What should I do on the peak forecasted date?",
            "Can I trust this forecast accuracy?",
        ],
        "source": "deterministic_fallback",
        "provider": active_provider,
        "model": model_name or "",
    }
