# UET Lahore GraphRAG

A Knowledge Graph powered Q&A system for University of Engineering & Technology, Lahore using GraphRAG (Graph Retrieval Augmented Generation).

## 🚀 Features

- **Knowledge Graph**: Neo4j-based graph database storing departments, programs, faculty, and eligibility information
- **GraphRAG**: Combines graph database queries with LLM for accurate answers
- **Model Selection**: Switch between available Ollama models
- **Interactive UI**: Streamlit-based frontend with real-time statistics
- **Smart Fallback**: Multiple query strategies for reliable answers

## 📁 Project Structure

```
graph_rag/
├── server/
│   ├── backend_api.py       # FastAPI backend with GraphRAG logic
│   ├── uet_departments.json # Source data
│   ├── DataSet.pdf          # Test questions
│   └── UET_lahore_Document.pdf
├── client/
│   └── frontend_app.py      # Streamlit frontend
├── .gitignore
├── requirements.txt
└── README.md
```

## 🛠️ Prerequisites

- Python 3.10+
- Neo4j Database (running on localhost:7687)
- Ollama with gemma3:4b or other models

## 📦 Installation

1. **Clone the repository**
   ```bash
   git clone <repo-url>
   cd graph_rag
   ```

2. **Create virtual environment**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate  # Windows
   # or
   source .venv/bin/activate  # Linux/Mac
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Start Neo4j**
   - Ensure Neo4j is running on `bolt://localhost:7687`
   - Default credentials: `neo4j` / `your_password`

5. **Start Ollama**
   ```bash
   ollama run gemma3:4b
   ```

## 🚀 Running the Application

1. **Start the Backend**
   ```bash
   cd server
   python backend_api.py
   # or
   uvicorn backend_api:app --reload --host 0.0.0.0 --port 8000
   ```

2. **Start the Frontend**
   ```bash
   cd client
   streamlit run frontend_app.py
   ```

3. **Open in browser**
   - Frontend: http://localhost:8501
   - API Docs: http://localhost:8000/docs

## 📡 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Health check |
| `/health` | GET | Detailed health status |
| `/stats` | GET | Database statistics |
| `/models` | GET | Available & current models |
| `/models/change` | POST | Change LLM model |
| `/db/check` | GET | Check if database has data |
| `/db/clear` | POST | Clear all data |
| `/ingest` | POST | Load data from JSON |
| `/ask` | POST | Ask a question |
| `/schema` | GET | Get graph schema |

## 💬 Example Questions

- "What programs does Electrical Engineering offer?"
- "Who is the Dean of Mechanical Engineering?"
- "Which department offers M.Sc. Artificial Intelligence?"
- "What are the eligibility criteria for Data Science?"
- "Does Architecture department offer PhD?"

## 🔧 Configuration

Environment variables:
- `NEO4J_URL`: Neo4j connection URL (default: `bolt://localhost:7687`)
- `NEO4J_USER`: Neo4j username (default: `neo4j`)
- `NEO4J_PASSWORD`: Neo4j password (default: `password`)
- `DEFAULT_MODEL`: Default Ollama model (default: `gemma3:4b`)

## 📊 Graph Schema

**Nodes:**
- `University` - UET Lahore
- `Department` - Academic departments
- `Program` - Degree programs (PhD, MSc, etc.)
- `Faculty` - Faculty members with ranks
- `Eligibility` - Eligibility criteria

**Relationships:**
- `(:University)-[:HAS_DEPARTMENT]->(:Department)`
- `(:Department)-[:OFFERS]->(:Program)`
- `(:Department)-[:HAS_FACULTY]->(:Faculty)`
- `(:Department)-[:HAS_ELIGIBILITY]->(:Eligibility)`

## � Test Results

Tested with questions from the UET Lahore Dataset (DataSet.pdf):

| # | Question | Status | Answer |
|---|----------|--------|--------|
| Q1 | List all programs offered by Electrical Engineering | ✅ **Perfect** | B.Sc. Electrical, Ph.D., M.Sc., M.Sc. AI |
| Q2 | Eligibility for M.Sc. Data Science with CS background | ✅ Good | Provides relevant eligibility info |
| Q3 | Who is the Dean of Mechanical Engineering? | ✅ **Perfect** | Dr. Tauseef Aized Khan |
| Q4 | Does Architecture offer PhD? | ✅ **Perfect** | Yes, Ph.D. in Architecture |
| Q5 | Eligibility for M.Phil Environmental Sciences | ✅ **Perfect** | Lists all criteria correctly |
| Q6 | Which department offers M.Sc. Mining Engineering? | ✅ **Perfect** | Department of Mining Engineering |
| Q7 | Executive MBA professional experience requirement | ✅ **Perfect** | 3 years professional experience |
| Q8 | Is there a Transportation Engineering department? | ✅ **Perfect** | Yes, found the department |
| Q9 | Faculty in Mathematics department | ⚠️ No data | Source JSON has empty faculty list |
| Q10 | Which dept offers M.Sc. Artificial Intelligence? | ✅ **Perfect** | Electrical Engineering |
| Q11 | Is Geological Engineering a separate department? | ✅ Good | Confirms separate department |
| Q12 | Chemical Engineering safety programs | ✅ **Perfect** | M.Sc. Safety, Health & Environment |
| Q13 | Which dept offers M.Sc. Disaster Management? | ✅ **Perfect** | City & Regional Planning |
| Q14 | Can Physics graduate apply for M.Phil Polymer Science? | ⚠️ Limited | Source lacks eligibility data |

**Success Rate: 12/14 questions answered correctly (86%)**

> Note: The 2 questions with limited answers are due to missing data in the source JSON, not system issues.

## �📝 License

Implemented By: Adeel-308
MIT License
