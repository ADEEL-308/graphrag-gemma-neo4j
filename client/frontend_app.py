"""
UET Lahore GraphRAG Frontend
Streamlit application for interacting with the GraphRAG system
"""
import streamlit as st
import requests
import time

# ============== CONFIGURATION ==============
API_BASE = "http://localhost:8000"

# ============== PAGE CONFIG ==============
st.set_page_config(
    page_title="UET Lahore Assistant",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============== CUSTOM CSS ==============
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1E3A8A;
        text-align: center;
        margin-bottom: 1rem;
    }
    .sub-header {
        font-size: 1rem;
        color: #6B7280;
        text-align: center;
        margin-bottom: 2rem;
    }
    .stat-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        text-align: center;
    }
    .stat-number {
        font-size: 2rem;
        font-weight: bold;
    }
    .stat-label {
        font-size: 0.9rem;
        opacity: 0.9;
    }
    .model-badge {
        background: #10B981;
        color: white;
        padding: 0.25rem 0.75rem;
        border-radius: 20px;
        font-size: 0.85rem;
    }
    .stButton>button {
        width: 100%;
    }
</style>
""", unsafe_allow_html=True)

# ============== HELPER FUNCTIONS ==============
def api_call(endpoint, method="GET", data=None):
    """Make API call with error handling"""
    try:
        url = f"{API_BASE}{endpoint}"
        if method == "GET":
            response = requests.get(url, timeout=30)
        else:
            # Longer timeout for LLM responses
            response = requests.post(url, json=data, timeout=180)
        
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"⚠️ API returned status {response.status_code}: {response.text}")
            return None
    except requests.exceptions.Timeout:
        st.error("⚠️ Request timed out. The model might be slow. Please try again.")
        return None
    except requests.exceptions.ConnectionError:
        st.error("⚠️ Cannot connect to backend. Make sure the server is running.")
        return None
    except Exception as e:
        st.error(f"⚠️ API Error: {str(e)}")
        return None

def get_health():
    """Check backend health"""
    return api_call("/health")

def get_stats():
    """Get database statistics"""
    return api_call("/stats")

def get_models():
    """Get available models"""
    return api_call("/models")

def check_database():
    """Check if database has data"""
    return api_call("/db/check")

def clear_database():
    """Clear database"""
    return api_call("/db/clear", method="POST")

def ingest_data(force_clear=False):
    """Ingest data into database"""
    return api_call("/ingest", method="POST", data={"force_clear": force_clear})

def change_model(model_name):
    """Change the current model"""
    return api_call("/models/change", method="POST", data={"model_name": model_name})

def ask_question(query):
    """Ask a question"""
    return api_call("/ask", method="POST", data={"query": query})

# ============== SIDEBAR ==============
with st.sidebar:
    st.markdown("## ⚙️ System Controls")
    
    # Health Check
    health = get_health()
    if health:
        status_color = "🟢" if health.get("status") == "healthy" else "🟡"
        st.markdown(f"{status_color} **Status:** {health.get('status', 'unknown').title()}")
    else:
        st.markdown("🔴 **Status:** Disconnected")
    
    st.divider()
    
    # Model Selection
    st.markdown("### 🤖 Model Selection")
    models_data = get_models()
    
    if models_data:
        available_models = models_data.get("available_models", [])
        current_model = models_data.get("current_model", "unknown")
        
        st.markdown(f"**Current:** `{current_model}`")
        
        if available_models:
            selected_model = st.selectbox(
                "Switch Model",
                options=available_models,
                index=available_models.index(current_model) if current_model in available_models else 0,
                key="model_selector"
            )
            
            if st.button("🔄 Change Model", key="change_model_btn"):
                if selected_model != current_model:
                    with st.spinner(f"Switching to {selected_model}..."):
                        result = change_model(selected_model)
                        if result and result.get("status") == "success":
                            st.success(f"✅ Switched to {selected_model}")
                            st.rerun()
                        else:
                            st.error("Failed to change model")
                else:
                    st.info("Already using this model")
    
    st.divider()
    
    # Database Controls
    st.markdown("### 🗄️ Database Controls")
    
    db_check = check_database()
    if db_check:
        has_data = db_check.get("has_data", False)
        if has_data:
            st.success("✅ Database has data")
        else:
            st.warning("⚠️ Database is empty")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("📥 Load Data", key="ingest_btn", help="Load data from JSON file"):
            db_check = check_database()
            if db_check and db_check.get("has_data"):
                st.warning("Data already exists. Use 'Rebuild' to overwrite.")
            else:
                with st.spinner("Loading data..."):
                    result = ingest_data(force_clear=False)
                    if result:
                        if result.get("status") == "success":
                            st.success(result.get("message", "Data loaded!"))
                            st.rerun()
                        elif result.get("status") == "exists":
                            st.info(result.get("message"))
                        else:
                            st.error("Failed to load data")
    
    with col2:
        if st.button("🔄 Rebuild", key="rebuild_btn", help="Clear and reload all data"):
            with st.spinner("Rebuilding database..."):
                result = ingest_data(force_clear=True)
                if result and result.get("status") == "success":
                    st.success("Database rebuilt!")
                    st.rerun()
                else:
                    st.error("Rebuild failed")
    
    if st.button("🗑️ Clear Database", key="clear_btn", type="secondary"):
        if st.session_state.get("confirm_clear", False):
            with st.spinner("Clearing..."):
                result = clear_database()
                if result and result.get("status") == "success":
                    st.success("Database cleared!")
                    st.session_state.confirm_clear = False
                    st.rerun()
        else:
            st.session_state.confirm_clear = True
            st.warning("Click again to confirm clearing the database")
    
    st.divider()
    
    # Statistics
    st.markdown("### 📊 Graph Statistics")
    
    stats = get_stats()
    if stats:
        st.metric("Total Nodes", stats.get("total_nodes", 0))
        st.metric("Total Relationships", stats.get("total_relationships", 0))
        
        with st.expander("📋 Node Details"):
            nodes = stats.get("nodes", {})
            for label, count in nodes.items():
                st.markdown(f"- **{label}:** {count}")
        
        with st.expander("🔗 Relationship Details"):
            rels = stats.get("relationships", {})
            for rel_type, count in rels.items():
                st.markdown(f"- **{rel_type}:** {count}")

# ============== MAIN CONTENT ==============
st.markdown('<div class="main-header">🎓 UET Lahore Assistant</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">Knowledge Graph powered Q&A for University of Engineering & Technology, Lahore</div>', unsafe_allow_html=True)

# Statistics Cards
stats = get_stats()
if stats and stats.get("total_nodes", 0) > 0:
    col1, col2, col3, col4 = st.columns(4)
    
    nodes = stats.get("nodes", {})
    
    with col1:
        st.markdown(f"""
        <div class="stat-card">
            <div class="stat-number">{nodes.get('Department', 0)}</div>
            <div class="stat-label">Departments</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown(f"""
        <div class="stat-card">
            <div class="stat-number">{nodes.get('Program', 0)}</div>
            <div class="stat-label">Programs</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown(f"""
        <div class="stat-card">
            <div class="stat-number">{nodes.get('Faculty', 0)}</div>
            <div class="stat-label">Faculty Members</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.markdown(f"""
        <div class="stat-card">
            <div class="stat-number">{stats.get('total_relationships', 0)}</div>
            <div class="stat-label">Relationships</div>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("<br>", unsafe_allow_html=True)

# Chat Interface
st.markdown("### 💬 Ask a Question")

# Initialize chat history and pending question
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_question" not in st.session_state:
    st.session_state.pending_question = None

# Display chat messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Check for pending question from quick actions
pending = st.session_state.pending_question
if pending:
    st.session_state.pending_question = None
    prompt = pending
else:
    prompt = st.chat_input("Ask about UET departments, programs, faculty, or eligibility...")

# Process question
if prompt:
    # Add user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # Get response
    with st.chat_message("assistant"):
        with st.spinner("Analyzing knowledge graph..."):
            response = ask_question(prompt)
            
            if response:
                answer = response.get("answer", "Sorry, I couldn't process that question.")
                source = response.get("source", "unknown")
                
                st.markdown(answer)
                
                # Show source indicator
                source_emoji = {
                    "direct_query": "⚡",
                    "qa_chain": "🔗",
                    "fallback": "🔄",
                    "scope_check": "ℹ️",
                    "error": "⚠️"
                }
                st.caption(f"{source_emoji.get(source, '📝')} Source: {source}")
                
                st.session_state.messages.append({"role": "assistant", "content": answer})
            else:
                error_msg = "Sorry, I couldn't connect to the backend. Please ensure the server is running."
                st.error(error_msg)
                st.session_state.messages.append({"role": "assistant", "content": error_msg})

# Show Quick Questions only if no messages, otherwise show Clear Chat button
if len(st.session_state.messages) == 0:
    # Quick Actions
    st.markdown("### 🚀 Quick Questions")

    col1, col2, col3 = st.columns(3)

    quick_questions = [
        "What programs does Electrical Engineering offer?",
        "Who is the Dean of Mechanical Engineering?",
        "Which department offers M.Sc. Artificial Intelligence?",
        "List all departments at UET Lahore",
        "What are the eligibility criteria for Data Science?",
        "Does Architecture department offer PhD?"
    ]

    for i, question in enumerate(quick_questions):
        col = [col1, col2, col3][i % 3]
        with col:
            if st.button(f"📌 {question[:40]}...", key=f"quick_{i}", help=question):
                st.session_state.pending_question = question
                st.rerun()
else:
    # Show clear chat button
    st.markdown("---")
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        if st.button("🔄 New Conversation", key="clear_chat", use_container_width=True):
            st.session_state.messages = []
            st.session_state.pending_question = None
            st.rerun()

# Footer
st.divider()
st.markdown("""
<div style="text-align: center; color: #6B7280; font-size: 0.85rem;">
    Powered by GraphRAG | Neo4j Knowledge Graph | Ollama LLM
</div>
""", unsafe_allow_html=True)
