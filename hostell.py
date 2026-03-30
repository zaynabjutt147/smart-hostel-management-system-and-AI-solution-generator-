import streamlit as st
import sqlite3
import hashlib
import re
import pandas as pd
import time

# ======================
# PAGE CONFIG
# ======================
st.set_page_config(page_title="COMSATS Girls Hostel", page_icon="🏨")

# ======================
# STYLE
# ======================
st.markdown("""
<style>
.stApp{background-color:#ffe6f0;}
.header{
background: linear-gradient(90deg,#ff99cc,#ff4da6);
padding:25px;border-radius:12px;text-align:center;margin-bottom:20px;
}
.header h1{color:white;font-size:42px;margin:0;}
.header p{color:white;font-size:18px;}
.stButton>button{
background: linear-gradient(90deg,#ff66a3,#ff1a75);
color:white;border:none;border-radius:8px;
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="header">
<h1>COMSATS Girls Hostel</h1>
<p>Smart Complaint & AI Solution System</p>
</div>
""", unsafe_allow_html=True)

# ======================
# DATABASE
# ======================
conn = sqlite3.connect("hostel.db", check_same_thread=False)
c = conn.cursor()

c.execute("""CREATE TABLE IF NOT EXISTS users(
username TEXT,
password TEXT,
name TEXT,
room TEXT,
department TEXT,
locked INTEGER DEFAULT 0,
lock_time REAL DEFAULT 0
)""")

c.execute("""CREATE TABLE IF NOT EXISTS complaints(
user TEXT,
issue TEXT,
priority TEXT,
status TEXT,
category TEXT,
rating INTEGER
)""")

c.execute("""CREATE TABLE IF NOT EXISTS notifications(
user TEXT,
message TEXT
)""")

conn.commit()

# ======================
# SECURITY FUNCTIONS
# ======================
def hash_password(p):
    salt = "secure123"
    return hashlib.sha256((p + salt).encode()).hexdigest()

def strong_password(p):
    return len(p) >= 8 and any(c.isupper() for c in p) and any(c.islower() for c in p) and any(c.isdigit() for c in p)

def valid_room(r):
    return re.match(r'^[A-E][1-5](\.[1-5])?$', r)

def user_exists(u):
    c.execute("SELECT * FROM users WHERE username=?", (u,))
    return c.fetchone()

def validate_input(text):
    return len(text) < 200

def detect_spam(t):
    return len(t) < 5 or t.count("!!!") > 3

# ======================
# AI ENGINE (FIXED SMART VERSION)
# ======================
def suggest_solution(issue):
    issue = issue.lower()

    if any(w in issue for w in ["wifi", "internet", "network", "slow"]):
        return "Restart router or contact IT support", "30 min"

    elif any(w in issue for w in ["water", "tap", "pipe", "leak"]):
        return "Maintenance team checking water supply", "1 hour"

    elif any(w in issue for w in ["electric", "light", "fan", "power"]):
        return "Electrician assigned", "45 min"

    elif any(w in issue for w in ["clean", "dirty", "dust", "mess"]):
        return "Cleaning staff will visit soon", "20 min"

    elif any(w in issue for w in ["bed", "chair", "table", "room"]):
        return "Room inspection scheduled", "2 hours"

    else:
        return "Issue forwarded to admin", "24 hours"

def detect_category(issue):
    issue = issue.lower()

    if any(w in issue for w in ["wifi", "internet", "network"]):
        return "IT"
    elif any(w in issue for w in ["water", "pipe", "tap"]):
        return "Maintenance"
    elif any(w in issue for w in ["clean", "dust"]):
        return "Cleaning"
    elif any(w in issue for w in ["electric", "light", "fan"]):
        return "Electrical"
    else:
        return "General"

def auto_priority(issue):
    issue = issue.lower()
    if any(w in issue for w in ["urgent", "emergency", "immediately"]):
        return "Urgent"
    return "Normal"

# ======================
# SESSION
# ======================
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user = ""
    st.session_state.attempts = 0
    st.session_state.last_activity = time.time()

# timeout
if time.time() - st.session_state.last_activity > 300:
    st.session_state.logged_in = False
    st.warning("Session expired! Login again")
    st.stop()

st.session_state.last_activity = time.time()

# ======================
# MENU
# ======================
menu = ["Register", "Login", "Admin"]
choice = st.sidebar.selectbox("Menu", menu)

# ======================
# REGISTER
# ======================
if choice == "Register":
    name = st.text_input("Name")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    room = st.text_input("Room")
    dept = st.text_input("Department")
    student = st.radio("Hostel Student?", ("Yes", "No"))

    if st.button("Register"):
        if student == "No":
            st.error("Only hostel students allowed")

        elif user_exists(username):
            st.error("Username already exists")

        elif not strong_password(password):
            st.error("Weak password")

        elif not valid_room(room):
            st.error("Invalid room format")

        else:
            c.execute("INSERT INTO users VALUES (?,?,?,?,?,?,?)",
                      (username, hash_password(password), name, room, dept, 0, 0))
            conn.commit()
            st.success("Registered Successfully")

# ======================
# LOGIN
# ======================
elif choice == "Login":

    if not st.session_state.logged_in:

        u = st.text_input("Username")
        p = st.text_input("Password", type="password")

        if st.button("Login"):

            c.execute("SELECT * FROM users WHERE username=? AND password=?",
                      (u, hash_password(p)))

            if c.fetchone():

                st.session_state.logged_in = True
                st.session_state.user = u
                st.session_state.attempts = 0

                c.execute("INSERT INTO notifications VALUES (?,?)",
                          (u, "New login detected"))
                conn.commit()

                st.success("Login Successful")

            else:
                st.session_state.attempts += 1
                st.error("Invalid credentials")

    # ======================
    # USER DASHBOARD
    # ======================
    if st.session_state.logged_in:

        st.write("Logged in as:", st.session_state.user)

        issue = st.text_area("Enter Issue")

        if st.button("Submit Complaint"):

            if not validate_input(issue):
                st.error("Input too long")

            elif detect_spam(issue):
                st.error("Spam detected")

            else:
                cat = detect_category(issue)
                pri = auto_priority(issue)
                sol, t = suggest_solution(issue)

                c.execute("INSERT INTO complaints VALUES (?,?,?,?,?,?)",
                          (st.session_state.user, issue, pri, "Pending", cat, 0))
                conn.commit()

                st.success("AI Suggestion: " + sol)
                st.warning("Estimated time: " + t)

        df = pd.read_sql_query(
            "SELECT * FROM complaints WHERE user=?",
            conn,
            params=(st.session_state.user,)
        )
        st.dataframe(df)

        if st.button("Logout"):
            st.session_state.logged_in = False

# ======================
# ADMIN PANEL
# ======================
elif choice == "Admin":

    a = st.text_input("Admin Username")
    b = st.text_input("Password", type="password")

    if a != "admin" or b != "admin123":
        st.stop()

    st.success("Welcome Admin")

    df = pd.read_sql_query("SELECT rowid,* FROM complaints", conn)

    for i, row in df.iterrows():
        cid = row["rowid"]
        st.write(row)

        status = st.selectbox("Status", ["Pending", "Solved"], key=f"s{cid}")

        if st.button("Update", key=f"b{cid}"):
            c.execute("UPDATE complaints SET status=? WHERE rowid=?",
                      (status, cid))
            conn.commit()
            st.success("Updated")

    st.markdown("### All Complaints")
    st.dataframe(df)

    st.markdown("### Unlock Users")
    c.execute("SELECT username FROM users WHERE locked=1")
    users = c.fetchall()

    for u in users:
        if st.button(f"Unlock {u[0]}"):
            c.execute("UPDATE users SET locked=0 WHERE username=?",
                      (u[0],))
            conn.commit()
            st.success("Unlocked")