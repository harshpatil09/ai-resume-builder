# Resume Tailor AI

An intelligent resume tailoring application that analyzes job descriptions and suggests resume optimizations using Groq LLM.

## 🎯 Features

- **Job Description Analysis**: Uses Groq's LLM to analyze job descriptions
- **Smart Suggestions**: Get actionable recommendations to tailor your resume
- **User Review**: Always review and approve changes before applying
- **PDF Generation**: Automatically generates optimized PDF resume
- **Simple Architecture**: No RAG, Vector DB, or complex pipelines

## 📊 Project Flow

```
Job Description → Groq Analysis → Extract Skills/Keywords → 
Compare with Resume → Show Suggestions → User Approval → 
Update Data → Render LaTeX → Generate PDF
```

## 🛠 Tech Stack

**Backend:**
- FastAPI
- Groq API
- Jinja2 (for LaTeX templating)
- pdflatex (for PDF generation)

**Frontend:**
- HTML5 + Bootstrap 5
- Vanilla JavaScript

## 📁 Folder Structure

```
resume-tailor/
├── app.py                      # FastAPI backend
├── groq_service.py             # Groq API integration
├── resume_data.json            # Current resume data
├── index.html                  # Frontend UI
├── templates/
│   └── resume.tex             # LaTeX template with Jinja2
├── generated/
│   ├── updated_resume.tex     # Generated LaTeX
│   └── updated_resume.pdf     # Generated PDF
├── requirements.txt            # Python dependencies
├── .env.example               # Environment variables template
└── README.md                  # This file
```

## 🚀 Getting Started

### Prerequisites

- Python 3.8+
- Groq API Key (get it from [console.groq.com](https://console.groq.com))
- TeX Live or MiKTeX installed (for PDF generation)

### Installation

#### 1. Install Python Dependencies

```bash
pip install -r requirements.txt
```

#### 2. Install TeX Live (for PDF generation)

**Windows (using Chocolatey):**
```bash
choco install miktex
```

**Ubuntu/Debian:**
```bash
sudo apt-get install texlive-full
```

**macOS (using Homebrew):**
```bash
brew install basictex
```

#### 3. Set Environment Variables

Create a `.env` file in the project root:

```bash
cp .env.example .env
# Edit .env and add your Groq API key
GROQ_API_KEY=your_api_key_here
```

### 4. Run the Application

```bash
python app.py
```

The application will start on `http://localhost:8000`

Open `index.html` in your browser to access the UI.

## 📚 API Endpoints

### GET `/`
Returns API information and available endpoints.

### GET `/resume`
Returns current resume data in JSON format.

**Response:**
```json
{
  "name": "Harsh Patil",
  "email": "harsh@example.com",
  "skills": ["Python", "FastAPI", "React Native"],
  "projects": [...],
  "experience": [...],
  "education": [...]
}
```

### POST `/analyze`
Analyzes a job description and returns suggested changes.

**Request:**
```json
{
  "job_description": "We are looking for a Python developer with..."
}
```

**Response:**
```json
{
  "suggestions": {
    "skills_to_add": ["Docker", "Kubernetes"],
    "skills_to_remove": [],
    "projects_to_highlight": ["AI Fitness Coach"],
    "summary_changes": "Highlight backend API development and AI experience.",
    "experience_keywords": ["microservices", "scalability"],
    "analysis": "The job requires strong backend skills and AI experience..."
  },
  "message": "Analysis complete. Review the suggestions and approve changes."
}
```

### POST `/apply`
Applies approved changes and generates PDF.

**Request:**
```json
{
  "approved_changes": {
    "skills_to_add": ["Docker"],
    "skills_to_remove": [],
    "projects_to_highlight": ["AI Fitness Coach"],
    "new_summary": "Full-stack developer with expertise in..."
  }
}
```

**Response:**
```json
{
  "pdf_path": "/generated/updated_resume.pdf",
  "tex_path": "/generated/updated_resume.tex",
  "message": "Resume updated successfully! PDF generated."
}
```

### POST `/reset`
Resets resume to default state.

## 📝 How It Works

### 1. Store Resume Data
Resume is stored in `resume_data.json` to keep it separate from templates.

### 2. Analyze with Groq
When you submit a job description, the backend sends both your resume and JD to Groq's LLM which analyzes and suggests changes.

### 3. Review Changes
The UI displays all suggested changes (skills to add/remove, projects to highlight, summary updates) for your approval.

### 4. Update Resume
Once approved, the resume data is updated and saved.

### 5. Generate PDF
The updated data is rendered using a Jinja2-powered LaTeX template and compiled to PDF.

## 🔧 Customization

### Update Resume Data
Edit `resume_data.json` to update your resume information.

### Customize LaTeX Template
Edit `templates/resume.tex` to change the resume layout and styling.

### Modify Groq Prompt
Edit the `analyze_job_description()` method in `groq_service.py` to change how suggestions are generated.

## 🐛 Troubleshooting

### "GROQ_API_KEY environment variable not set"
- Make sure you've created the `.env` file with your Groq API key
- Or set the environment variable: `export GROQ_API_KEY=your_key`

### "pdflatex not found"
- Install TeX Live (see prerequisites)
- On Windows with MiKTeX, ensure pdflatex is in PATH

### CORS errors in browser
- The API already has CORS enabled for all origins
- Make sure the backend is running at `http://localhost:8000`

### JSON parsing errors from Groq
- Check your Groq API key is valid
- Ensure your job description is clear and detailed

## 📄 Example Usage

1. **Paste a job description** from a job posting
2. **Click "Analyze"** to get suggestions
3. **Review the changes** - skills to add, projects to highlight, etc.
4. **Approve changes** to apply them and generate PDF
5. **Download** your tailored resume as PDF

## 🎓 Learning Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Groq API Documentation](https://console.groq.com/docs)
- [Jinja2 Documentation](https://jinja.palletsprojects.com/)
- [LaTeX Basics](https://www.overleaf.com/learn/latex)

## 📝 Notes

- Resume data is persisted in `resume_data.json`
- Generated files are saved in the `generated/` directory
- The application logs all operations for debugging
- Changes are always reviewed by the user before applying

## 🤝 Contributing

Feel free to submit issues and enhancement requests!

## 📄 License

MIT License - feel free to use this project for personal or commercial use.

---

**Happy resume tailoring! 🚀**
