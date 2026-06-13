from groq import Groq
import streamlit as st
from datetime import datetime
import io

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="KnowledgeBot",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .stApp { background-color: #f9f9f9; }
    .tag-chip {
        display: inline-block;
        background: #EEEDFE;
        color: #3C3489;
        font-size: 12px;
        padding: 2px 10px;
        border-radius: 99px;
        margin: 2px;
        border: 1px solid #7F77DD44;
    }
    .scope-org  { background:#E6F1FB; color:#0C447C; border:1px solid #378ADD44; }
    .scope-team { background:#E1F5EE; color:#085041; border:1px solid #1D9E7544; }
    .scope-personal { background:#EEEDFE; color:#3C3489; border:1px solid #7F77DD44; }
    .doc-card {
        background: white;
        border: 1px solid #e0e0e0;
        border-radius: 10px;
        padding: 14px 16px;
        margin-bottom: 10px;
    }
    .citation-chip {
        display: inline-block;
        background: #E6F1FB;
        color: #0C447C;
        font-size: 11px;
        padding: 2px 8px;
        border-radius: 4px;
        margin: 2px;
    }
</style>
""", unsafe_allow_html=True)

# ── Default knowledge base docs ───────────────────────────────────────────────
DEFAULT_DOCS = [
    {
        "id": 1,
        "name": "Q3 Engineering Roadmap.pdf",
        "scope": "team",
        "tags": ["roadmap", "engineering", "Q3"],
        "size": "2.4 MB",
        "uploaded_at": "2 days ago",
        "summary": "Q3 engineering priorities including infrastructure upgrades, API v2 launch, and mobile performance improvements.",
        "content": "Q3 Engineering Roadmap: Infrastructure upgrades planned for July. API v2 launching in August with breaking changes documented. Mobile performance target: 40% faster load times. Team headcount growing by 3 engineers.",
    },
    {
        "id": 2,
        "name": "Onboarding Handbook v4.docx",
        "scope": "org",
        "tags": ["onboarding", "HR", "culture"],
        "size": "1.1 MB",
        "uploaded_at": "1 week ago",
        "summary": "Complete guide for new joiners covering culture, tools, processes, and first 90-day expectations.",
        "content": "Onboarding Handbook: Week 1 - set up tools (Slack, Notion, GitHub). Week 2-4 - shadow team meetings. Days 30/60/90 check-ins with manager. Core values: transparency, ownership, curiosity. PTO policy: 25 days annually.",
    },
    {
        "id": 3,
        "name": "Product Principles.pdf",
        "scope": "org",
        "tags": ["product", "strategy", "principles"],
        "size": "890 KB",
        "uploaded_at": "3 weeks ago",
        "summary": "Core product thinking frameworks and decision-making principles used across the product team.",
        "content": "Product Principles: 1) Start with the user problem, not the solution. 2) Ship small, learn fast. 3) Data informs, judgment decides. 4) Say no to preserve focus. 5) Make it simple before making it powerful.",
    },
    {
        "id": 4,
        "name": "Sprint 42 Retro Notes",
        "scope": "team",
        "tags": ["sprint", "retro", "engineering"],
        "size": "24 KB",
        "uploaded_at": "5 days ago",
        "summary": "Retrospective notes covering what went well, blockers encountered, and improvements for next sprint.",
        "content": "Sprint 42 Retro: Went well - deployment pipeline faster, pair programming sessions valuable. Blockers - staging environment was down for 2 days, unclear requirements on auth feature. Next sprint improvements: daily standup moved to 9am, clearer acceptance criteria required before sprint start.",
    },
    {
        "id": 5,
        "name": "Sales Playbook 2024.pdf",
        "scope": "personal",
        "tags": ["sales", "playbook", "2024"],
        "size": "3.2 MB",
        "uploaded_at": "1 month ago",
        "summary": "Personal annotated sales playbook with discovery call scripts, objection handling, and deal qualification criteria.",
        "content": "Sales Playbook: Discovery call script - ask about current pain, team size, budget cycle. Objection handling: price objection -> focus on ROI, timing objection -> offer pilot. Qualification: MEDDIC framework. Average deal cycle: 45 days.",
    },
]

# ── Session state init ────────────────────────────────────────────────────────
if "docs" not in st.session_state:
    st.session_state.docs = DEFAULT_DOCS.copy()
if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "Hi! I'm your workspace knowledge assistant. Ask me anything about your team's documents, request summaries, or dig into specific topics.",
            "time": datetime.now().strftime("%H:%M"),
            "citations": [],
        }
    ]
if "conversation_history" not in st.session_state:
    st.session_state.conversation_history = []


# ── Helpers ───────────────────────────────────────────────────────────────────
def build_system_prompt(docs):
    doc_list = "\n".join(
        f'- "{d["name"]}" (scope: {d["scope"]}, tags: {", ".join(d["tags"])})\n  Content: {d["content"]}'
        for d in docs
    )
    return f"""You are KnowledgeBot, an AI assistant embedded in a company's Slack workspace knowledge base.
You have access to the following documents:

{doc_list}

Answer questions based only on this knowledge base. Reference document names when citing them.
Be conversational, precise, and concise (under 200 words unless a full summary is requested).
Support follow-up questions using prior conversation context."""

def get_ai_response(user_input, docs, history):
    api_key = st.session_state.get("api_key", "")
    if not api_key:
        return "Please enter your Groq API key in the sidebar.", []

    client = Groq(api_key=api_key)
    messages = [{"role": "system", "content": build_system_prompt(docs)}]
    messages += history
    messages.append({"role": "user", "content": user_input})

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages,
        max_tokens=1000
    )
    reply = response.choices[0].message.content
    cited = [d["name"] for d in docs if d["name"].lower().replace(".pdf","").replace(".docx","") in reply.lower()]
    return reply, cited


def scope_badge(scope):
    labels = {"org": "Organisation", "team": "Team", "personal": "Personal"}
    return f'<span class="tag-chip scope-{scope}">{labels.get(scope, scope)}</span>'


def tag_chips(tags):
    return " ".join(f'<span class="tag-chip">#{t}</span>' for t in tags)


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🧠 KnowledgeBot")
    st.caption("AI workspace knowledge layer")
    st.divider()

    api_key = st.text_input("Anthropic API key", type="password", placeholder="sk-ant-...")
    if api_key:
        st.session_state.api_key = api_key

    st.divider()

    view = st.radio(
        "Navigate",
        ["💬 Ask anything", "📁 Documents", "🏷️ Browse by tag"],
        label_visibility="collapsed",
    )

    st.divider()
    st.markdown("**Scope filter**")
    scope_filter = st.selectbox(
        "Scope",
        ["All", "Personal", "Team", "Organisation"],
        label_visibility="collapsed",
    )
    scope_map = {"All": "all", "Personal": "personal", "Team": "team", "Organisation": "org"}
    active_scope = scope_map[scope_filter]

    st.divider()
    total = len(st.session_state.docs)
    st.metric("Documents indexed", total)

    st.divider()
    st.markdown("**Add a document**")
    uploaded_file = st.file_uploader("Upload PDF / DOCX / TXT", type=["pdf", "docx", "txt"])
    url_input = st.text_input("Or paste a URL", placeholder="https://notion.so/...")
    doc_scope = st.selectbox("Scope", ["team", "personal", "org"])

    if st.button("Ingest & index", use_container_width=True):
        name = uploaded_file.name if uploaded_file else (url_input or "Pasted content")
        if name:
            content = ""
            if uploaded_file:
                try:
                    # TXT files
                    if uploaded_file.name.endswith(".txt"):
                        content = uploaded_file.read().decode("utf-8", errors="ignore")[:5000]

                    # PDF files
                    elif uploaded_file.name.endswith(".pdf"):
                        try:
                            import pypdf
                            pdf_reader = pypdf.PdfReader(io.BytesIO(uploaded_file.read()))
                            content = ""
                            for page in pdf_reader.pages:
                                content += page.extract_text() or ""
                            content = content[:5000]
                        except ImportError:
                            st.warning("Install pypdf to read PDFs: pip install pypdf")
                            content = f"PDF document: {name}. Install pypdf to extract content."

                    # DOCX files
                    elif uploaded_file.name.endswith(".docx"):
                        try:
                            import docx
                            doc_obj = docx.Document(io.BytesIO(uploaded_file.read()))
                            content = "\n".join([para.text for para in doc_obj.paragraphs if para.text.strip()])
                            content = content[:5000]
                        except ImportError:
                            st.warning("Install python-docx to read Word files: pip install python-docx")
                            content = f"Word document: {name}. Install python-docx to extract content."

                except Exception as e:
                    content = f"Could not extract content from {name}: {str(e)}"

            new_doc = {
                "id": len(st.session_state.docs) + 1,
                "name": name,
                "scope": doc_scope,
                "tags": ["new", doc_scope],
                "size": f"{uploaded_file.size // 1024} KB" if uploaded_file else "—",
                "uploaded_at": "just now",
                "summary": content[:200] + "..." if len(content) > 200 else content or "No content extracted.",
                "content": content or f"Document: {name}. No content could be extracted.",
            }
            st.session_state.docs.insert(0, new_doc)
            st.success(f"✅ '{name}' ingested — {len(content)} characters extracted")
            st.rerun()


# ── Filter docs by scope ──────────────────────────────────────────────────────
filtered_docs = (
    st.session_state.docs
    if active_scope == "all"
    else [d for d in st.session_state.docs if d["scope"] == active_scope]
)


# ── Main views ────────────────────────────────────────────────────────────────

# ── Chat view ─────────────────────────────────────────────────────────────────
if view == "💬 Ask anything":
    st.markdown("## Ask anything")
    st.caption(f"{len(st.session_state.docs)} documents indexed · multi-turn conversation enabled")

    # Quick suggestions
    if len(st.session_state.messages) == 1:
        st.markdown("**Try asking:**")
        cols = st.columns(4)
        suggestions = [
            "What are the Q3 engineering priorities?",
            "Summarise the onboarding handbook",
            "What's our product decision framework?",
            "What happened in the last sprint retro?",
        ]
        for i, s in enumerate(suggestions):
            if cols[i % 4].button(s, key=f"sug_{i}", use_container_width=True):
                st.session_state._pending_input = s

    st.divider()

    # Chat history
    for msg in st.session_state.messages:
        role = "user" if msg["role"] == "user" else "assistant"
        avatar = "👤" if role == "user" else "🤖"
        with st.chat_message(role, avatar=avatar):
            st.markdown(msg["content"])
            if msg.get("citations"):
                cited_html = " ".join(f'<span class="citation-chip">📄 {c}</span>' for c in msg["citations"])
                st.markdown(f"**Sources:** {cited_html}", unsafe_allow_html=True)
            st.caption(msg.get("time", ""))

    # Handle pending suggestion click
    pending = st.session_state.pop("_pending_input", None)

    # Chat input
    user_input = st.chat_input("Ask about any document…") or pending

    if user_input:
        # Add user message
        user_msg = {
            "role": "user",
            "content": user_input,
            "time": datetime.now().strftime("%H:%M"),
            "citations": [],
        }
        st.session_state.messages.append(user_msg)

        with st.chat_message("user", avatar="👤"):
            st.markdown(user_input)

        # Get AI response
        with st.chat_message("assistant", avatar="🤖"):
            with st.spinner("Searching knowledge base…"):
                reply, citations = get_ai_response(
                    user_input,
                    st.session_state.docs,
                    st.session_state.conversation_history,
                )
            st.markdown(reply)
            if citations:
                cited_html = " ".join(f'<span class="citation-chip">📄 {c}</span>' for c in citations)
                st.markdown(f"**Sources:** {cited_html}", unsafe_allow_html=True)

        # Save to history
        st.session_state.conversation_history.append({"role": "user", "content": user_input})
        st.session_state.conversation_history.append({"role": "assistant", "content": reply})
        st.session_state.messages.append({
            "role": "assistant",
            "content": reply,
            "time": datetime.now().strftime("%H:%M"),
            "citations": citations,
        })

    if st.button("🗑️ Clear conversation"):
        st.session_state.messages = [st.session_state.messages[0]]
        st.session_state.conversation_history = []
        st.rerun()


# ── Documents view ────────────────────────────────────────────────────────────
elif view == "📁 Documents":
    st.markdown("## Documents")
    search = st.text_input("🔍 Search documents and tags…", placeholder="e.g. onboarding, Q3, sales")

    results = [
        d for d in filtered_docs
        if not search
        or search.lower() in d["name"].lower()
        or any(search.lower() in t for t in d["tags"])
    ]

    st.caption(f"{len(results)} document{'s' if len(results) != 1 else ''} found")
    st.divider()

    if not results:
        st.info("No documents found. Try a different search or upload a new document via the sidebar.")
    else:
        for doc in results:
            with st.expander(f"📄 {doc['name']}  ·  {doc['size']}  ·  uploaded {doc['uploaded_at']}"):
                st.markdown(
                    scope_badge(doc["scope"]) + "  " + tag_chips(doc["tags"]),
                    unsafe_allow_html=True,
                )
                st.markdown(f"**Summary:** {doc['summary']}")
                st.divider()

                # Inline ask section
                question_key = f"q_{doc['id']}"
                answer_key = f"ans_{doc['id']}"

                col1, col2 = st.columns([4, 1])
                with col1:
                    question = st.text_input(
                        "Ask a question about this document",
                        placeholder=f'e.g. "What are the key points in {doc["name"]}?"',
                        key=question_key,
                        label_visibility="collapsed",
                    )
                with col2:
                    ask_clicked = st.button("Ask ↗", key=f"ask_{doc['id']}", use_container_width=True)

                # Summarise button
                summarise_clicked = st.button(f"📋 Summarise this document", key=f"sum_{doc['id']}")

                # Handle ask
                if ask_clicked and question:
                    with st.spinner("Searching knowledge base…"):
                        reply, citations = get_ai_response(
                            f'Regarding "{doc["name"]}": {question}',
                            st.session_state.docs,
                            [],
                        )
                    st.session_state[answer_key] = {"question": question, "reply": reply, "citations": citations}

                # Handle summarise
                if summarise_clicked:
                    with st.spinner("Generating summary…"):
                        reply, citations = get_ai_response(
                            f'Give me a detailed summary of "{doc["name"]}"',
                            st.session_state.docs,
                            [],
                        )
                    st.session_state[answer_key] = {"question": f"Summarise {doc['name']}", "reply": reply, "citations": citations}

                # Show answer if exists
                if answer_key in st.session_state:
                    ans = st.session_state[answer_key]
                    st.markdown(f"**Q: {ans['question']}**")
                    st.info(ans["reply"])
                    if ans["citations"]:
                        cited_html = " ".join(f'<span class="citation-chip">📄 {c}</span>' for c in ans["citations"])
                        st.markdown(f"**Sources:** {cited_html}", unsafe_allow_html=True)


# ── Tags view ─────────────────────────────────────────────────────────────────
elif view == "🏷️ Browse by tag":
    st.markdown("## Browse by tag")

    all_tags = sorted({t for d in st.session_state.docs for t in d["tags"]})
    tag_map = {t: [d for d in st.session_state.docs if t in d["tags"]] for t in all_tags}

    selected_tag = st.selectbox(
        "Select a tag",
        ["— choose a tag —"] + [f"#{t}  ({len(tag_map[t])} docs)" for t in all_tags],
    )

    if selected_tag and selected_tag != "— choose a tag —":
        tag = selected_tag.split("#")[1].split(" ")[0]
        st.divider()
        st.markdown(f"**Documents tagged #{tag}**")
        for doc in tag_map[tag]:
            with st.expander(f"📄 {doc['name']}"):
                st.markdown(scope_badge(doc["scope"]), unsafe_allow_html=True)
                st.markdown(doc["summary"])
    else:
        st.markdown("**All tags in your knowledge base:**")
        cols = st.columns(4)
        for i, tag in enumerate(all_tags):
            cols[i % 4].markdown(f'<span class="tag-chip">#{tag} ({len(tag_map[tag])})</span>', unsafe_allow_html=True)
