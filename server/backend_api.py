"""
UET Lahore GraphRAG Backend API
FastAPI server with Neo4j graph database integration
"""
import json
import os
import subprocess
from contextlib import asynccontextmanager
from typing import Optional, List
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from langchain_neo4j import Neo4jGraph, GraphCypherQAChain
from langchain_ollama import ChatOllama
from langchain_core.prompts import PromptTemplate

# ============== CONFIGURATION ==============
NEO4J_URL = os.getenv("NEO4J_URL", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "gemma3:4b")
JSON_DATA_PATH = "uet_departments.json"

# ============== GLOBAL STATE ==============
class AppState:
    def __init__(self):
        self.current_model = DEFAULT_MODEL
        self.llm = None
        self.graph = None
        
    def initialize(self):
        self.llm = ChatOllama(model=self.current_model, temperature=0)
        self.graph = Neo4jGraph(url=NEO4J_URL, username=NEO4J_USER, password=NEO4J_PASSWORD)
        self.graph.refresh_schema()
        
    def change_model(self, model_name: str):
        self.current_model = model_name
        self.llm = ChatOllama(model=model_name, temperature=0)

app_state = AppState()

# ============== PYDANTIC MODELS ==============
class QueryRequest(BaseModel):
    query: str

class ModelChangeRequest(BaseModel):
    model_name: str

class IngestRequest(BaseModel):
    force_clear: bool = False

class MessageResponse(BaseModel):
    status: str
    message: str

class StatsResponse(BaseModel):
    nodes: dict
    relationships: dict
    total_nodes: int
    total_relationships: int

class ModelsResponse(BaseModel):
    available_models: List[str]
    current_model: str

# ============== PROMPTS ==============
CYPHER_GENERATION_PROMPT = PromptTemplate(
    input_variables=["schema", "question"],
    template="""Generate a Neo4j Cypher query.

SCHEMA:
{schema}

RULES - FOLLOW EXACTLY:
1. Use WHERE toLower(x.name) CONTAINS 'keyword' for matching
2. Never use ? or str() or CONTAINS() as a function
3. Use OPTIONAL MATCH for optional relationships
4. LIMIT 15

PATTERNS:

Find programs by department:
MATCH (d:Department)-[:OFFERS]->(p:Program) WHERE toLower(d.name) CONTAINS 'electrical' RETURN d.name as department, collect(p.name) as programs

Find faculty by department:
MATCH (d:Department)-[:HAS_FACULTY]->(f:Faculty) WHERE toLower(d.name) CONTAINS 'computer' RETURN d.name as department, f.name as faculty, f.rank as rank LIMIT 15

Find department info:
MATCH (d:Department) WHERE toLower(d.name) CONTAINS 'civil' RETURN d.name as department, d.description as description

Find all departments:
MATCH (d:Department) RETURN d.name as department LIMIT 30

Find eligibility:
MATCH (d:Department)-[:HAS_ELIGIBILITY]->(e:Eligibility) WHERE toLower(d.name) CONTAINS 'mechanical' RETURN d.name as department, e.criteria as eligibility

Find which department offers a program:
MATCH (d:Department)-[:OFFERS]->(p:Program) WHERE toLower(p.name) CONTAINS 'artificial intelligence' RETURN d.name as department, p.name as program

QUESTION: {question}

Cypher:"""
)

CYPHER_QA_PROMPT = PromptTemplate(
    input_variables=["context", "question"],
    template="""You are a helpful university assistant for UET Lahore.
Use the following data from the knowledge graph to answer the question.
If the data is empty or doesn't help, say you don't have that specific information.

DATA FROM GRAPH:
{context}

QUESTION: {question}

Provide a helpful, natural response:"""
)

# ============== LIFESPAN ==============
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("🚀 Initializing UET GraphRAG Backend...")
    try:
        app_state.initialize()
        print(f"✅ Connected to Neo4j at {NEO4J_URL}")
        print(f"✅ Using model: {app_state.current_model}")
    except Exception as e:
        print(f"⚠️ Initialization warning: {e}")
    yield
    print("👋 Shutting down...")

# ============== APP SETUP ==============
app = FastAPI(
    title="UET Lahore GraphRAG API",
    description="Knowledge Graph powered Q&A for UET Lahore",
    version="2.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============== HELPER FUNCTIONS ==============
def get_db_stats() -> dict:
    """Get database statistics"""
    try:
        nodes = app_state.graph.query("""
            MATCH (n) 
            RETURN labels(n)[0] as label, count(n) as count 
            ORDER BY count DESC
        """)
        
        rels = app_state.graph.query("""
            MATCH ()-[r]->() 
            RETURN type(r) as type, count(r) as count 
            ORDER BY count DESC
        """)
        
        node_dict = {item['label']: item['count'] for item in nodes}
        rel_dict = {item['type']: item['count'] for item in rels}
        
        return {
            "nodes": node_dict,
            "relationships": rel_dict,
            "total_nodes": sum(node_dict.values()),
            "total_relationships": sum(rel_dict.values())
        }
    except:
        return {"nodes": {}, "relationships": {}, "total_nodes": 0, "total_relationships": 0}

def is_db_populated() -> bool:
    """Check if database has data"""
    try:
        result = app_state.graph.query("MATCH (n) RETURN count(n) as count LIMIT 1")
        return result[0]['count'] > 0
    except:
        return False

def get_available_models() -> List[str]:
    """Get list of available Ollama models"""
    try:
        result = subprocess.run(['ollama', 'list'], capture_output=True, text=True)
        lines = result.stdout.strip().split('\n')[1:]  # Skip header
        models = []
        for line in lines:
            if line.strip():
                model_name = line.split()[0]
                models.append(model_name)
        return models if models else [DEFAULT_MODEL]
    except:
        return [DEFAULT_MODEL]

def try_direct_query(question: str) -> Optional[str]:
    """Try direct Cypher queries for common question patterns"""
    q = question.lower()
    
    dept_keywords = {
        "electrical": "electrical", "computer science": "computer science",
        "mechanical": "mechanical", "civil": "civil", "architecture": "architecture",
        "chemical": "chemical", "mining": "mining", "physics": "physics",
        "mathematics": "math", "environmental": "environmental", "petroleum": "petroleum",
        "transportation": "transportation", "data": "data", "polymer": "polymer"
    }
    
    # Programs query
    if any(word in q for word in ["program", "offer", "degree", "course", "m.sc", "phd", "m.phil"]):
        for keyword, search in dept_keywords.items():
            if keyword in q:
                result = app_state.graph.query(f"""
                    MATCH (d:Department)-[:OFFERS]->(p:Program) 
                    WHERE toLower(d.name) CONTAINS '{search}'
                    RETURN d.name as department, collect(p.name) as programs
                """)
                if result:
                    return str(result)
    
    # Faculty query
    if any(word in q for word in ["faculty", "dean", "chairman", "chairperson", "professor"]):
        for keyword, search in dept_keywords.items():
            if keyword in q:
                result = app_state.graph.query(f"""
                    MATCH (d:Department)-[:HAS_FACULTY]->(f:Faculty) 
                    WHERE toLower(d.name) CONTAINS '{search}'
                    RETURN d.name as department, f.name as faculty, f.rank as rank
                """)
                if result:
                    return str(result)
    
    # Which department offers X
    if "which department" in q or "what department" in q:
        programs = ["artificial intelligence", "data science", "mining", "polymer", "disaster", "environmental", "safety"]
        for prog in programs:
            if prog in q:
                result = app_state.graph.query(f"""
                    MATCH (d:Department)-[:OFFERS]->(p:Program) 
                    WHERE toLower(p.name) CONTAINS '{prog}'
                    RETURN d.name as department, p.name as program
                """)
                if result:
                    return str(result)
    
    # Eligibility query
    if any(word in q for word in ["eligib", "criteria", "requirement", "apply"]):
        for keyword, search in dept_keywords.items():
            if keyword in q:
                result = app_state.graph.query(f"""
                    MATCH (d:Department)-[:HAS_ELIGIBILITY]->(e:Eligibility) 
                    WHERE toLower(d.name) CONTAINS '{search}'
                    RETURN d.name as department, e.criteria as eligibility
                """)
                if result:
                    return str(result)
    
    # PhD query
    if any(word in q for word in ["phd", "ph.d", "doctorate"]):
        for keyword, search in dept_keywords.items():
            if keyword in q:
                result = app_state.graph.query(f"""
                    MATCH (d:Department)-[:OFFERS]->(p:Program) 
                    WHERE toLower(d.name) CONTAINS '{search}' AND toLower(p.name) CONTAINS 'ph'
                    RETURN d.name as department, p.name as program
                """)
                if result:
                    return str(result)
    
    return None

def get_fallback_data(question: str) -> str:
    """Get fallback data for failed queries"""
    q = question.lower()
    
    dept_keywords = ["electrical", "computer", "mechanical", "civil", "architecture", 
                     "chemical", "mining", "physics", "math", "environmental", 
                     "petroleum", "transportation", "data", "polymer", "business"]
    
    for dept in dept_keywords:
        if dept in q:
            try:
                result = app_state.graph.query(f"""
                    MATCH (d:Department) 
                    WHERE toLower(d.name) CONTAINS '{dept}'
                    OPTIONAL MATCH (d)-[:OFFERS]->(p:Program)
                    OPTIONAL MATCH (d)-[:HAS_FACULTY]->(f:Faculty)
                    RETURN d.name as department, d.description as description, 
                           collect(DISTINCT p.name)[0..5] as programs,
                           collect(DISTINCT f.name)[0..5] as faculty
                """)
                if result:
                    return str(result)
            except:
                pass
    
    return ""

# ============== API ENDPOINTS ==============

@app.get("/")
async def root():
    """Health check endpoint"""
    return {"status": "online", "service": "UET GraphRAG API", "version": "2.0.0"}

@app.get("/health")
async def health_check():
    """Detailed health check"""
    db_connected = False
    try:
        app_state.graph.query("RETURN 1")
        db_connected = True
    except:
        pass
    
    return {
        "status": "healthy" if db_connected else "degraded",
        "neo4j_connected": db_connected,
        "current_model": app_state.current_model
    }

@app.get("/stats", response_model=StatsResponse)
async def get_stats():
    """Get database statistics"""
    stats = get_db_stats()
    return StatsResponse(**stats)

@app.get("/models", response_model=ModelsResponse)
async def get_models():
    """Get available and current models"""
    return ModelsResponse(
        available_models=get_available_models(),
        current_model=app_state.current_model
    )

@app.post("/models/change", response_model=MessageResponse)
async def change_model(request: ModelChangeRequest):
    """Change the current LLM model"""
    try:
        available = get_available_models()
        if request.model_name not in available:
            raise HTTPException(status_code=400, detail=f"Model '{request.model_name}' not available")
        
        app_state.change_model(request.model_name)
        return MessageResponse(
            status="success",
            message=f"Model changed to {request.model_name}"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/db/check")
async def check_database():
    """Check if database has data"""
    populated = is_db_populated()
    stats = get_db_stats() if populated else None
    return {
        "has_data": populated,
        "stats": stats
    }

@app.post("/db/clear", response_model=MessageResponse)
async def clear_database():
    """Clear all data from the database"""
    try:
        app_state.graph.query("MATCH (n) DETACH DELETE n")
        return MessageResponse(status="success", message="Database cleared successfully")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/ingest", response_model=MessageResponse)
async def ingest_data(request: IngestRequest = IngestRequest()):
    """Ingest data from JSON file"""
    try:
        # Check if data exists
        if is_db_populated() and not request.force_clear:
            return MessageResponse(
                status="exists",
                message="Database already has data. Use force_clear=true to overwrite."
            )
        
        # Clear if force_clear
        if request.force_clear:
            app_state.graph.query("MATCH (n) DETACH DELETE n")
            print("🗑️ Database cleared")
        
        # Load JSON data
        if not os.path.exists(JSON_DATA_PATH):
            raise HTTPException(status_code=404, detail=f"{JSON_DATA_PATH} not found")
        
        with open(JSON_DATA_PATH, 'r', encoding='utf-8') as f:
            departments = json.load(f)
        
        # Create constraints
        constraints = [
            "CREATE CONSTRAINT IF NOT EXISTS FOR (d:Department) REQUIRE d.name IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (p:Program) REQUIRE p.name IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (f:Faculty) REQUIRE f.name IS UNIQUE",
        ]
        for c in constraints:
            try:
                app_state.graph.query(c)
            except:
                pass
        
        # Create University node
        app_state.graph.query("""
            MERGE (u:University {name: "UET Lahore"})
            SET u.fullName = "University of Engineering and Technology, Lahore"
        """)
        
        # Process departments
        for dept_data in departments:
            dept_name = dept_data.get("department", "")
            if not dept_name:
                continue
            
            intro = (dept_data.get("introduction") or "").replace('"', '\\"').replace("'", "\\'")[:500]
            
            # Create Department
            app_state.graph.query(f"""
                MERGE (d:Department {{name: "{dept_name}"}})
                SET d.description = "{intro}"
                WITH d
                MATCH (u:University {{name: "UET Lahore"}})
                MERGE (u)-[:HAS_DEPARTMENT]->(d)
            """)
            
            # Create Programs
            for prog in dept_data.get("offered_programs", []):
                prog_clean = prog.replace('"', '\\"').replace("'", "\\'")
                app_state.graph.query(f"""
                    MERGE (p:Program {{name: "{prog_clean}"}})
                    WITH p
                    MATCH (d:Department {{name: "{dept_name}"}})
                    MERGE (d)-[:OFFERS]->(p)
                """)
            
            # Create Faculty
            faculty = dept_data.get("faculty_members", {})
            for rank, members in faculty.items():
                for member in members:
                    member_clean = member.replace('"', '\\"').replace("'", "\\'")
                    rank_clean = rank.replace("_", " ").title()
                    app_state.graph.query(f"""
                        MERGE (f:Faculty {{name: "{member_clean}"}})
                        SET f.rank = "{rank_clean}"
                        WITH f
                        MATCH (d:Department {{name: "{dept_name}"}})
                        MERGE (d)-[:HAS_FACULTY]->(f)
                    """)
            
            # Create Eligibility
            for i, criteria in enumerate(dept_data.get("eligibility_criteria", [])):
                criteria_clean = criteria.replace('"', '\\"').replace("'", "\\'")[:300]
                app_state.graph.query(f"""
                    MERGE (e:Eligibility {{id: "{dept_name}_{i}"}})
                    SET e.criteria = "{criteria_clean}"
                    WITH e
                    MATCH (d:Department {{name: "{dept_name}"}})
                    MERGE (d)-[:HAS_ELIGIBILITY]->(e)
                """)
        
        app_state.graph.refresh_schema()
        
        return MessageResponse(
            status="success",
            message=f"Successfully ingested {len(departments)} departments"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/ask")
async def ask_question(request: QueryRequest):
    """Ask a question about UET Lahore"""
    try:
        question = request.query
        
        # Check for out-of-scope questions
        out_of_scope_keywords = ["fee", "hostel", "transport", "bus", "admission date", "last date", "entry test"]
        if any(kw in question.lower() for kw in out_of_scope_keywords):
            return {
                "answer": "I'm a departmental assistant and can only help with questions about departments, programs, faculty, and eligibility. For fees, hostels, transport, and admission dates, please visit the official UET website.",
                "source": "scope_check"
            }
        
        # Try direct query first
        direct_result = try_direct_query(question)
        if direct_result:
            format_prompt = f"""Based on this data from UET Lahore knowledge graph, answer naturally:
DATA: {direct_result}
QUESTION: {question}
Answer:"""
            answer = app_state.llm.invoke(format_prompt).content
            return {"answer": answer, "source": "direct_query"}
        
        # Use GraphCypherQAChain
        try:
            qa_chain = GraphCypherQAChain.from_llm(
                llm=app_state.llm,
                graph=app_state.graph,
                cypher_prompt=CYPHER_GENERATION_PROMPT,
                qa_prompt=CYPHER_QA_PROMPT,
                verbose=False,
                allow_dangerous_requests=True,
                return_intermediate_steps=True,
                top_k=15
            )
            
            result = qa_chain.invoke({"query": question})
            answer = result.get('result', '')
            
            # Check if answer is unhelpful
            unhelpful = ["don't know", "no information", "cannot find", "not found", "empty", "doesn't contain"]
            if any(phrase in answer.lower() for phrase in unhelpful) or len(answer.strip()) < 20:
                fallback = get_fallback_data(question)
                if fallback:
                    format_prompt = f"""Based on this data, answer the question:
DATA: {fallback}
QUESTION: {question}
Answer:"""
                    answer = app_state.llm.invoke(format_prompt).content
                    return {"answer": answer, "source": "fallback"}
            
            return {"answer": answer, "source": "qa_chain"}
            
        except Exception as chain_error:
            # Fallback on chain error
            fallback = get_fallback_data(question)
            if fallback:
                format_prompt = f"""Based on this data, answer:
DATA: {fallback}
QUESTION: {question}
Answer:"""
                answer = app_state.llm.invoke(format_prompt).content
                return {"answer": answer, "source": "fallback"}
            
            return {
                "answer": "I apologize, but I couldn't retrieve that information. Please try rephrasing your question.",
                "source": "error"
            }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/schema")
async def get_schema():
    """Get current graph schema"""
    try:
        app_state.graph.refresh_schema()
        return {"schema": app_state.graph.schema}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============== MAIN ==============
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
