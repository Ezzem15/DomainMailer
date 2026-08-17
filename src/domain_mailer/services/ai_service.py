"""AI Service for generating domain sales email sequences via OpenAI-compatible endpoints."""

from __future__ import annotations
import json
import re
import urllib.request
import urllib.error
from typing import Any, Optional
from domain_mailer.config import DEFAULT_DOMAIN_SALES_PROMPT

try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    HAS_HTTPX = False

STRICT_FACTUALITY_INSTRUCTION = """
STRICT FACTUALITY RULE:
You must NEVER invent, estimate, infer, approximate, or fabricate:
- Monthly Search Volume
- CPC (Cost Per Click)
- Traffic or visitor counts
- SEO rankings or Google positions
- Backlinks or domain authority
- Domain automated appraisals
- Comparable domain sales or past sales
- Previous offers or other interested buyers
- Company revenue, size, or customer counts
- Redirect traffic examples or competitor achievements
- Projected marketing savings or conversion improvements

If specific metrics are NOT provided in the verified data below, OMIT THEM COMPLETELY.
Use descriptive brand positioning, memorability, naming clarity, and direct ownership value instead.
"""

SEQUENCE_STRUCTURE_INSTRUCTION = """
You must output a single, strictly valid JSON object with the following exact keys:
{
  "initial": {
    "subject": "Concise, professional subject line",
    "body": "Initial outreach email body under 150 words"
  },
  "followup_1": {
    "subject": "Follow-up 1 subject line",
    "body": "Follow-up 1 email body under 120 words focusing on redirect / campaign / defensive utility"
  },
  "followup_2": {
    "subject": "Follow-up 2 subject line",
    "body": "Follow-up 2 email body under 120 words focusing on brand memorability and positioning"
  },
  "followup_3": {
    "subject": "Follow-up 3 subject line",
    "body": "Follow-up 3 email body under 120 words focusing on credibility and naming relevance"
  },
  "followup_4": {
    "subject": "Follow-up 4 / Final subject line",
    "body": "Final follow-up email body under 100 words clearly stating wholesale price of ${{price}} USD and GoDaddy/Spaceship escrow"
  }
}
Do not include any explanation or commentary outside the JSON block.
"""

class AIService:
    @staticmethod
    def _make_http_post(
        endpoint: str,
        headers: dict[str, str],
        payload: dict[str, Any],
        timeout: float = 30.0,
    ) -> tuple[int, str, dict[str, Any]]:
        """
        Execute an HTTP POST request using httpx if installed, or urllib.request fallback.
        Returns (status_code, response_text, parsed_json_dict).
        """
        if HAS_HTTPX:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(endpoint, headers=headers, json=payload)
                try:
                    resp_json = resp.json()
                except Exception:
                    resp_json = {}
                return resp.status_code, resp.text, resp_json

        # Built-in standard library fallback (zero extra dependencies)
        req_data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(endpoint, data=req_data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                status_code = response.getcode()
                raw_bytes = response.read()
                text = raw_bytes.decode("utf-8", errors="replace")
                try:
                    resp_json = json.loads(text)
                except Exception:
                    resp_json = {}
                return status_code, text, resp_json
        except urllib.error.HTTPError as e:
            err_bytes = e.read()
            err_text = err_bytes.decode("utf-8", errors="replace")
            try:
                err_json = json.loads(err_text)
            except Exception:
                err_json = {}
            return e.code, err_text, err_json
        except urllib.error.URLError as e:
            raise ConnectionError(f"Connection failed: {str(e.reason)}")
        except TimeoutError:
            raise TimeoutError("Request timed out.")

    @staticmethod
    def test_connection(
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 12.0,
    ) -> tuple[bool, str]:
        """
        Validate Base URL, API Key, and Model by making a minimal test completion request.
        Returns (success: bool, message: str).
        """
        clean_url = (base_url or "").strip().rstrip("/")
        if not clean_url:
            return False, "API Base URL is required."
        if not (clean_url.startswith("http://") or clean_url.startswith("https://")):
            return False, "API Base URL must start with http:// or https://"

        clean_key = (api_key or "").strip()
        if not clean_key:
            return False, "API Key is required."

        clean_model = (model or "").strip()
        if not clean_model:
            return False, "AI Model name is required."

        endpoint = f"{clean_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {clean_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": clean_model,
            "messages": [
                {"role": "system", "content": "You are a test assistant. Respond with 'ok'."},
                {"role": "user", "content": "ping"},
            ],
            "max_tokens": 5,
            "temperature": 0.0,
        }

        try:
            status_code, text, _ = AIService._make_http_post(endpoint, headers, payload, timeout=timeout)
            if status_code == 200:
                return True, f"Connection successful! Model '{clean_model}' responded."
            elif status_code in (401, 403):
                return False, "Authentication failed: Invalid API key or unauthorized."
            elif status_code == 404:
                return False, f"Endpoint or model '{clean_model}' not found (404). Check URL and Model."
            elif status_code == 429:
                return False, "Rate limited: You have exceeded your API quota or rate limit."
            else:
                return False, f"Provider error ({status_code}): {text[:200]}"
        except TimeoutError:
            return False, "Connection timed out. Check network connection or Base URL."
        except ConnectionError as ce:
            return False, f"Could not connect to {clean_url}: {str(ce)}"
        except Exception as ex:
            return False, f"Connection test failed: {str(ex)}"

    @staticmethod
    def render_prompt(
        prompt_template: str = "",
        domain: str = "",
        price: int | float | str = 0,
        lead_info: Optional[dict[str, str]] = None,
        verified_data: Optional[dict[str, str]] = None,
        master_prompt: str = "",
    ) -> str:
        """Interpolate variables into prompt template and append verified data + factuality constraints."""
        template = prompt_template or master_prompt or DEFAULT_DOMAIN_SALES_PROMPT
        p = template
        p = p.replace("{{domain}}", str(domain))
        p = p.replace("{{price}}", str(price))

        lead_info = lead_info or {}
        p = p.replace("{{first_name}}", lead_info.get("first_name", ""))
        p = p.replace("{{last_name}}", lead_info.get("last_name", ""))
        p = p.replace("{{company}}", lead_info.get("company", ""))
        p = p.replace("{{job_title}}", lead_info.get("job_title", ""))
        p = p.replace("{{website}}", lead_info.get("website", ""))

        extra_sections = [STRICT_FACTUALITY_INSTRUCTION]

        if verified_data:
            data_lines = []
            if verified_data.get("search_volume"):
                data_lines.append(f"- Search Volume: {verified_data['search_volume']}")
            if verified_data.get("cpc"):
                data_lines.append(f"- CPC: {verified_data['cpc']}")
            if verified_data.get("comparable_sales"):
                data_lines.append(f"- Comparable Sales: {verified_data['comparable_sales']}")
            if verified_data.get("redirect_examples"):
                data_lines.append(f"- Redirect Examples: {verified_data['redirect_examples']}")

            if data_lines:
                extra_sections.append(
                    "VERIFIED DATA METRICS (APPROVED TO MENTION):\n" + "\n".join(data_lines)
                )

        extra_sections.append(SEQUENCE_STRUCTURE_INSTRUCTION)
        return p + "\n\n" + "\n\n".join(extra_sections)

    @staticmethod
    def _clean_json_text(raw_text: str) -> str:
        """Strip markdown fences, leading/trailing conversational text, and return clean JSON string."""
        text = raw_text.strip()
        # Remove markdown code block fences if present
        if text.startswith("```"):
            lines = text.splitlines()
            if len(lines) >= 2:
                # Remove first line (e.g. ```json) and last line if ```
                start_idx = 1
                end_idx = len(lines) - 1 if lines[-1].strip().startswith("```") else len(lines)
                text = "\n".join(lines[start_idx:end_idx]).strip()

        # Check if the JSON root is an array [...] or an object {...}
        first_bracket = text.find("[")
        last_bracket = text.rfind("]")
        first_brace = text.find("{")
        last_brace = text.rfind("}")

        if first_bracket != -1 and (first_brace == -1 or first_bracket < first_brace):
            if last_bracket != -1 and last_bracket > first_bracket:
                text = text[first_bracket : last_bracket + 1]
        elif first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            text = text[first_brace : last_brace + 1]

        return text

    @staticmethod
    def generate_email_sequence(
        base_url: str,
        api_key: str,
        model: str,
        domain: str,
        price: int | float | str,
        master_prompt: str = "",
        verified_data: Optional[dict[str, str]] = None,
        lead_info: Optional[dict[str, str]] = None,
        timeout: float = 60.0,
    ) -> dict[str, dict[str, str]]:
        """
        Call OpenAI-compatible chat completion endpoint to generate a full 5-step email sequence.
        Returns a dictionary with keys: initial, followup_1, followup_2, followup_3, followup_4.
        """
        clean_url = (base_url or "").strip().rstrip("/")
        if not clean_url:
            raise ValueError("AI Base URL is not configured. Please set it in Settings → AI.")
        clean_key = (api_key or "").strip()
        if not clean_key:
            raise ValueError("AI API Key is missing. Please set it in Settings → AI.")
        clean_model = (model or "gpt-4o-mini").strip()

        system_content = AIService.render_prompt(
            master_prompt,
            domain=domain,
            price=price,
            lead_info=lead_info,
            verified_data=verified_data,
        )

        user_content = f"""Generate a 5-step email sequence for the domain '{domain}' with asking price ${price} USD.
Adhere strictly to factuality constraints and JSON output schema."""

        endpoint = f"{clean_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {clean_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": clean_model,
            "messages": [
                {"role": "system", "content": system_content},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.4,
        }

        try:
            status_code, text, resp_json = AIService._make_http_post(endpoint, headers, payload, timeout=timeout)
        except TimeoutError:
            raise RuntimeError("AI request timed out. Please try again or check your provider settings.")
        except ConnectionError as ce:
            raise RuntimeError(f"Could not reach AI provider at {clean_url}: {str(ce)}")
        except Exception as ex:
            raise RuntimeError(f"Network error during AI generation: {str(ex)}")

        if status_code != 200:
            if status_code in (401, 403):
                raise RuntimeError("AI Authentication failed: Check your API key in Settings → AI.")
            elif status_code == 429:
                raise RuntimeError("AI Rate limited: Provider quota or rate limit exceeded.")
            elif status_code == 404:
                raise RuntimeError(f"AI endpoint or model '{clean_model}' not found (404).")
            else:
                raise RuntimeError(f"AI Provider error ({status_code}): {text[:200]}")

        try:
            raw_content = resp_json["choices"][0]["message"]["content"]
        except Exception as ex:
            raise RuntimeError(f"Malformed response from AI provider: {str(ex)}")

        cleaned_json = AIService._clean_json_text(raw_content)
        try:
            parsed = json.loads(cleaned_json)
        except Exception as ex:
            raise RuntimeError(f"Failed to parse structured email JSON from AI: {str(ex)}")

        # Validate that all 5 keys exist or extract fallbacks
        result: dict[str, dict[str, str]] = {}
        key_mapping = {
            "initial": ["initial", "step_1", "step1", "initial_email"],
            "followup_1": ["followup_1", "follow_up_1", "followup1", "step_2", "step2"],
            "followup_2": ["followup_2", "follow_up_2", "followup2", "step_3", "step3"],
            "followup_3": ["followup_3", "follow_up_3", "followup3", "step_4", "step4"],
            "followup_4": ["followup_4", "follow_up_4", "followup4", "step_5", "step5", "final", "final_email"],
        }

        for target_key, candidate_keys in key_mapping.items():
            matched_data = None
            for ck in candidate_keys:
                if ck in parsed and isinstance(parsed[ck], dict):
                    matched_data = parsed[ck]
                    break

            if matched_data:
                result[target_key] = {
                    "subject": str(matched_data.get("subject", "")).strip(),
                    "body": str(matched_data.get("body", "")).strip(),
                }
            else:
                result[target_key] = {
                    "subject": f"Inquiry regarding {domain}",
                    "body": f"Hello,\n\nI am writing regarding the domain {domain}. Please let me know if you are interested in acquiring it for ${price} USD.\n\nBest regards,",
                }

        return result

    @staticmethod
    def generate_single_step(
        base_url: str,
        api_key: str,
        model: str,
        domain: str,
        price: int | float | str,
        step_number: int,
        master_prompt: str = "",
        existing_steps: Optional[list[dict[str, Any]]] = None,
        verified_data: Optional[dict[str, str]] = None,
        lead_info: Optional[dict[str, str]] = None,
        timeout: float = 45.0,
    ) -> dict[str, str]:
        """
        Regenerate a single specific email step while preserving conversation continuity.
        Returns {'subject': '...', 'body': '...'}.
        """
        clean_url = (base_url or "").strip().rstrip("/")
        if not clean_url:
            raise ValueError("API Base URL is not configured.")
        clean_key = (api_key or "").strip()
        if not clean_key:
            raise ValueError("AI API Key is missing.")
        clean_model = (model or "gpt-4o-mini").strip()

        step_descriptions = {
            1: "Step 1: Initial Email introducing domain ownership and value proposition",
            2: "Step 2: Follow-up 1 explaining alternative uses (redirect, landing page, marketing funnel, defensive brand protection)",
            3: "Step 3: Follow-up 2 focusing on memorability, brand positioning, and naming clarity",
            4: "Step 4: Follow-up 3 discussing strategic advantages and search relevance (no ranking guarantees)",
            5: "Step 5: Follow-up 4 / Final Email clearly stating wholesale asking price and safe transaction via GoDaddy/Spaceship",
        }

        target_desc = step_descriptions.get(step_number, f"Step {step_number}")
        system_content = AIService.render_prompt(
            master_prompt,
            domain=domain,
            price=price,
            lead_info=lead_info,
            verified_data=verified_data,
        )

        context_notes = []
        if existing_steps:
            for s in existing_steps:
                s_num = s.get("step_number", 0)
                if s_num != step_number and s.get("subject") and s.get("body"):
                    context_notes.append(f"--- Step {s_num} Context ---\nSubject: {s['subject']}\nBody: {s['body'][:200]}...")

        context_str = "\n".join(context_notes)

        user_content = f"""Domain: {domain}
Asking Price: ${price} USD

TARGET STEP TO REGENERATE:
{target_desc}

EXISTING SEQUENCE CONTEXT:
{context_str}

Please generate ONLY the single regenerated email for this step as a JSON object:
{{
  "subject": "Concise subject",
  "body": "Email body under 150 words"
}}
Output strictly valid JSON with no extra commentary."""

        endpoint = f"{clean_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {clean_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": clean_model,
            "messages": [
                {"role": "system", "content": system_content},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.5,
        }

        try:
            status_code, text, resp_json = AIService._make_http_post(endpoint, headers, payload, timeout=timeout)
        except TimeoutError:
            raise RuntimeError("Regeneration timed out. Please try again.")
        except Exception as ex:
            raise RuntimeError(f"Network error during single-step regeneration: {str(ex)}")

        if status_code != 200:
            raise RuntimeError(f"AI error ({status_code}): {text[:200]}")

        raw_content = resp_json["choices"][0]["message"]["content"]
        cleaned_json = AIService._clean_json_text(raw_content)

        parsed = json.loads(cleaned_json)
        if "initial" in parsed and isinstance(parsed["initial"], dict):
            parsed = parsed["initial"]
        elif f"followup_{step_number-1}" in parsed and isinstance(parsed[f"followup_{step_number-1}"], dict):
            parsed = parsed[f"followup_{step_number-1}"]

        subject = str(parsed.get("subject", "")).strip() or f"Inquiry regarding {domain}"
        body = str(parsed.get("body", "")).strip()

        return {"subject": subject, "body": body}

    @staticmethod
    def generate_variants(
        base_url: str,
        api_key: str,
        model: str,
        domain: str,
        price: int | float | str,
        original_subject: str,
        original_body: str,
        test_mode: str = "Subject Only",
        variant_count: int = 2,
        master_prompt: str = "",
        verified_data: Optional[dict[str, str]] = None,
        lead_info: Optional[dict[str, str]] = None,
        timeout: float = 45.0,
    ) -> list[dict[str, str]]:
        """
        Generate A/B test variants (B, C, D) with distinct angles while strictly adhering
        to factuality rules and the requested test mode (Subject Only, Body Only, Subject + Body).
        Returns a list of variant dicts with keys: variant_key, subject, body.
        """
        clean_url = (base_url or "").strip().rstrip("/")
        if not clean_url:
            raise ValueError("API Base URL is not configured.")
        clean_key = (api_key or "").strip()
        if not clean_key:
            raise ValueError("AI API Key is missing.")
        clean_model = (model or "gpt-4o-mini").strip()

        system_content = AIService.render_prompt(
            master_prompt,
            domain=domain,
            price=price,
            lead_info=lead_info,
            verified_data=verified_data,
        )

        keys_to_generate = ["B", "C", "D"][: max(1, variant_count - 1)]

        schema_props = {}
        for vk in keys_to_generate:
            if test_mode == "Subject Only":
                schema_props[vk] = {
                    "subject": f"Distinct Subject angle for Variant {vk}",
                    "body": "KEEP_ORIGINAL",
                }
            elif test_mode == "Body Only":
                schema_props[vk] = {
                    "subject": "KEEP_ORIGINAL",
                    "body": f"Distinct Body angle for Variant {vk} under 130 words",
                }
            else:
                schema_props[vk] = {
                    "subject": f"Distinct Subject angle for Variant {vk}",
                    "body": f"Distinct Body angle for Variant {vk} under 130 words",
                }

        user_content = f"""Domain: {domain}
Asking Price: ${price} USD

ORIGINAL EMAIL (Variant A):
Subject: {original_subject}
Body:
{original_body}

A/B TESTING CONFIGURATION:
Mode: {test_mode}
Variants to generate: {", ".join(keys_to_generate)}

INSTRUCTIONS:
Generate meaningful, legitimate alternative variants.
- For Subject tests, test different honest angles (e.g. direct domain question, business utility, availability inquiry).
- Never use clickbait or fake urgency.
- Strictly adhere to non-hallucination factuality rules.

Output format (JSON object only):
{json.dumps(schema_props, indent=2)}"""

        endpoint = f"{clean_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {clean_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": clean_model,
            "messages": [
                {"role": "system", "content": system_content},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.6,
        }

        try:
            status_code, text, resp_json = AIService._make_http_post(endpoint, headers, payload, timeout=timeout)
        except TimeoutError:
            raise RuntimeError("Variant generation timed out. Please try again.")
        except Exception as ex:
            raise RuntimeError(f"Network error during variant generation: {str(ex)}")

        if status_code != 200:
            raise RuntimeError(f"AI error ({status_code}): {text[:200]}")

        raw_content = resp_json["choices"][0]["message"]["content"]
        cleaned_json = AIService._clean_json_text(raw_content)

        parsed = json.loads(cleaned_json)
        results: list[dict[str, str]] = []

        # Normalize parsed response into a dictionary keyed by uppercase variant key
        parsed_dict: dict[str, Any] = {}
        if isinstance(parsed, list):
            for idx, item in enumerate(parsed):
                if isinstance(item, dict):
                    vk = item.get("variant_key") or (keys_to_generate[idx] if idx < len(keys_to_generate) else None)
                    if vk:
                        parsed_dict[str(vk).upper()] = item
        elif isinstance(parsed, dict):
            if "variants" in parsed and isinstance(parsed["variants"], list):
                for idx, item in enumerate(parsed["variants"]):
                    if isinstance(item, dict):
                        vk = item.get("variant_key") or (keys_to_generate[idx] if idx < len(keys_to_generate) else None)
                        if vk:
                            parsed_dict[str(vk).upper()] = item
            else:
                for k, v in parsed.items():
                    parsed_dict[str(k).upper()] = v

        for vk in keys_to_generate:
            v_data = parsed_dict.get(vk, {})
            if not isinstance(v_data, dict):
                v_data = {}

            gen_subject = str(v_data.get("subject", "")).strip()
            gen_body = str(v_data.get("body", "")).strip()

            if test_mode == "Subject Only" or gen_body in ("KEEP_ORIGINAL", ""):
                final_body = original_body
            else:
                final_body = gen_body

            if test_mode == "Body Only" or gen_subject in ("KEEP_ORIGINAL", ""):
                final_subject = original_subject
            else:
                final_subject = gen_subject or f"Question regarding {domain}"

            results.append({
                "variant_key": vk,
                "subject": final_subject,
                "body": final_body,
            })

        return results
