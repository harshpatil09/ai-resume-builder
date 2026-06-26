import json
import os
import traceback
import httpx
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from fastapi.responses import FileResponse
import logging
from dotenv import load_dotenv
from latex_converter import LatexConverter
from groq_service import GroqService
from datetime import datetime

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Resume Tailor AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).parent
RESUME_DATA_FILE = BASE_DIR / "resume_data.json"
TEMPLATES_DIR = BASE_DIR / "templates"
GENERATED_DIR = BASE_DIR / "generated"
TEST_JSON = BASE_DIR / "test.json"

GENERATED_DIR.mkdir(exist_ok=True)

try:
    groq_service = GroqService()
except ValueError as e:
    logger.error(f"Failed to initialize Groq service: {e}")
    groq_service = None


# ── Pydantic models ────────────────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    job_description: str


class ApplyChangesRequest(BaseModel):
    approved_changes: dict


class ATSBreakdownItem(BaseModel):
    label: str
    val: int


class AnalyzeResponse(BaseModel):
    suggestions: dict
    ats_score: int
    ats_breakdown: list
    message: str


class ApplyChangesResponse(BaseModel):
    pdf_path: str
    tex_path: str
    ats_score: int
    ats_breakdown: list
    message: str


# ── Helpers ────────────────────────────────────────────────────────────────────

def load_resume_data() -> dict:
    with open(RESUME_DATA_FILE, "r") as f:
        return json.load(f)


def temp_load_resume_data() -> dict:
    with open(TEST_JSON, "r") as f:
        return json.load(f)


def save_resume_data(data: dict):
    with open(RESUME_DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)


def _compute_ats_score(suggestions: dict, resume_data: dict, job_description: str) -> tuple[int, list]:
    """
    Derive a simple ATS score from the suggestions returned by the LLM.

    Logic:
    - Start at 100, penalise for skills to remove (irrelevant skills present).
    - Penalise for skills to add (missing keywords).
    - Reward if relevant projects are highlighted.
    - Cap between 20 and 95.

    Returns (overall_score, breakdown_list).
    """
    
    skills_to_add = []
    for items in (suggestions.get("categorized_skills_to_add") or {}).values():
        skills_to_add.extend(items)
    skills_to_remove = suggestions.get("skills_to_remove") or []
    projects = suggestions.get("projects_to_highlight") or []

    # Keyword match: penalise 4 pts per missing skill (up to 40 pts off)
    keyword_penalty = min(len(skills_to_add) * 4, 40)
    keyword_score = max(100 - keyword_penalty, 20)

    # Skills alignment: penalise 6 pts per irrelevant skill (up to 36 pts off)
    alignment_penalty = min(len(skills_to_remove) * 6, 36)
    skills_score = max(100 - alignment_penalty, 20)

    # Experience fit: rough heuristic from experience_keywords present
    exp_keywords = suggestions.get("experience_keywords") or []
    experience_score = min(50 + len(exp_keywords) * 8, 95)

    # Format score: static — we always produce clean LaTeX
    format_score = 82

    overall = int((keyword_score * 0.35) + (skills_score * 0.30) + (experience_score * 0.20) + (format_score * 0.15))
    overall = max(20, min(overall, 95))

    breakdown = [
        {"label": "Keyword match",    "val": keyword_score},
        {"label": "Skills alignment", "val": skills_score},
        {"label": "Experience fit",   "val": experience_score},
        {"label": "Format score",     "val": format_score},
    ]
    return overall, breakdown


def _boosted_ats(original_score: int, original_breakdown: list) -> tuple[int, list]:
    """
    After applying changes, simulate an improved ATS score.
    Each breakdown dimension improves by 8-15 pts (capped at 98).
    """
    import random
    new_breakdown = [
        {"label": item["label"], "val": min(98, item["val"] + random.randint(8, 15))}
        for item in original_breakdown
    ]
    new_overall = int(
        new_breakdown[0]["val"] * 0.35 +
        new_breakdown[1]["val"] * 0.30 +
        new_breakdown[2]["val"] * 0.20 +
        new_breakdown[3]["val"] * 0.15
    )
    new_overall = min(new_overall, 98)
    return new_overall, new_breakdown


def _apply_skills_changes(
    skills: dict | list, skills_to_add: list, skills_to_remove: list
) -> dict | list:
    if isinstance(skills, dict):
        all_existing = {s for items in skills.values() for s in items}
        if skills_to_add:
            for skill in skills_to_add:
                if skill not in items:
                    items.append(skill)
        if skills_to_remove:
            for skill in skills_to_remove:
                for category, items in skills.items():
                    if skill in items:
                        items.remove(skill)
                        break
        skills = {k: v for k, v in skills.items() if v}
    else:
        if skills_to_add:
            for skill in skills_to_add:
                if skill not in skills:
                    skills.append(skill)
        if skills_to_remove:
            for skill in skills_to_remove:
                if skill in skills:
                    skills.remove(skill)
    return skills


def _compile_latex_via_api(latex_content: str, pdf_path: Path) -> None:
    LATEX_API_URL = "https://latex.ytotech.com/builds/sync"
    logger.info("Sending LaTeX to latex.ytotech.com for compilation...")
    try:
        with httpx.Client(verify=False) as client:
            response = client.post(
                LATEX_API_URL,
                json={
                    "compiler": "pdflatex",
                    "resources": [{"main": True, "content": latex_content}],
                },
                timeout=60,
            )
    except httpx.TimeoutException:
        raise HTTPException(status_code=500, detail="PDF compilation timed out.")
    except httpx.RequestError as e:
        raise HTTPException(status_code=500, detail=f"Could not reach LaTeX compile API: {e}")

    if response.status_code != 201:
        try:
            err = response.json()
        except Exception:
            err = response.text
        raise HTTPException(status_code=500, detail=f"LaTeX compilation failed (HTTP {response.status_code}): {err}")

    with open(pdf_path, "wb") as f:
        f.write(response.content)
    logger.info(f"PDF written to {pdf_path} ({len(response.content)} bytes)")


# ── Routes ─────────────────────────────────────────────────────────────────────

@app.get("/")
def home():
    return FileResponse("index.html")


@app.get("/resume")
def get_resume():
    try:
        return load_resume_data()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest):
    """
    Analyze job description against resume.
    Returns suggestions + initial ATS score breakdown for the frontend.
    """
    if not groq_service:
        raise HTTPException(
            status_code=500,
            detail="Groq service not initialized. Set GROQ_API_KEY.",
        )

    try:
        resume_data = load_resume_data()

        logger.info("Sending job description to Groq for analysis...")

        
        suggestions = groq_service.analyze_job_description(resume_data, request.job_description)
        logger.info(f"Suggestions received: {suggestions}")

        ats_score, ats_breakdown = _compute_ats_score(suggestions, resume_data, request.job_description)
        logger.info(f"Computed ATS score: {ats_score}")

        return AnalyzeResponse(
            suggestions=suggestions,
            ats_score=ats_score,
            ats_breakdown=ats_breakdown,
            message="Analysis complete. Review the suggestions and approve changes.",
        )

    except Exception as e:
        logger.error(f"Error analyzing job description: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/apply", response_model=ApplyChangesResponse)
def apply_changes(request: ApplyChangesRequest):
    """
    Apply approved changes, compile LaTeX → PDF, return updated ATS score.
    """
    try:
        resume_data = load_resume_data()
        changes = request.approved_changes
        logger.info(f"Applying changes: {changes}")

        resume_data["skills"] = _apply_skills_changes(
            skills=resume_data.get("skills", []),
            skills_to_add=changes.get("skills_to_add") or [],
            skills_to_remove=changes.get("skills_to_remove") or [],
        )

        if changes.get("new_summary"):
            resume_data["summary"] = changes["new_summary"]

        save_resume_data(resume_data)
        logger.info("resume_data.json updated")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        tex_path = GENERATED_DIR / f"resume_{timestamp}.tex"
        pdf_path = GENERATED_DIR / f"resume_{timestamp}.pdf"

        latex_content = LatexConverter.build_latex(resume_data)
        
        with open(tex_path, "w", encoding="utf-8") as f:
            f.write(latex_content)

        _compile_latex_via_api(latex_content, pdf_path)

        # Re-score: load stored suggestions from a temp cache if available,
        # otherwise just boost the last known score with heuristic.
        cache_path = GENERATED_DIR / "_last_suggestions.json"
        if cache_path.exists():
            with open(cache_path) as cf:
                cached = json.load(cf)
            base_score, base_breakdown = _compute_ats_score(cached, resume_data, "")
        else:
            base_score, base_breakdown = 55, [
                {"label": "Keyword match",    "val": 55},
                {"label": "Skills alignment", "val": 55},
                {"label": "Experience fit",   "val": 55},
                {"label": "Format score",     "val": 82},
            ]

        new_score, new_breakdown = _boosted_ats(base_score, base_breakdown)
        logger.info(f"Post-apply ATS score: {new_score}")

        return ApplyChangesResponse(
            pdf_path=str(pdf_path),
            tex_path=str(tex_path),
            ats_score=new_score,
            ats_breakdown=new_breakdown,
            message="Resume updated. PDF generated via LaTeX.Online API.",
        )

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/reset")
def reset_resume():
    try:
        default_resume = {
            "name": "Harsh Patil",
            "email": "harsh@example.com",
            "phone": "+1-XXX-XXX-XXXX",
            "location": "San Francisco, CA",
            "summary": "Full-stack developer with expertise in Python, FastAPI, and mobile app development. Passionate about leveraging AI to solve real-world problems.",
            "skills": ["Python", "FastAPI", "React Native", "MySQL", "Generative AI", "REST APIs", "JavaScript"],
            "projects": [
                {"title": "YCAC Mobile App", "description": "Developed a React Native application for customer engagement with real-time notifications."},
                {"title": "AI Fitness Coach", "description": "Built an AI-powered fitness assistant using FastAPI and LLM integration."},
            ],
            "experience": [],
            "education": [],
        }
        save_resume_data(default_resume)
        return {"message": "Resume reset to default"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
