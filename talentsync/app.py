from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import sqlite3, os, json
from datetime import datetime
from functools import wraps

from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    ai_model = genai.GenerativeModel("gemini-1.5-flash")
else:
    ai_model = None

def extract_pdf_text(filepath):
    try:
        import PyPDF2
        text = ""
        with open(filepath, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                text += page.extract_text() or ""
        return text[:4000]
    except Exception:
        return ""

app = Flask(__name__)
app.secret_key = "talentsync_secret_2024"

@app.template_filter('from_json')
def from_json_filter(value):
    try:
        return json.loads(value) if value else []
    except Exception:
        return []
app.config["UPLOAD_FOLDER"] = "static/uploads"
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5MB

ALLOWED_EXTENSIONS = {"pdf", "doc", "docx"}

# ─── Database ────────────────────────────────────────────────────

def get_db():
    db = sqlite3.connect("talentsync.db")
    db.row_factory = sqlite3.Row
    return db

def init_db():
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            bio TEXT,
            skills TEXT DEFAULT '[]',
            education TEXT,
            experience TEXT,
            resume_filename TEXT,
            location TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recruiter_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            location TEXT,
            job_type TEXT DEFAULT 'Full-time',
            description TEXT,
            required_skills TEXT DEFAULT '[]',
            salary TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            is_active INTEGER DEFAULT 1,
            FOREIGN KEY(recruiter_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            match_score INTEGER DEFAULT 0,
            status TEXT DEFAULT 'applied',
            applied_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(job_id) REFERENCES jobs(id),
            FOREIGN KEY(student_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
    """)
    db.commit()

    # Seed demo data if empty
    existing = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if existing == 0:
        seed_demo_data(db)
    db.close()

def seed_demo_data(db):
    # Demo users
    users = [
        ("Nandini Patel",   "nandini@demo.com",   generate_password_hash("demo123"), "student"),
        ("Dhruvi Darji",    "dhruvi@demo.com",    generate_password_hash("demo123"), "student"),
        ("Jiya Thakker",    "jiya@demo.com",      generate_password_hash("demo123"), "student"),
        ("TCS Recruiter",   "tcs@demo.com",       generate_password_hash("demo123"), "recruiter"),
        ("Infosys HR",      "infosys@demo.com",   generate_password_hash("demo123"), "recruiter"),
        ("Admin User",      "admin@demo.com",     generate_password_hash("demo123"), "admin"),
    ]
    db.executemany("INSERT INTO users (name,email,password,role) VALUES (?,?,?,?)", users)
    db.commit()

    # Demo profiles
    profiles = [
        (1, "Computer Science student passionate about web development.",
         json.dumps(["Python","React","Node.js","HTML","CSS","SQL"]),
         "B.Tech Computer Science, GCET 2024",
         "Intern at StartupX (6 months)", None, "Ahmedabad"),
        (2, "UI/UX enthusiast with a love for clean design.",
         json.dumps(["Figma","HTML","CSS","JavaScript","React","Adobe XD"]),
         "B.Tech IT, LDRP 2024",
         "Freelance Designer (1 year)", None, "Surat"),
        (3, "Data science and ML enthusiast.",
         json.dumps(["Python","Machine Learning","SQL","TensorFlow","Pandas","NumPy"]),
         "B.Tech CSE (AI/ML), PDPU 2024",
         "Data Analyst Intern (3 months)", None, "Gandhinagar"),
    ]
    db.executemany("""INSERT INTO profiles (user_id,bio,skills,education,experience,resume_filename,location)
                      VALUES (?,?,?,?,?,?,?)""", profiles)
    db.commit()

    # Demo jobs
    jobs = [
        (4, "Frontend Developer", "TCS", "Mumbai", "Full-time",
         "Build responsive web interfaces using React and modern JS frameworks.",
         json.dumps(["React","HTML","CSS","JavaScript"]), "₹4-6 LPA"),
        (4, "Python Backend Engineer", "TCS", "Pune", "Full-time",
         "Develop scalable REST APIs using Python and Flask/Django.",
         json.dumps(["Python","Flask","SQL","REST API"]), "₹5-8 LPA"),
        (5, "Full Stack Intern", "Infosys", "Bangalore", "Internship",
         "Work on live projects with frontend and backend teams.",
         json.dumps(["HTML","CSS","JavaScript","Python"]), "₹15,000/month"),
        (5, "Data Analyst", "Infosys", "Hyderabad", "Full-time",
         "Analyze large datasets and build dashboards using Python and SQL.",
         json.dumps(["Python","SQL","Pandas","Machine Learning"]), "₹4-7 LPA"),
        (4, "React UI Developer", "TCS", "Chennai", "Full-time",
         "Create pixel-perfect UI components and maintain design systems.",
         json.dumps(["React","JavaScript","CSS","Figma"]), "₹4-5 LPA"),
        (5, "ML Engineer Intern", "Infosys", "Pune", "Internship",
         "Assist in building recommendation and prediction models.",
         json.dumps(["Python","Machine Learning","TensorFlow","NumPy"]), "₹20,000/month"),
    ]
    db.executemany("""INSERT INTO jobs (recruiter_id,title,company,location,job_type,description,required_skills,salary)
                      VALUES (?,?,?,?,?,?,?,?)""", jobs)
    db.commit()

# ─── Helpers ─────────────────────────────────────────────────────

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def compute_match(student_skills, job_skills):
    if not student_skills or not job_skills:
        return 0
    s = set(s.strip().lower() for s in student_skills)
    j = set(j.strip().lower() for j in job_skills)
    if not j:
        return 0
    matched = len(s & j)
    return int((matched / len(j)) * 100)

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if session.get("role") not in roles:
                flash("Access denied.", "danger")
                return redirect(url_for("dashboard"))
            return f(*args, **kwargs)
        return decorated
    return decorator

def add_notification(user_id, message):
    db = get_db()
    db.execute("INSERT INTO notifications (user_id, message) VALUES (?,?)", (user_id, message))
    db.commit()
    db.close()

def unread_count():
    if "user_id" not in session:
        return 0
    db = get_db()
    c = db.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0",
                   (session["user_id"],)).fetchone()[0]
    db.close()
    return c

app.jinja_env.globals["unread_count"] = unread_count

# ─── Auth Routes ─────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name     = request.form["name"].strip()
        email    = request.form["email"].strip().lower()
        password = request.form["password"]
        role     = request.form["role"]
        if role not in ("student","recruiter"):
            role = "student"
        db = get_db()
        if db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
            db.close()
            flash("Email already registered.", "danger")
            return redirect(url_for("register"))
        hashed = generate_password_hash(password)
        cur = db.execute("INSERT INTO users (name,email,password,role) VALUES (?,?,?,?)",
                         (name, email, hashed, role))
        user_id = cur.lastrowid
        db.execute("INSERT INTO profiles (user_id) VALUES (?)", (user_id,))
        db.commit()
        db.close()
        add_notification(user_id, f"Welcome to TalentSync, {name}! 🎉 Complete your profile to get better matches.")
        flash("Account created! Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email    = request.form["email"].strip().lower()
        password = request.form["password"]
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        db.close()
        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["name"]    = user["name"]
            session["role"]    = user["role"]
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("index"))

# ─── Dashboard ───────────────────────────────────────────────────

@app.route("/dashboard")
@login_required
def dashboard():
    role = session["role"]
    db   = get_db()
    uid  = session["user_id"]

    if role == "student":
        profile = db.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
        my_skills = json.loads(profile["skills"]) if profile and profile["skills"] else []

        jobs = db.execute("SELECT * FROM jobs WHERE is_active=1 ORDER BY created_at DESC").fetchall()
        matched = []
        for job in jobs:
            req = json.loads(job["required_skills"]) if job["required_skills"] else []
            score = compute_match(my_skills, req)
            matched.append({"job": job, "score": score, "req_skills": req})
        matched.sort(key=lambda x: x["score"], reverse=True)

        applied_ids = {r["job_id"] for r in
                       db.execute("SELECT job_id FROM applications WHERE student_id=?", (uid,)).fetchall()}

        stats = {
            "profile_complete": bool(my_skills and profile and profile["bio"]),
            "skills_count": len(my_skills),
            "applied": len(applied_ids),
            "top_match": matched[0]["score"] if matched else 0,
        }
        db.close()
        return render_template("dashboard_student.html",
                               matched=matched[:6], applied_ids=applied_ids, stats=stats, skills=my_skills)

    elif role == "recruiter":
        jobs = db.execute("SELECT * FROM jobs WHERE recruiter_id=? ORDER BY created_at DESC", (uid,)).fetchall()
        job_ids = [j["id"] for j in jobs]
        total_apps = 0
        if job_ids:
            total_apps = db.execute(
                f"SELECT COUNT(*) FROM applications WHERE job_id IN ({','.join('?'*len(job_ids))})",
                job_ids).fetchone()[0]

        recent_apps = db.execute("""
            SELECT a.*, u.name as student_name, j.title as job_title
            FROM applications a
            JOIN users u ON a.student_id = u.id
            JOIN jobs j ON a.job_id = j.id
            WHERE j.recruiter_id=?
            ORDER BY a.applied_at DESC LIMIT 5
        """, (uid,)).fetchall()

        stats = {"jobs_posted": len(jobs), "total_applications": total_apps}
        db.close()
        return render_template("dashboard_recruiter.html", jobs=jobs, recent_apps=recent_apps, stats=stats)

    else:  # admin
        users_count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        jobs_count  = db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        apps_count  = db.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
        users = db.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
        db.close()
        return render_template("dashboard_admin.html",
                               users=users, stats={"users": users_count, "jobs": jobs_count, "apps": apps_count})

# ─── Profile ─────────────────────────────────────────────────────

@app.route("/profile", methods=["GET","POST"])
@login_required
def profile():
    uid = session["user_id"]
    db  = get_db()
    if request.method == "POST":
        bio        = request.form.get("bio","")
        education  = request.form.get("education","")
        experience = request.form.get("experience","")
        location   = request.form.get("location","")
        skills_raw = request.form.get("skills","")
        skills     = json.dumps([s.strip() for s in skills_raw.split(",") if s.strip()])

        resume_filename = None
        file = request.files.get("resume")
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(f"user{uid}_{file.filename}")
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            resume_filename = filename

        existing = db.execute("SELECT id FROM profiles WHERE user_id=?", (uid,)).fetchone()
        if existing:
            if resume_filename:
                db.execute("""UPDATE profiles SET bio=?,education=?,experience=?,location=?,skills=?,
                              resume_filename=? WHERE user_id=?""",
                           (bio, education, experience, location, skills, resume_filename, uid))
            else:
                db.execute("""UPDATE profiles SET bio=?,education=?,experience=?,location=?,skills=?
                              WHERE user_id=?""",
                           (bio, education, experience, location, skills, uid))
        else:
            db.execute("""INSERT INTO profiles (user_id,bio,education,experience,location,skills)
                          VALUES (?,?,?,?,?,?)""", (uid, bio, education, experience, location, skills))
        db.commit()
        db.close()
        flash("Profile updated successfully! ✅", "success")
        return redirect(url_for("profile"))

    prof  = db.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
    user  = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    db.close()
    skills_list = json.loads(prof["skills"]) if prof and prof["skills"] else []
    return render_template("profile.html", prof=prof, user=user, skills=skills_list)

# ─── Jobs ────────────────────────────────────────────────────────

@app.route("/jobs")
@login_required
def jobs():
    db      = get_db()
    uid     = session["user_id"]
    search  = request.args.get("search","").strip()
    jtype   = request.args.get("type","")
    query   = "SELECT j.*, u.name as recruiter_name FROM jobs j JOIN users u ON j.recruiter_id=u.id WHERE j.is_active=1"
    params  = []
    if search:
        query  += " AND (j.title LIKE ? OR j.company LIKE ? OR j.description LIKE ?)"
        params += [f"%{search}%"] * 3
    if jtype:
        query  += " AND j.job_type=?"
        params.append(jtype)
    query += " ORDER BY j.created_at DESC"
    all_jobs = db.execute(query, params).fetchall()

    # Get student skills for match score
    my_skills = []
    if session["role"] == "student":
        prof = db.execute("SELECT skills FROM profiles WHERE user_id=?", (uid,)).fetchone()
        if prof:
            my_skills = json.loads(prof["skills"])
        applied_ids = {r["job_id"] for r in
                       db.execute("SELECT job_id FROM applications WHERE student_id=?", (uid,)).fetchall()}
    else:
        applied_ids = set()

    jobs_with_score = []
    for job in all_jobs:
        req   = json.loads(job["required_skills"]) if job["required_skills"] else []
        score = compute_match(my_skills, req) if session["role"] == "student" else None
        jobs_with_score.append({"job": job, "score": score, "req_skills": req})

    if session["role"] == "student":
        jobs_with_score.sort(key=lambda x: x["score"], reverse=True)

    db.close()
    return render_template("jobs.html", jobs=jobs_with_score, applied_ids=applied_ids,
                           search=search, jtype=jtype)

@app.route("/jobs/<int:job_id>")
@login_required
def job_detail(job_id):
    db  = get_db()
    uid = session["user_id"]
    job = db.execute("""SELECT j.*,u.name as recruiter_name FROM jobs j
                        JOIN users u ON j.recruiter_id=u.id WHERE j.id=?""", (job_id,)).fetchone()
    if not job:
        db.close()
        flash("Job not found.", "danger")
        return redirect(url_for("jobs"))

    req_skills = json.loads(job["required_skills"]) if job["required_skills"] else []
    my_skills  = []
    score      = None
    applied    = False

    if session["role"] == "student":
        prof = db.execute("SELECT skills FROM profiles WHERE user_id=?", (uid,)).fetchone()
        if prof:
            my_skills = json.loads(prof["skills"])
        score   = compute_match(my_skills, req_skills)
        applied = bool(db.execute("SELECT id FROM applications WHERE job_id=? AND student_id=?",
                                  (job_id, uid)).fetchone())

    applicants = []
    if session["role"] == "recruiter" and job["recruiter_id"] == uid:
        applicants = db.execute("""
            SELECT a.*, u.name, p.skills, p.education, p.resume_filename
            FROM applications a JOIN users u ON a.student_id=u.id
            LEFT JOIN profiles p ON p.user_id=a.student_id
            WHERE a.job_id=? ORDER BY a.match_score DESC
        """, (job_id,)).fetchall()

    db.close()
    return render_template("job_detail.html", job=job, req_skills=req_skills,
                           my_skills=my_skills, score=score, applied=applied, applicants=applicants)

@app.route("/jobs/apply/<int:job_id>", methods=["POST"])
@login_required
@role_required("student")
def apply_job(job_id):
    uid = session["user_id"]
    db  = get_db()
    if db.execute("SELECT id FROM applications WHERE job_id=? AND student_id=?", (job_id,uid)).fetchone():
        db.close()
        flash("You already applied for this job.", "info")
        return redirect(url_for("job_detail", job_id=job_id))

    prof = db.execute("SELECT skills FROM profiles WHERE user_id=?", (uid,)).fetchone()
    my_skills = json.loads(prof["skills"]) if prof else []
    job  = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    req  = json.loads(job["required_skills"]) if job else []
    score = compute_match(my_skills, req)

    db.execute("INSERT INTO applications (job_id,student_id,match_score) VALUES (?,?,?)", (job_id, uid, score))
    db.commit()

    # Notify recruiter
    add_notification(job["recruiter_id"],
        f"New application for '{job['title']}' from {session['name']} (Match: {score}%)")
    db.close()
    flash(f"Applied successfully! Your match score: {score}%  🎯", "success")
    return redirect(url_for("job_detail", job_id=job_id))

@app.route("/jobs/post", methods=["GET","POST"])
@login_required
@role_required("recruiter","admin")
def post_job():
    if request.method == "POST":
        uid    = session["user_id"]
        title  = request.form["title"]
        company= request.form["company"]
        loc    = request.form["location"]
        jtype  = request.form["job_type"]
        desc   = request.form["description"]
        salary = request.form["salary"]
        skills_raw = request.form.get("required_skills","")
        skills = json.dumps([s.strip() for s in skills_raw.split(",") if s.strip()])
        db = get_db()
        db.execute("""INSERT INTO jobs (recruiter_id,title,company,location,job_type,description,required_skills,salary)
                      VALUES (?,?,?,?,?,?,?,?)""", (uid,title,company,loc,jtype,desc,skills,salary))
        db.commit()
        db.close()
        flash("Job posted successfully! ✅", "success")
        return redirect(url_for("dashboard"))
    return render_template("post_job.html")

@app.route("/jobs/delete/<int:job_id>", methods=["POST"])
@login_required
@role_required("recruiter","admin")
def delete_job(job_id):
    db = get_db()
    db.execute("UPDATE jobs SET is_active=0 WHERE id=? AND recruiter_id=?", (job_id, session["user_id"]))
    db.commit()
    db.close()
    flash("Job removed.", "info")
    return redirect(url_for("dashboard"))

# ─── Applications ─────────────────────────────────────────────────

@app.route("/my-applications")
@login_required
@role_required("student")
def my_applications():
    uid = session["user_id"]
    db  = get_db()
    apps = db.execute("""
        SELECT a.*, j.title, j.company, j.location, j.job_type, j.salary
        FROM applications a JOIN jobs j ON a.job_id=j.id
        WHERE a.student_id=? ORDER BY a.applied_at DESC
    """, (uid,)).fetchall()
    db.close()
    return render_template("my_applications.html", apps=apps)

@app.route("/application/update/<int:app_id>/<status>", methods=["POST"])
@login_required
@role_required("recruiter","admin")
def update_application(app_id, status):
    if status not in ("applied","shortlisted","rejected","hired"):
        flash("Invalid status.", "danger")
        return redirect(url_for("dashboard"))
    db  = get_db()
    app_row = db.execute("""
        SELECT a.*, j.title, j.recruiter_id FROM applications a
        JOIN jobs j ON a.job_id=j.id WHERE a.id=?
    """, (app_id,)).fetchone()
    if app_row and app_row["recruiter_id"] == session["user_id"]:
        db.execute("UPDATE applications SET status=? WHERE id=?", (status, app_id))
        db.commit()
        status_emoji = {"shortlisted":"🌟","rejected":"❌","hired":"🎉"}.get(status,"📋")
        add_notification(app_row["student_id"],
            f"{status_emoji} Your application for '{app_row['title']}' was marked as {status.upper()}.")
    db.close()
    return redirect(request.referrer or url_for("dashboard"))

# ─── Notifications ────────────────────────────────────────────────

@app.route("/notifications")
@login_required
def notifications():
    uid = session["user_id"]
    db  = get_db()
    db.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (uid,))
    db.commit()
    notifs = db.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC", (uid,)).fetchall()
    db.close()
    return render_template("notifications.html", notifs=notifs)

# ─── Courses ─────────────────────────────────────────────────────

@app.route("/courses")
@login_required
def courses():
    uid = session["user_id"]
    db  = get_db()
    prof = db.execute("SELECT skills FROM profiles WHERE user_id=?", (uid,)).fetchone()
    my_skills = json.loads(prof["skills"]) if prof and prof["skills"] else []
    db.close()

    # All courses catalog
    catalog = [
        {"title":"Python for Beginners","skill":"Python","icon":"🐍","color":"#00C2CB",
         "desc":"Learn Python from scratch. Variables, loops, functions, OOP and more.","duration":"20 hrs","level":"Beginner",
         "url":"https://www.coursera.org/learn/python"},
        {"title":"The Complete React Course","skill":"React","icon":"⚛️","color":"#7C5CBF",
         "desc":"Build modern UIs with React, hooks, state management and API calls.","duration":"32 hrs","level":"Intermediate",
         "url":"https://www.udemy.com/course/the-complete-react-fullstack-course/"},
        {"title":"SQL & Database Design","skill":"SQL","icon":"🗄️","color":"#10B981",
         "desc":"Master SQL queries, joins, indexes and database design principles.","duration":"15 hrs","level":"Beginner",
         "url":"https://www.w3schools.com/sql/"},
        {"title":"Flask Web Development","skill":"Flask","icon":"🌶️","color":"#F59E0B",
         "desc":"Build full-stack web apps with Python Flask, SQLite and Jinja2.","duration":"18 hrs","level":"Intermediate",
         "url":"https://flask.palletsprojects.com/en/stable/tutorial/"},
        {"title":"Machine Learning A-Z","skill":"Machine Learning","icon":"🤖","color":"#F87171",
         "desc":"Understand ML algorithms, regression, classification and neural nets.","duration":"44 hrs","level":"Intermediate",
         "url":"https://www.coursera.org/learn/machine-learning"},
        {"title":"JavaScript Complete Guide","skill":"JavaScript","icon":"🟨","color":"#F59E0B",
         "desc":"ES6+, async/await, DOM manipulation, fetch API and modern JS.","duration":"28 hrs","level":"Beginner",
         "url":"https://javascript.info/"},
        {"title":"UI/UX Design with Figma","skill":"Figma","icon":"🎨","color":"#7C5CBF",
         "desc":"Design beautiful interfaces, prototypes and user flows in Figma.","duration":"12 hrs","level":"Beginner",
         "url":"https://www.figma.com/resources/learn-design/"},
        {"title":"Docker for Developers","skill":"Docker","icon":"🐳","color":"#00C2CB",
         "desc":"Containerize your apps, write Dockerfiles and use Docker Compose.","duration":"10 hrs","level":"Intermediate",
         "url":"https://docs.docker.com/get-started/"},
        {"title":"Git & GitHub Complete","skill":"Git","icon":"🌿","color":"#10B981",
         "desc":"Version control, branching, merging, pull requests and collaboration.","duration":"8 hrs","level":"Beginner",
         "url":"https://learngitbranching.js.org/"},
        {"title":"TensorFlow & Deep Learning","skill":"TensorFlow","icon":"🧠","color":"#F87171",
         "desc":"Build neural networks, CNNs, RNNs and deploy ML models.","duration":"30 hrs","level":"Advanced",
         "url":"https://www.tensorflow.org/tutorials"},
        {"title":"Node.js & Express API","skill":"Node.js","icon":"🟢","color":"#10B981",
         "desc":"Build REST APIs, middleware, authentication with Node.js and Express.","duration":"22 hrs","level":"Intermediate",
         "url":"https://nodejs.org/en/learn/getting-started/introduction-to-nodejs"},
        {"title":"Pandas & Data Analysis","skill":"Pandas","icon":"🐼","color":"#00C2CB",
         "desc":"Data cleaning, manipulation, visualisation and analysis with Pandas.","duration":"14 hrs","level":"Intermediate",
         "url":"https://pandas.pydata.org/docs/getting_started/intro_tutorials/"},
    ]

    # Mark which are gap skills (in catalog but not in student's skills)
    for c in catalog:
        c["gap"] = c["skill"] not in my_skills

    # Find top gap skills (appear in jobs, student doesn't have)
    jobs_db = get_db()
    all_jobs = jobs_db.execute("SELECT required_skills FROM jobs WHERE is_active=1").fetchall()
    jobs_db.close()
    skill_freq = {}
    for j in all_jobs:
        for sk in json.loads(j["required_skills"]) if j["required_skills"] else []:
            if sk not in my_skills:
                skill_freq[sk] = skill_freq.get(sk, 0) + 1
    gap_skills = sorted(skill_freq, key=lambda x: -skill_freq[x])[:8]

    # Sort: gap skills first
    catalog.sort(key=lambda x: (0 if x["gap"] else 1))
    return render_template("courses.html", courses=catalog, gap_skills=gap_skills)


# ═══════════════════════════════════════════════════════════════
# AI FEATURE 1 — Resume Parser (Gemini)
# ═══════════════════════════════════════════════════════════════

@app.route("/ai/parse-resume", methods=["POST"])
@login_required
def ai_parse_resume():
    if not ai_model:
        return jsonify({"error": "AI not configured. Add GEMINI_API_KEY to .env file."}), 500

    uid = session["user_id"]
    db  = get_db()
    prof = db.execute("SELECT resume_filename FROM profiles WHERE user_id=?", (uid,)).fetchone()
    db.close()

    if not prof or not prof["resume_filename"]:
        return jsonify({"error": "No resume uploaded. Please upload your resume first on the Profile page."}), 400

    filepath = os.path.join(app.config["UPLOAD_FOLDER"], prof["resume_filename"])
    if not os.path.exists(filepath):
        return jsonify({"error": "Resume file not found. Please re-upload it."}), 400

    text = extract_pdf_text(filepath)
    if not text.strip():
        return jsonify({"error": "Could not read text from your resume. Make sure it is a text-based PDF."}), 400

    try:
        prompt = f"""Extract information from this resume and return ONLY a JSON object with these exact keys:
{{
  "skills": ["skill1", "skill2", ...],
  "education": "degree and institution in one line",
  "experience": "most recent job or internship in one line",
  "bio": "2 sentence professional summary"
}}

Rules:
- skills: list of 6-12 technical skills only (programming languages, frameworks, tools)
- education: single string like "B.Tech Computer Science, GCET 2024"
- experience: single string like "Software Intern at TCS (6 months)"
- bio: exactly 2 sentences, professional tone
- Return ONLY the JSON, no explanation, no markdown

Resume text:
{text}"""

        response = ai_model.generate_content(prompt)
        raw = response.text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        parsed = json.loads(raw.strip())
        return jsonify({"success": True, "data": parsed})
    except Exception as e:
        return jsonify({"error": f"AI parsing failed: {str(e)}"}), 500


# ═══════════════════════════════════════════════════════════════
# AI FEATURE 2 — Smart AI Job Recommendations
# ═══════════════════════════════════════════════════════════════

@app.route("/ai/recommendations")
@login_required
def ai_recommendations():
    if not ai_model:
        flash("AI not configured. Add GEMINI_API_KEY to your .env file.", "danger")
        return redirect(url_for("jobs"))

    uid = session["user_id"]
    db  = get_db()
    prof = db.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
    my_skills  = json.loads(prof["skills"]) if prof and prof["skills"] else []
    education  = prof["education"]  if prof else ""
    experience = prof["experience"] if prof else ""

    all_jobs = db.execute("SELECT * FROM jobs WHERE is_active=1").fetchall()
    jobs_list = []
    for j in all_jobs:
        req = json.loads(j["required_skills"]) if j["required_skills"] else []
        jobs_list.append({
            "id": j["id"], "title": j["title"], "company": j["company"],
            "type": j["job_type"], "skills": req, "desc": j["description"][:200]
        })
    db.close()

    if not my_skills:
        flash("Please add your skills on the Profile page first.", "warning")
        return redirect(url_for("profile"))

    try:
        prompt = f"""You are a career advisor AI. Analyze this student profile and recommend the top 4 best-fit jobs.

Student Profile:
- Skills: {", ".join(my_skills)}
- Education: {education or "Not specified"}
- Experience: {experience or "Fresher"}

Available Jobs:
{json.dumps(jobs_list, indent=2)}

Return ONLY a JSON array of exactly 4 objects:
[
  {{
    "job_id": <id>,
    "match_reason": "2 sentence explanation of why this is a great fit",
    "ai_score": <number 1-100>,
    "missing_skills": ["skill1", "skill2"],
    "growth_tip": "one sentence career growth tip for this role"
  }}
]

Order by best fit first. Return ONLY the JSON array, no markdown, no explanation."""

        response = ai_model.generate_content(prompt)
        raw = response.text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        recommendations = json.loads(raw.strip())

        # Enrich with full job data
        job_map = {j["id"]: j for j in jobs_list}
        db2 = get_db()
        enriched = []
        for rec in recommendations:
            jid = rec.get("job_id")
            job_row = db2.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
            if job_row:
                req = json.loads(job_row["required_skills"]) if job_row["required_skills"] else []
                enriched.append({
                    "job": job_row,
                    "req_skills": req,
                    "ai_score": rec.get("ai_score", 0),
                    "match_reason": rec.get("match_reason", ""),
                    "missing_skills": rec.get("missing_skills", []),
                    "growth_tip": rec.get("growth_tip", ""),
                })
        db2.close()
        return render_template("ai_recommendations.html", recommendations=enriched, my_skills=my_skills)

    except Exception as e:
        flash(f"AI recommendation failed: {str(e)}", "danger")
        return redirect(url_for("jobs"))


# ═══════════════════════════════════════════════════════════════
# AI FEATURE 3 — Career Chatbot (streaming)
# ═══════════════════════════════════════════════════════════════

@app.route("/chatbot")
@login_required
def chatbot():
    return render_template("chatbot.html")

@app.route("/api/chat", methods=["POST"])
@login_required
def api_chat():
    if not ai_model:
        return jsonify({"error": "AI not configured. Add GEMINI_API_KEY to your .env file."}), 500

    data     = request.get_json()
    messages = data.get("messages", [])
    uid      = session["user_id"]

    db   = get_db()
    prof = db.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
    my_skills  = json.loads(prof["skills"])  if prof and prof["skills"]  else []
    education  = prof["education"]           if prof and prof["education"]  else "Not specified"
    experience = prof["experience"]          if prof and prof["experience"] else "Fresher"

    jobs = db.execute("SELECT title, company, required_skills FROM jobs WHERE is_active=1").fetchall()
    job_titles = [f"{j['title']} at {j['company']}" for j in jobs]
    db.close()

    system_prompt = f"""You are TalentBot, a friendly and knowledgeable AI career advisor for TalentSync — a job matching platform for students.

The student you are talking to has this profile:
- Name: {session["name"]}
- Skills: {", ".join(my_skills) if my_skills else "None added yet"}
- Education: {education}
- Experience: {experience}

Available jobs on the platform: {", ".join(job_titles[:10])}

Your role:
- Give personalized career advice based on their profile
- Suggest which jobs suit them and why
- Recommend skills they should learn
- Help with resume tips, interview prep, career paths
- Be encouraging, specific, and concise (max 4 sentences per reply)
- Use emojis occasionally to be friendly
- If they ask about a specific job, give detailed advice"""

    try:
        # Build full conversation for Gemini
        chat = ai_model.start_chat(history=[])
        # Inject system prompt as first message context
        full_prompt = system_prompt + "\n\nConversation so far:\n"
        for m in messages[:-1]:
            full_prompt += f"{m['role'].upper()}: {m['content']}\n"
        full_prompt += f"\nUser's latest message: {messages[-1]['content']}"

        response = chat.send_message(full_prompt)
        reply = response.text
        return jsonify({"reply": reply})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ─── API ──────────────────────────────────────────────────────────

@app.route("/api/skill-suggestions")
def skill_suggestions():
    all_skills = ["Python","JavaScript","React","Node.js","HTML","CSS","SQL","Flask","Django",
                  "Machine Learning","TensorFlow","NumPy","Pandas","Figma","Adobe XD",
                  "Java","C++","MongoDB","Firebase","Docker","Git","REST API","GraphQL",
                  "TypeScript","Vue.js","Angular","Swift","Kotlin","PHP","Laravel"]
    q = request.args.get("q","").lower()
    return jsonify([s for s in all_skills if q in s.lower()][:8])

# ─── Main ────────────────────────────────────────────────────────

if __name__ == "__main__":
    os.makedirs("static/uploads", exist_ok=True)
    init_db()
    print("\n" + "="*50)
    print("  TalentSync is running!")
    print("  Open: http://127.0.0.1:5000")
    print("="*50)
    print("\n  Demo Accounts (password: demo123)")
    print("  Student:   nandini@demo.com")
    print("  Recruiter: tcs@demo.com")
    print("  Admin:     admin@demo.com\n")
    app.run(debug=True)
