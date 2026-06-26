import json
import os
import re
import httpx
from groq import Groq
from openai import OpenAI
import logging


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class GroqService:
    
    """Service to interact with Groq API for resume analysis"""

    def __init__(self, api_key: str = None):
        
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        self.groq_model = os.getenv("GROQ_MODEL", "llama3-70b-8192")
        if not self.api_key:
            raise ValueError("GROQ_API_KEY environment variable not set")
        self.client = Groq(api_key=self.api_key)

    def _make_client(self) -> OpenAI:
        return OpenAI(
            api_key=self.api_key,
            base_url="https://api.groq.com/openai/v1",
            http_client=httpx.Client(verify=False),
        )

    def _extract_json(self, text: str) -> str:
        """Extract JSON object from a response that may contain markdown or extra text."""
        # Strip markdown code fences
        text = re.sub(r"```(?:json)?\s*", "", text).strip()
        text = text.replace("```", "").strip()

        # Find outermost { ... }
        start = text.find("{")
        if start == -1:
            return text
        # Walk to find the matching closing brace
        depth = 0
        for i, ch in enumerate(text[start:], start):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start : i + 1]
        # No balanced brace found — return from start to end
        return text[start:]

    def _recover_truncated_json(self, text: str) -> dict | None:
        """
        Attempt to close unclosed braces/brackets so json.loads can parse
        a truncated response. Returns a dict on success, None otherwise.
        """
        stack = []
        in_string = False
        escape_next = False

        for ch in text:
            if escape_next:
                escape_next = False
                continue
            if ch == "\\" and in_string:
                escape_next = True
                continue
            if ch == '"':
                in_string = not in_string
                continue
            if in_string:
                continue
            if ch in "{[":
                stack.append(ch)
            elif ch in "}]":
                if stack:
                    stack.pop()

        closing_map = {"{": "}", "[": "]"}
        repaired = text.rstrip().rstrip(",")
        for opener in reversed(stack):
            repaired += closing_map[opener]

        try:
            return json.loads(repaired)
        except json.JSONDecodeError:
            return None

    def _empty_suggestions(self) -> dict:
        """Return a safe empty suggestions payload so the FE always gets valid data."""
        return {
            "skills_to_add": [],
            "skills_to_remove": [],
            "projects_to_highlight": [],
            "summary_changes": "",
            "experience_keywords": [],
            "analysis": "Could not generate analysis. Please try again.",
        }

    def analyze_job_description(self, resume_data: dict, job_description: str) -> dict:
        """
        Analyze a job description against resume data.
        Returns a dict with all fields the frontend expects:
          - categorized_skills_to_add
          - skills_to_remove
          - projects_to_highlight
          - summary_changes
          - analysis
          - experience_keywords
        """

        # Build a compact resume summary to save tokens
        # skill_list = []
        # skills = resume_data.get("skills", [])
        # if isinstance(skills, dict):
        #     for items in skills.values():
        #         skill_list.extend(items)
        # else:
        #     skill_list = list(skills)

        # project_titles = [p.get("title", "") for p in resume_data.get("projects", [])]

        # compact_resume = {
        #     "name": resume_data.get("name", ""),
        #     "summary": resume_data.get("summary", ""),
        #     "skills": skill_list,
        #     "project_titles": project_titles,
        # }

        prompt = f"""
You are an expert ATS Resume Analyzer and Resume Optimizer.

Task:
Compare the resume with the job description and return ONLY valid JSON.
Base every recommendation strictly on the provided data. Never invent skills, projects, experience, certifications, or achievements.

RESUME:
{json.dumps(resume_data, separators=(",", ":"))}

JOB DESCRIPTION:
{job_description}

Instructions:
1. Calculate an ATS match score (0-100) based on:
   - Skills match
   - Experience relevance
   - Project relevance
   - Keyword coverage
   - Summary alignment

2. Recommend only high-impact improvements.

3. skills_to_add:
   - Missing technical skills or tools mentioned in the JD.

4. skills_to_remove:
   - Existing resume skills unrelated to this job.

5. projects_to_highlight:
   - Select up to 3 existing resume projects most relevant to the JD.
   - Never create new project names.

6. summary_changes:
   - Rewrite the professional summary specifically for this role.
   - 2-3 concise sentences.

7. experience_keywords:
   - Important ATS keywords missing or underrepresented.
   - Maximum 10 items.

8. analysis:
   - 2-3 sentences explaining strengths, gaps, and overall fit.

Rules:
- Return ONLY valid JSON.
- No markdown.
- No explanations outside JSON.
- Preserve existing resume facts.
- Be concise.
- Omit duplicates.

JSON Format:
{{
  "ats_score": ,
  "skills_to_add": [],
  "skills_to_remove": [],
  "projects_to_highlight": [],
  "summary_changes": "",
  "experience_keywords": [],
  "analysis": ""
}}
"""

        try:
            client = self._make_client()
            message = client.chat.completions.create(
                model=self.groq_model,
                max_tokens=2048,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a JSON-only API. Never output markdown, explanations, or any text outside the JSON object.",
                    },
                    {"role": "user", "content": prompt},
                ],
            )

            finish_reason = message.choices[0].finish_reason
            response_text = message.choices[0].message.content.strip()

            if not response_text:
                print("[WARN] Empty response from Groq — returning empty suggestions.")
                return self._empty_suggestions()

            if finish_reason == "length":
                print("[WARN] Response truncated — attempting recovery.")

            clean_json = self._extract_json(response_text)
            logger.info(f"[DEBUG] Extracted JSON:\n{clean_json}")

            try:
                result = json.loads(clean_json)
            except json.JSONDecodeError as e:
                print(f"[DEBUG] Raw response:\n{response_text}")
                print(f"[DEBUG] Extracted JSON:\n{clean_json}")
                recovered = self._recover_truncated_json(clean_json)
                if recovered:
                    print("[DEBUG] Recovered partial JSON successfully.")
                    result = recovered
                else:
                    print("[WARN] Could not parse response — returning empty suggestions.")
                    return self._empty_suggestions()

            # Ensure all keys the FE expects are present
            defaults = self._empty_suggestions()
            for key, default_val in defaults.items():
                if key not in result:
                    result[key] = default_val

            return result

        except Exception as e:
            print(f"[ERROR] Groq API call failed: {e}")
            raise Exception(f"Error calling Groq API: {e}")

    def generate_summary_update(self, current_summary: str, suggestions: str) -> str:
        prompt = f"""You are a professional resume writer.

Current Summary:
{current_summary}

Suggestions for improvement:
{suggestions}

Rewrite the summary to be more compelling and incorporate the suggestions.
Keep it to 2-3 sentences. Return ONLY the new summary text, no extra formatting."""

        try:
            client = self._make_client()
            message = client.chat.completions.create(
                model=self.groq_model,
                max_tokens=256,
                temperature=0.4,
                messages=[{"role": "user", "content": prompt}],
            )
            return message.choices[0].message.content.strip()
        except Exception as e:
            raise Exception(f"Error generating summary: {e}")
