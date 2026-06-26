class LatexConverter:
    
    @staticmethod
    def escape(text: str) -> str:
        """Escape special LaTeX characters."""
        if not isinstance(text, str):
            text = str(text)
        replacements = {
            '\\': r'\textbackslash{}',  # Must be first to avoid double-escaping
            '&':  r'\&',
            '%':  r'\%',
            '$':  r'\$',
            '#':  r'\#',
            '_':  r'\_',
            '{':  r'\{',
            '}':  r'\}',
            '~':  r'\textasciitilde{}',
            '^':  r'\^{}',
        }
        for char, replacement in replacements.items():
            text = text.replace(char, replacement)
        return text

    @staticmethod
    def _build_projects(projects: list, escape) -> str:
        projects_tex = ""
        for p in projects:
            title = escape(p.get("title", ""))
            techs = escape(", ".join(p.get("technologies", [])))
            desc  = escape(p.get("description", ""))
            projects_tex += rf"""
\textbf{{{title}}}

\textit{{{techs}}}

{desc}

\vspace{{6pt}}
"""
        return projects_tex

    @staticmethod
    def _build_experience(experience: list, escape) -> str:
        experience_tex = ""
        for e in experience:
            company  = escape(e.get("company", ""))
            period   = escape(e.get("period", ""))
            location = escape(e.get("location", ""))
            role     = escape(e.get("role", ""))
            bullets  = "\n".join(
                f"  \\item {escape(b)}" for b in e.get("bullets", [])
            )
            experience_tex += rf"""
\resumeSubheading{{{company}}}{{{period}}}{{{role}}}{{{location}}}

\begin{{itemize}}
{bullets}
\end{{itemize}}
"""
        return experience_tex

    @staticmethod
    def _build_education(education: list, escape) -> str:
        education_tex = ""
        for ed in education:
            institution = escape(ed.get("institution", ""))
            period      = escape(ed.get("period", ""))
            degree      = escape(ed.get("degree", ""))
            grade       = escape(ed.get("grade", ""))
            education_tex += rf"""
\resumeSubheading{{{institution}}}{{{period}}}{{{degree}}}{{{grade}}}
"""
        return education_tex

    @classmethod
    def build_latex(cls, resume_data: dict) -> str:
        """Build LaTeX resume string directly from resume data dict."""
        escape = cls.escape

        name     = escape(resume_data.get("name", ""))
        email    = escape(resume_data.get("email", ""))
        phone    = escape(resume_data.get("phone", ""))
        location = escape(resume_data.get("location", ""))
        summary  = escape(resume_data.get("summary", ""))
        linkedin = resume_data.get("linkedin", "")
        github   = resume_data.get("github", "")

        # Skills grouped by category
        skills = resume_data.get("skills", {})
        if isinstance(skills, list):
            # Flat list fallback
            skills_tex = rf"\textbf{{Skills:}} {escape(', '.join(skills))}"
        else:
            # Dict of category -> [skill, ...]
            skills_lines = []
            for category, items in skills.items():
                joined = escape(", ".join(items))
                skills_lines.append(rf"\textbf{{{escape(category)}:}} {joined}")
            skills_tex = r" \\" + "\n\n".join(skills_lines)

        projects_tex   = cls._build_projects(resume_data.get("projects", []), escape)
        experience_tex = cls._build_experience(resume_data.get("experience", []), escape)
        education_tex  = cls._build_education(resume_data.get("education", []), escape)

        publications = resume_data.get("publications", [])
        publications_tex = ""
        if publications:
            pub_items = "\n".join(
                rf"\textbf{{{escape(p.get('title', ''))}}} \\ {escape(p.get('journal', ''))}, {escape(str(p.get('year', '')))}"
                for p in publications
            )
            publications_tex = rf"""
\section{{Publications}}
{pub_items}
"""

        leadership = resume_data.get("leadership", [])
        leadership_tex = ""
        if leadership:
            items = "\n".join(f"  \\item {escape(l)}" for l in leadership)
            leadership_tex = rf"""
\section{{Leadership \& Achievements}}
\begin{{itemize}}
{items}
\end{{itemize}}
"""

        return rf"""\documentclass[letterpaper,10pt]{{article}}

\usepackage[margin=0.55in]{{geometry}}
\usepackage[hidelinks]{{hyperref}}
\usepackage{{titlesec}}
\usepackage{{enumitem}}
\usepackage{{xcolor}}
\usepackage{{tabularx}}
\usepackage{{array}}
\usepackage{{multicol}}
\usepackage{{fontawesome5}}

\pagestyle{{empty}}
\setlength{{\parindent}}{{0pt}}
\setlength{{\parskip}}{{0pt}}

\titleformat{{\section}}{{\large\bfseries}}{{}}{{0em}}{{}}[\titlerule]
\titlespacing{{\section}}{{0pt}}{{8pt}}{{4pt}}

\setlist[itemize]{{leftmargin=12pt,itemsep=2pt,topsep=2pt}}

\newcommand{{\resumeSubheading}}[4]{{
\textbf{{#1}} \hfill #2\\
\textit{{#3}} \hfill \textit{{#4}}
}}

\begin{{document}}

\begin{{center}}
{{\LARGE \textbf{{{name}}}}}

\vspace{{4pt}}
Software Engineer

\vspace{{6pt}}
{location} \textbar\ {phone} \textbar\ {email}

\vspace{{4pt}}
\href{{{linkedin}}}{{LinkedIn}} \hspace{{10pt}} \textbar \hspace{{10pt}} \href{{{github}}}{{GitHub}}
\end{{center}}

\section{{Professional Summary}}
{summary}

\section{{Technical Expertise}}
{skills_tex}

\section{{Professional Experience}}
{experience_tex}

\section{{Projects Implemented}}
{projects_tex}
{publications_tex}
{leadership_tex}
\section{{Education}}
{education_tex}

\end{{document}}
"""