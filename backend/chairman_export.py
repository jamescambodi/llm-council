"""Manual chairman packet builder.

Assembles a self-contained Markdown file from council results so the user can
paste it into Claude Desktop (or any LLM) to act as the chairman.

Key entry point: ``build_and_save_packet()``.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import config

# ── Prompt the packet asks the human-chosen chairman to follow ────────────────
CHAIRMAN_PROMPT = (
    "You are the chairman of an LLM council. Review the council answers, "
    "peer reviews, rankings, and disagreements below. Produce the final answer. "
    "Prioritize correctness, practical usefulness, clear reasoning, and "
    "uncertainty handling. Do not simply average the answers. Identify the best "
    "arguments, reject weak claims, and give a concise final response."
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _short_name(model_id: str) -> str:
    """Return the part after the last '/' for compact display."""
    return model_id.split("/")[-1]


def _disagreement_summary(
    stage2_results: List[Dict[str, Any]],
    label_to_model: Dict[str, str],
) -> str:
    """
    Count how many distinct responses were ranked #1 across all peer reviews.
    Returns a one-line summary string.
    """
    top_picks: list[str] = []
    for ranking in stage2_results:
        parsed = ranking.get("parsed_ranking", [])
        if parsed:
            label = parsed[0]                           # e.g. "Response B"
            model = label_to_model.get(label, label)
            top_picks.append(_short_name(model))

    if not top_picks:
        return "_No ranking data available._"

    from collections import Counter
    counts = Counter(top_picks)
    total = len(top_picks)

    if len(counts) == 1:
        winner = list(counts.keys())[0]
        return f"**Full consensus** — all {total} reviewers ranked **{winner}** first."

    lines = [f"**{total} reviewers, {len(counts)} distinct top picks:**"]
    for model_name, cnt in counts.most_common():
        pct = round(cnt / total * 100)
        lines.append(f"- {model_name}: ranked first by {cnt}/{total} ({pct}%)")
    return "\n".join(lines)


# ── Packet builder ────────────────────────────────────────────────────────────

def build_packet(
    user_query: str,
    stage1_results: List[Dict[str, Any]],
    stage2_results: List[Dict[str, Any]],
    label_to_model: Optional[Dict[str, str]] = None,
    aggregate_rankings: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """
    Build the Markdown chairman packet as a string.

    Args:
        user_query: Original user question.
        stage1_results: List of {model, response} dicts from Stage 1.
        stage2_results: List of {model, ranking, parsed_ranking} dicts from Stage 2.
        label_to_model: Anonymous label → real model name mapping.
        aggregate_rankings: Sorted list of {model, average_rank, rankings_count}.

    Returns:
        Markdown string ready to paste into Claude Desktop.
    """
    label_to_model = label_to_model or {}
    aggregate_rankings = aggregate_rankings or []
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    lines: list[str] = []

    # ── Header ──────────────────────────────────────────────────────────────
    lines += [
        "# LLM Council — Chairman Packet",
        f"_Generated: {ts}_",
        "",
        "---",
        "",
        "## Your Role",
        "",
        CHAIRMAN_PROMPT,
        "",
        "---",
        "",
    ]

    # ── Original question ────────────────────────────────────────────────────
    lines += [
        "## Original Question",
        "",
        user_query,
        "",
        "---",
        "",
    ]

    # ── Council roster ───────────────────────────────────────────────────────
    lines += ["## Council Models", ""]
    for i, m in enumerate(config.COUNCIL_MODELS, 1):
        lines.append(f"{i}. `{m}`")
    lines += ["", "---", ""]

    # ── Stage 1: Individual answers ──────────────────────────────────────────
    lines += ["## Stage 1 — Individual Answers", ""]
    for result in stage1_results:
        model_id = result.get("model", "unknown")
        response = result.get("response", "_No response._")
        lines += [
            f"### {_short_name(model_id)}",
            f"_Model: `{model_id}`_",
            "",
            response,
            "",
        ]
    lines += ["---", ""]

    # ── Stage 2: Peer reviews ────────────────────────────────────────────────
    if stage2_results:
        lines += ["## Stage 2 — Peer Reviews & Rankings", ""]

        # Build a reverse mapping: label -> short model name for readability
        label_display: dict[str, str] = {
            label: _short_name(real)
            for label, real in label_to_model.items()
        }

        for result in stage2_results:
            reviewer_id = result.get("model", "unknown")
            raw_ranking = result.get("ranking", "_No review._")
            parsed = result.get("parsed_ranking", [])

            # Replace anonymous labels with real model names in the raw text
            display_text = raw_ranking
            for label, display in label_display.items():
                display_text = display_text.replace(label, f"{label} (**{display}**)")

            lines += [
                f"### Reviewer: {_short_name(reviewer_id)}",
                f"_Model: `{reviewer_id}`_",
                "",
                display_text,
                "",
            ]
            if parsed:
                readable_parsed = [
                    f"{i}. {label} (**{label_display.get(label, label)}**)"
                    for i, label in enumerate(parsed, 1)
                ]
                lines += [
                    "**Extracted ranking (best → worst):**",
                    *readable_parsed,
                    "",
                ]

        lines += ["---", ""]

    # ── Aggregate rankings ───────────────────────────────────────────────────
    if aggregate_rankings:
        lines += ["## Aggregate Rankings (peer vote average)", ""]
        for i, entry in enumerate(aggregate_rankings, 1):
            model_id = entry.get("model", "unknown")
            avg = entry.get("average_rank", "?")
            count = entry.get("rankings_count", 0)
            lines.append(
                f"{i}. **{_short_name(model_id)}** — avg rank {avg} "
                f"({count} vote{'s' if count != 1 else ''})"
            )
        lines += ["", "---", ""]

    # ── Disagreement summary ─────────────────────────────────────────────────
    if stage2_results and label_to_model:
        lines += [
            "## Disagreement Summary",
            "",
            _disagreement_summary(stage2_results, label_to_model),
            "",
            "---",
            "",
        ]

    # ── Closing instruction ──────────────────────────────────────────────────
    lines += [
        "## Your Task",
        "",
        "Using everything above, produce the final answer for the user's original question.",
        "Prioritize correctness, practical usefulness, clear reasoning, and uncertainty handling.",
        "Do not simply average the answers. Identify the best arguments, reject weak claims,",
        "and give a concise final response.",
        "",
        "**Original question (repeated for clarity):**",
        "",
        user_query,
        "",
    ]

    return "\n".join(lines)


def save_packet(content: str, packet_dir: Optional[str] = None) -> Path:
    """
    Write the packet to disk and return the file path.

    Args:
        content: Markdown string from ``build_packet()``.
        packet_dir: Directory to write to (default: config.CHAIRMAN_PACKET_DIR).

    Returns:
        Resolved Path of the written file.
    """
    out_dir = Path(packet_dir or config.CHAIRMAN_PACKET_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = out_dir / f"chairman_packet_{ts}.md"
    path.write_text(content, encoding="utf-8")
    return path.resolve()


def build_and_save_packet(
    user_query: str,
    stage1_results: List[Dict[str, Any]],
    stage2_results: List[Dict[str, Any]],
    label_to_model: Optional[Dict[str, str]] = None,
    aggregate_rankings: Optional[List[Dict[str, Any]]] = None,
    packet_dir: Optional[str] = None,
) -> tuple[str, Path]:
    """
    Build the Markdown packet and save it to disk.

    Returns:
        (markdown_content, saved_path)
    """
    content = build_packet(
        user_query, stage1_results, stage2_results, label_to_model, aggregate_rankings
    )
    path = save_packet(content, packet_dir)
    return content, path
