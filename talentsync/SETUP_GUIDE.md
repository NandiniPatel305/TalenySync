# 🚀 TalentSync – Complete Setup Guide for VS Code

## What You're Getting
A **fully working website** with:
- ✅ Landing page with hero, features, how-it-works
- ✅ Register & Login (3 roles: Student, Recruiter, Admin)
- ✅ Student Dashboard — skill-based job matching with % scores
- ✅ Profile Builder — add skills, education, experience, resume upload
- ✅ Jobs Page — search, filter, apply with match scores
- ✅ Job Detail — match breakdown, skill gap analysis
- ✅ Recruiter Dashboard — post jobs, view/rank applicants
- ✅ Application Status — shortlist, hire, reject buttons
- ✅ Notifications System — real-time alerts for both sides
- ✅ Admin Dashboard — user management & stats
- ✅ SQLite Database — pre-seeded with demo data

---

## STEP 1 — Install Python

1. Go to **https://python.org/downloads**
2. Download **Python 3.10 or higher**
3. During install, ✅ check **"Add Python to PATH"** (very important!)
4. Click Install

**Check it worked:** Open a terminal and type:
```
python --version
```
You should see something like `Python 3.11.x`

---

## STEP 2 — Extract the Project

1. Download `TalentSync_Website.zip`
2. **Right-click → Extract All** → choose a folder like `Desktop/TalentSync`
3. You'll see a folder called `talentsync/` with these files:

```
talentsync/
├── app.py                  ← Main backend file (all your routes)
├── requirements.txt        ← Python packages list
├── templates/              ← All HTML pages
│   ├── base.html           ← Shared layout (navbar, footer, styles)
│   ├── index.html          ← Landing page
│   ├── login.html
│   ├── register.html
│   ├── dashboard_student.html
│   ├── dashboard_recruiter.html
│   ├── dashboard_admin.html
│   ├── profile.html
│   ├── jobs.html
│   ├── job_detail.html
│   ├── post_job.html
│   ├── my_applications.html
│   └── notifications.html
└── static/
    └── uploads/            ← Resume files saved here
```

---

## STEP 3 — Open in VS Code

1. Open **VS Code**
2. Go to **File → Open Folder**
3. Select the `talentsync` folder
4. You'll see all the files in the left panel

---

## STEP 4 — Open Terminal in VS Code

1. In VS Code, go to **Terminal → New Terminal** (top menu)
2. A terminal opens at the bottom
3. You should see your project path like: `C:\Users\YourName\Desktop\TalentSync\talentsync>`

---

## STEP 5 — Install Required Packages

In the VS Code terminal, type this and press Enter:

```
pip install flask werkzeug
```

Wait for it to finish. You'll see "Successfully installed flask..."

---

## STEP 6 — Run the Website

In the terminal, type:

```
python app.py
```

You'll see this message:
```
==================================================
  TalentSync is running!
  Open: http://127.0.0.1:5000
==================================================

  Demo Accounts (password: demo123)
  Student:   nandini@demo.com
  Recruiter: tcs@demo.com
  Admin:     admin@demo.com
```

---

## STEP 7 — Open in Browser

1. Open **Chrome** or any browser
2. Go to: **http://127.0.0.1:5000**
3. You'll see the TalentSync landing page! 🎉

---

## STEP 8 — Try the Demo Accounts

All passwords are: `demo123`

### 🎓 As a Student (nandini@demo.com)
- Login → Dashboard shows matching jobs with % scores
- Click Profile → add/edit your skills
- Click any job → see match breakdown
- Click Apply → application is sent
- Check "My Applications" to track status

### 🏢 As a Recruiter (tcs@demo.com)
- Login → Dashboard shows your job postings
- Click "Post Job" → fill in details + required skills
- Click any job → see ranked list of applicants
- Click 🌟 to shortlist, 🎉 to hire, ❌ to reject

### 🛡️ As Admin (admin@demo.com)
- Login → See all users, jobs, and application stats

---

## How the Matching Works

When a student applies to a job:
1. System reads student's skills list (e.g. Python, React, SQL)
2. Reads job's required skills (e.g. Python, Flask, SQL)
3. Counts how many match → divides by total required → ×100

Example:
- Student has: Python, React, **SQL**
- Job needs: Python, Flask, **SQL**
- Matched: 2 out of 3 = **67% match**

---

## Database

The database (`talentsync.db`) is created automatically when you run the app.
It contains these tables:
- `users` — all accounts
- `profiles` — student skill profiles
- `jobs` — job postings
- `applications` — who applied to what
- `notifications` — messages for users

---

## Making Changes

| What you want to change | Which file to edit |
|------------------------|-------------------|
| Navbar / overall layout | `templates/base.html` |
| Landing page | `templates/index.html` |
| Student dashboard | `templates/dashboard_student.html` |
| Job listing page | `templates/jobs.html` |
| All backend logic | `app.py` |
| Add a new page | Create new template + add route in `app.py` |

---

## Stopping the Server

Press **Ctrl + C** in the terminal to stop the server.

To restart: `python app.py`

---

## Common Problems & Fixes

**Problem:** `pip not found`
**Fix:** Use `pip3 install flask werkzeug` or `python -m pip install flask werkzeug`

**Problem:** `python not found`
**Fix:** Reinstall Python and make sure you checked "Add to PATH"

**Problem:** Port already in use
**Fix:** Change the last line of `app.py` to `app.run(debug=True, port=5001)` and open http://127.0.0.1:5001

**Problem:** Database error on first run
**Fix:** Delete `talentsync.db` and run `python app.py` again

---

## Project Info

| Item | Details |
|------|---------|
| Language | Python 3 |
| Framework | Flask |
| Database | SQLite (file-based, no setup needed) |
| Frontend | HTML, CSS, JavaScript |
| Total Files | 15 files |

**Created by:** Nandini Patel • Dhruvi Darji • Jiya Thakker
