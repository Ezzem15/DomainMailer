"""Spin Text parsing, validation, and deterministic rendering engine."""

from __future__ import annotations
import re
import random
from typing import Optional, Callable, Any

# Pattern to find potential double-brace blocks {{...}}
BRACE_BLOCK_REGEX = re.compile(r"\{\{([^{}]+)\}\}")

# Personalization variables that should NOT be treated as spin text even if malformed
STANDARD_VARIABLES = {
    "domain",
    "price",
    "first_name",
    "last_name",
    "company",
    "job_title",
    "website",
}


class SpinService:
    """Service for parsing, validating, and deterministically resolving Spin Text syntax {{opt1|opt2}}."""

    @staticmethod
    def is_spin_expression(content: str) -> bool:
        """
        Check if the inner content of a {{...}} block is a spin expression (contains '|').
        Normal variables like {{domain}} or {{first_name}} do not contain '|'.
        """
        return "|" in content

    @staticmethod
    def validate_syntax(text: str) -> tuple[bool, Optional[str]]:
        """
        Validate Spin Text syntax within a given text.
        Checks for:
        - Unclosed {{ or unopened }}
        - Empty alternatives like {{A||B}}, {{|B}}, {{A|}}
        - Malformed or nested braces
        Returns (is_valid: bool, error_message: Optional[str]).
        """
        if not text:
            return True, None

        # Check for unclosed or unmatched braces
        # We check counts and balanced traversal
        open_count = text.count("{{")
        close_count = text.count("}}")
        if open_count != close_count:
            return False, "Check the Spin Text syntax."

        # Scan for unpaired single braces or mismatched sequences
        i = 0
        n = len(text)
        depth = 0
        while i < n:
            if text[i : i + 2] == "{{":
                depth += 1
                if depth > 1:
                    # Nested {{ is not supported
                    return False, "Check the Spin Text syntax."
                i += 2
            elif text[i : i + 2] == "}}":
                depth -= 1
                if depth < 0:
                    return False, "Check the Spin Text syntax."
                i += 2
            else:
                i += 1

        if depth != 0:
            return False, "Check the Spin Text syntax."

        # Check the contents of each {{...}} block
        matches = BRACE_BLOCK_REGEX.findall(text)
        for inner in matches:
            if "|" in inner:
                options = inner.split("|")
                # Must have at least 2 options
                if len(options) < 2:
                    return False, "Check the Spin Text syntax."
                # Check for empty options (e.g. {{A||B}} or {{|B}} or {{A|}})
                for opt in options:
                    if opt == "":
                        return False, "Check the Spin Text syntax."

        return True, None

    @staticmethod
    def contains_spin_syntax(text: str) -> bool:
        """Returns True if the text contains at least one valid spin expression {{...|...}}."""
        if not text or "{{" not in text or "}}" not in text:
            return False
        matches = BRACE_BLOCK_REGEX.findall(text)
        return any("|" in m for m in matches)

    @staticmethod
    def parse_options(inner_content: str) -> list[str]:
        """Extract options from inside a spin block, preserving sensible text."""
        return inner_content.split("|")

    @staticmethod
    def resolve_spin(
        text: str,
        seed: Optional[int | str] = None,
        rng: Optional[random.Random] = None,
    ) -> str:
        """
        Resolve all Spin Text expressions {{option1|option2|...}} in the text.
        Variables like {{domain}} or {{first_name}} are left completely intact.
        If a seed is provided, resolution is completely deterministic.
        """
        if not text:
            return ""

        is_valid, _ = SpinService.validate_syntax(text)
        if not is_valid:
            # Fallback: if malformed, do not corrupt or crash
            return text

        if rng is None:
            if seed is not None:
                local_rng = random.Random(str(seed))
            else:
                local_rng = random.Random()
        else:
            local_rng = rng

        def _replace_spin(match: re.Match) -> str:
            inner = match.group(1)
            if "|" in inner:
                options = inner.split("|")
                # Filter out completely empty if any slipped through
                clean_options = [o for o in options if o != ""]
                if clean_options:
                    return local_rng.choice(clean_options)
                return match.group(0)
            # Normal variable like {{domain}}, leave as is
            return match.group(0)

        return BRACE_BLOCK_REGEX.sub(_replace_spin, text)

    @classmethod
    def spin(
        cls,
        text: str,
        seed: Optional[int | str] = None,
        rng: Optional[random.Random] = None,
    ) -> str:
        """Alias for resolve_spin."""
        return cls.resolve_spin(text, seed=seed, rng=rng)

    @staticmethod
    def generate_previews(
        text: str,
        count: int = 3,
        base_seed: int = 42,
    ) -> list[str]:
        """
        Generate a list of preview variations locally without requiring AI.
        Returns up to `count` distinct rendered strings (or fewer if permutations are limited).
        """
        if not text:
            return []

        is_valid, _ = SpinService.validate_syntax(text)
        if not is_valid:
            return [text]

        if not SpinService.contains_spin_syntax(text):
            return [text]

        previews: list[str] = []
        seen = set()

        for i in range(max(count * 4, 12)):
            # Deterministic variation per index
            seed_val = base_seed + i * 137
            resolved = SpinService.resolve_spin(text, seed=seed_val)
            if resolved not in seen:
                seen.add(resolved)
                previews.append(resolved)
                if len(previews) >= count:
                    break

        if not previews:
            previews.append(text)

        return previews

    @staticmethod
    def render_full_message(
        text: str,
        lead_info: Optional[dict[str, str]] = None,
        domain: str = "",
        price: int | float | str = "",
        seed: Optional[int | str] = None,
    ) -> str:
        """
        Execute the full rendering pipeline:
        1. Resolve Spin Text expressions deterministically
        2. Interpolate standard personalization variables ({{domain}}, {{price}}, {{first_name}}, etc.)
        """
        # Step 1: Spin Text resolution
        resolved_spin = SpinService.resolve_spin(text, seed=seed)

        # Step 2: Variable interpolation
        lead_info = lead_info or {}
        out = resolved_spin
        out = out.replace("{{domain}}", str(domain or ""))
        out = out.replace("{{price}}", str(price or ""))
        out = out.replace("{{first_name}}", lead_info.get("first_name", ""))
        out = out.replace("{{last_name}}", lead_info.get("last_name", ""))
        out = out.replace("{{company}}", lead_info.get("company", ""))
        out = out.replace("{{job_title}}", lead_info.get("job_title", ""))
        out = out.replace("{{website}}", lead_info.get("website", ""))

        return out
