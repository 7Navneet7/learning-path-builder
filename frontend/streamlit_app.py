"""
Streamlit MVP UI for the Agentic AI Learning Path Builder.

Flow:
  1. User enters a learning goal -> POST /build-path
  2. Render the Prerequisite Knowledge Graph as an interactive Mermaid diagram
  3. Show the current concept's lesson + embedded YouTube-style content + quiz
  4. Submit answers -> update mastery -> unlock next concept -> repeat
"""
import os
import requests
import streamlit as st
from streamlit_mermaid import st_mermaid

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Learning Path Builder", page_icon="🧭", layout="wide")

if "session_id" not in st.session_state:
    st.session_state.session_id = None
if "graph_data" not in st.session_state:
    st.session_state.graph_data = None
if "current_lesson" not in st.session_state:
    st.session_state.current_lesson = None

st.title("🧭 Agentic AI Learning Path Builder")
st.caption(
    "Give me a learning goal. I'll pull real material from Wikipedia, YouTube, and "
    "MIT OpenCourseWare, build a prerequisite knowledge graph, and tutor you through it."
)

# --------------------------------------------------------------------------
# Step 1: Goal input
# --------------------------------------------------------------------------
with st.form("goal_form"):
    goal = st.text_input("What do you want to learn?", placeholder="e.g. Learn Quantum Computing")
    submitted = st.form_submit_button("Build my learning path")

if submitted and goal.strip():
    with st.spinner("Ingesting sources and constructing your knowledge graph..."):
        try:
            resp = requests.post(f"{BACKEND_URL}/build-path", json={"goal": goal}, timeout=120)
            resp.raise_for_status()
            data = resp.json()
            st.session_state.session_id = data["session_id"]
            st.session_state.graph_data = data
            st.session_state.current_lesson = None
        except requests.exceptions.RequestException as e:
            st.error(f"Failed to build learning path: {e}")

# --------------------------------------------------------------------------
# Step 2: Graph view + tutor view
# --------------------------------------------------------------------------
if st.session_state.session_id:
    session_id = st.session_state.session_id

    try:
        graph_resp = requests.get(f"{BACKEND_URL}/graph/{session_id}", timeout=30)
        graph_resp.raise_for_status()
        graph = graph_resp.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to load graph: {e}")
        st.stop()

    left, right = st.columns([1, 1])

    with left:
        st.subheader(f"Knowledge Graph: {graph['goal']}")
        st_mermaid(graph["mermaid"], height=500)

        st.markdown("**Progress**")
        progress = graph["progress"]
        for node in graph["nodes"]:
            status = progress["node_status"].get(node["id"], "locked")
            score = progress["node_scores"].get(node["id"])
            icon = {"locked": "🔒", "available": "⬜", "in_progress": "🟡", "mastered": "✅"}.get(status, "⬜")
            score_txt = f" ({score*100:.0f}%)" if score is not None else ""
            st.write(f"{icon} **{node['title']}**{score_txt}")

    with right:
        st.subheader("Adaptive Tutor")

        if st.button("Load next lesson", type="primary"):
            with st.spinner("Generating your personalized lesson and quiz..."):
                try:
                    r = requests.get(f"{BACKEND_URL}/tutor/next/{session_id}", timeout=90)
                    r.raise_for_status()
                    st.session_state.current_lesson = r.json()
                except requests.exceptions.RequestException as e:
                    st.error(f"Failed to load lesson: {e}")

        lesson = st.session_state.current_lesson
        if lesson and lesson.get("done"):
            st.success(lesson.get("message", "Goal complete!"))
        elif lesson:
            st.markdown(f"### {lesson['node_title']}  \n*Difficulty: {lesson['difficulty']}/5*")
            if lesson.get("source_url"):
                st.markdown(f"[📚 Source material]({lesson['source_url']})")
            st.write(lesson["lesson"])

            st.markdown("---")
            st.markdown("#### Mastery Check")
            answers = []
            with st.form("quiz_form"):
                for i, q in enumerate(lesson["quiz"]):
                    choice = st.radio(
                        f"Q{i+1}. {q['question']}",
                        options=list(range(len(q["options"]))),
                        format_func=lambda idx, opts=q["options"]: opts[idx],
                        key=f"quiz_{lesson['node_id']}_{i}",
                    )
                    answers.append(choice)
                quiz_submitted = st.form_submit_button("Submit answers")

            if quiz_submitted:
                with st.spinner("Grading..."):
                    try:
                        r = requests.post(
                            f"{BACKEND_URL}/tutor/answer",
                            json={
                                "session_id": session_id,
                                "node_id": lesson["node_id"],
                                "user_answers": answers,
                            },
                            timeout=60,
                        )
                        r.raise_for_status()
                        result = r.json()
                        if result["passed"]:
                            st.success(f"Score: {result['score']*100:.0f}% - Concept mastered! 🎉")
                        else:
                            st.warning(f"Score: {result['score']*100:.0f}% - Review and try again.")
                        for fb in result["feedback"]:
                            st.write(f"- {fb}")
                        if result["goal_complete"]:
                            st.balloons()
                            st.success("You've mastered every concept in this path!")
                        st.session_state.current_lesson = None
                    except requests.exceptions.RequestException as e:
                        st.error(f"Failed to submit answers: {e}")
        else:
            st.info("Click **Load next lesson** to begin tutoring on your first available concept.")
else:
    st.info("Enter a learning goal above to get started.")
