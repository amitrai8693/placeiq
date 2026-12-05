import os
import random
import sys
from datetime import datetime, timedelta, timezone

# Ensure backend is importable regardless of cwd
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# Point SQLite DB to backend/placeiq.db when using default relative sqlite url
os.chdir(BACKEND_DIR)

from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import (  # noqa: E402
    AlumniStory,
    Announcement,
    Application,
    Batch,
    Certification,
    Company,
    Drive,
    Internship,
    Job,
    Notification,
    PlacementHistory,
    Prediction,
    Project,
    Question,
    Quiz,
    QuizAttempt,
    Recruiter,
    RoleCatalog,
    Skill,
    Student,
    StudentSkill,
    User,
)

RNG = random.Random(42)


FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan", "Krishna", "Ishaan",
    "Ananya", "Diya", "Saanvi", "Aadhya", "Pari", "Kiara", "Myra", "Meera", "Riya", "Kavya",
    "Rohan", "Karthik", "Nikhil", "Siddharth", "Pranav", "Varun", "Tanvi", "Sneha", "Pooja", "Neha",
    "Harsh", "Yash", "Dev", "Kunal", "Manish", "Shreya", "Aditi", "Nandini", "Ishita", "Ritika",
]

LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Iyer", "Gupta", "Mehta", "Joshi", "Kulkarni",
    "Singh", "Kumar", "Das", "Bose", "Rao", "Choudhary", "Agarwal", "Malhotra", "Kapoor", "Bhat",
]

BRANCHES = ["CSE", "IT", "ECE", "EEE", "ME", "CE"]
BRANCH_WEIGHTS = [0.32, 0.20, 0.18, 0.12, 0.10, 0.08]

SKILLS_DATA = [
    ("Python", "Programming"), ("Java", "Programming"), ("C++", "Programming"),
    ("JavaScript", "Frontend"), ("TypeScript", "Frontend"), ("React", "Frontend"),
    ("Next.js", "Frontend"), ("Tailwind CSS", "Frontend"), ("HTML/CSS", "Frontend"),
    ("Node.js", "Backend"), ("FastAPI", "Backend"), ("Django", "Backend"),
    ("Spring Boot", "Backend"), ("REST APIs", "Backend"), ("GraphQL", "Backend"),
    ("SQL", "Database"), ("PostgreSQL", "Database"), ("MongoDB", "Database"),
    ("Redis", "Database"), ("Data Structures & Algorithms", "CS Core"),
    ("Operating Systems", "CS Core"), ("DBMS", "CS Core"), ("Computer Networks", "CS Core"),
    ("System Design", "CS Core"), ("OOP", "CS Core"), ("Machine Learning", "AI/ML"),
    ("Deep Learning", "AI/ML"), ("NLP", "AI/ML"), ("PyTorch", "AI/ML"),
    ("Scikit-Learn", "AI/ML"), ("Pandas", "Data"), ("Power BI", "Data"),
    ("Tableau", "Data"), ("Docker", "DevOps"), ("Kubernetes", "DevOps"),
    ("AWS", "Cloud"), ("Linux", "DevOps"), ("Git", "Tools"),
    ("CI/CD", "DevOps"), ("Cybersecurity", "Security"), ("Embedded C", "Hardware"),
    ("MATLAB", "Engineering"), ("AutoCAD", "Engineering"), ("Communication", "Soft Skills"),
    ("Problem Solving", "Soft Skills"),
]

COMPANIES_DATA = [
    ("TechCorp Global", "Software & Cloud", "https://techcorp.example.com", "Enterprise cloud platforms and developer tooling."),
    ("CloudNova Systems", "Cloud Infrastructure", "https://cloudnova.example.com", "Distributed microservices and Kubernetes orchestration."),
    ("QuantEdge Labs", "FinTech", "https://quantedge.example.com", "High-throughput algorithmic trading & payments."),
    ("Veloce AI", "Artificial Intelligence", "https://veloceai.example.com", "Applied NLP, LLM agents, and vision models."),
    ("FinTrust Bank Tech", "Banking Tech", "https://fintrust.example.com", "Core digital banking and fraud analytics."),
    ("NexaGrid Energy", "CleanTech", "https://nexagrid.example.com", "Smart grid telemetry and IoT analytics."),
    ("OrbitCommerce", "E-Commerce", "https://orbitcommerce.example.com", "Marketplace logistics and recommendation systems."),
    ("SiliconPulse", "Semiconductors", "https://siliconpulse.example.com", "Embedded firmware and VLSI verification."),
    ("Aegis Cyber", "Cybersecurity", "https://aegiscyber.example.com", "Zero-trust identity and threat intelligence."),
    ("DataWeave Analytics", "Data Engineering", "https://dataweave.example.com", "Streaming ETL pipelines and BI platforms."),
    ("AeroMech Dynamics", "Automotive & Robotics", "https://aeromech.example.com", "Autonomous mobility and CAD simulation."),
    ("MediSync Health", "HealthTech", "https://medisync.example.com", "Clinical data interoperability and diagnostics AI."),
    ("SparkStack", "SaaS", "https://sparkstack.example.com", "B2B workflow automation for modern teams."),
    ("BlueWave Telecom", "Telecommunications", "https://bluewave.example.com", "5G edge networking and SDN controllers."),
    ("Apex Consulting", "IT Consulting", "https://apexconsulting.example.com", "Enterprise digital transformation and ERP."),
]

ROLES_CATALOG_DATA = [
    ("Software Development Engineer", ["Data Structures & Algorithms", "Python", "Java", "SQL", "System Design", "Git", "REST APIs"], 11.5, "Full-cycle backend/fullstack product engineering."),
    ("Frontend Engineer", ["JavaScript", "TypeScript", "React", "HTML/CSS", "Tailwind CSS", "REST APIs", "Git"], 9.0, "Interactive web apps, accessibility, and design systems."),
    ("Backend Engineer", ["Python", "FastAPI", "Node.js", "PostgreSQL", "Redis", "Docker", "REST APIs"], 10.5, "Scalable APIs, databases, and distributed services."),
    ("Full Stack Developer", ["TypeScript", "React", "Node.js", "PostgreSQL", "Docker", "Git", "REST APIs"], 10.0, "End-to-end web feature delivery across UI and APIs."),
    ("Machine Learning Engineer", ["Python", "Machine Learning", "Scikit-Learn", "PyTorch", "Pandas", "SQL", "Docker"], 13.5, "Production ML pipelines, feature engineering, and inference."),
    ("Data Scientist", ["Python", "Pandas", "Machine Learning", "SQL", "Scikit-Learn", "Tableau", "Communication"], 12.0, "Statistical modeling, experimentation, and business insights."),
    ("Data Analyst", ["SQL", "Python", "Pandas", "Power BI", "Tableau", "Communication"], 7.5, "Dashboards, KPI tracking, and exploratory analysis."),
    ("Data Engineer", ["Python", "SQL", "PostgreSQL", "MongoDB", "Docker", "AWS", "Linux"], 11.0, "Reliable batch & streaming data pipelines."),
    ("DevOps Engineer", ["Linux", "Docker", "Kubernetes", "AWS", "CI/CD", "Git", "Python"], 11.0, "Infrastructure automation, observability, and deployment."),
    ("Cloud Solutions Engineer", ["AWS", "Docker", "Kubernetes", "Linux", "Computer Networks", "Python"], 10.5, "Cloud architecture, reliability, and cost optimization."),
    ("AI / NLP Engineer", ["Python", "NLP", "Deep Learning", "PyTorch", "FastAPI", "REST APIs"], 14.0, "Text understanding, RAG pipelines, and generative AI."),
    ("Cybersecurity Analyst", ["Cybersecurity", "Computer Networks", "Linux", "Python", "Operating Systems"], 9.5, "Vulnerability assessment, SOC monitoring, and hardening."),
    ("QA Automation Engineer", ["Python", "Java", "JavaScript", "REST APIs", "CI/CD", "Git"], 7.0, "Automated test frameworks and release quality gates."),
    ("Mobile App Developer", ["TypeScript", "React", "Java", "REST APIs", "Git"], 9.0, "Cross-platform and native mobile applications."),
    ("Site Reliability Engineer", ["Linux", "Docker", "Kubernetes", "Python", "System Design", "Computer Networks"], 12.5, "SLOs, incident automation, and distributed systems."),
    ("Embedded Systems Engineer", ["C++", "Embedded C", "Operating Systems", "Linux", "Computer Networks"], 8.5, "Firmware development and real-time hardware interfacing."),
    ("Database Administrator", ["SQL", "PostgreSQL", "MongoDB", "Redis", "Linux", "DBMS"], 8.0, "Database tuning, replication, and backup resilience."),
    ("Product Analyst", ["SQL", "Power BI", "Tableau", "Communication", "Problem Solving"], 8.0, "Funnel metrics, A/B testing, and product strategy."),
    ("Graduate Engineer Trainee (Core)", ["MATLAB", "AutoCAD", "Problem Solving", "Communication", "Python"], 6.0, "Core engineering design, manufacturing, and operations."),
    ("Associate Technology Consultant", ["SQL", "Python", "Communication", "Problem Solving", "REST APIs"], 7.2, "Client solutioning, integration, and delivery."),
]


def build_quiz_questions(category: str, quiz_idx: int) -> list[dict]:
    templates = {
        "Aptitude": [
            ("If a train {a}m long crosses a pole in {t}s, what is its speed in km/h?", None, [], "Speed = Distance / Time = (m/s) * 18/5."),
            ("A student scores {p}% in an exam of {m} marks. How many marks did they score?", None, [], "Marks = (Percentage / 100) * Total Marks."),
            ("Simple interest on Rs.{p}00 at {r}% p.a. for {t} years is:", None, [], "SI = (P * R * T) / 100."),
            ("Ratio of A:B is {x}:{y} and sum is {s}. Find A.", None, [], "A = Total * x / (x + y)."),
            ("A pipe fills a tank in {h} hours. In 1 hour it fills:", None, [], "Work done in 1 hour is the reciprocal of total hours."),
        ],
        "Logical": [
            ("Find the next term in the series: {a}, {b}, {c}, {d}, ?", None, [], "Observe the constant arithmetic progression."),
            ("If CODING is coded by shifting each letter +1, what is DATA?", lambda: "EBUB", ["ECUC", "CZSZ", "DBUB"], "Shift each letter forward by 1 in the alphabet: D->E, A->B, T->U, A->B."),
            ("Pointing to a photo, Raj says 'He is the son of my mother's only son'. Who is he to Raj?", lambda: "Son", ["Brother", "Nephew", "Cousin"], "Raj's mother's only son is Raj himself; hence his son."),
            ("All engineers are logical. Some logical people are coders. Which must be true?", lambda: "Some logical people are engineers", ["All coders are engineers", "No engineer is a coder", "All logical people are coders"], "Conversion of universal affirmative 'All A are B' gives 'Some B are A'."),
            ("Odd one out among {x}, {y}, {z}, {w} where one is not a square:", None, [], "Three numbers are perfect squares; the target is not."),
        ],
        "Verbal": [
            ("Choose the closest synonym for 'METICULOUS':", lambda: "Thorough", ["Careless", "Hasty", "Vague"], "Meticulous means showing great attention to detail; thorough."),
            ("Choose the antonym of 'MITIGATE':", lambda: "Aggravate", ["Alleviate", "Soothe", "Reduce"], "Mitigate means to make less severe; aggravate means to worsen."),
            ("Identify the grammatically correct sentence:", lambda: "Neither the manager nor the developers were available.", ["Neither the manager nor the developers was available.", "Neither the manager or the developers were available.", "Neither the manager nor the developers is available."], "With 'neither...nor', the verb agrees with the nearer plural subject 'developers'."),
            ("Fill in the blank: The deployment was delayed ___ a critical dependency conflict.", lambda: "due to", ["because", "despite of", "among"], "'Due to' introduces a noun phrase cause."),
            ("One-word substitution for 'A person who speaks many languages':", lambda: "Polyglot", ["Monologue", "Pedant", "Altruist"], "Polyglot refers to someone fluent in multiple languages."),
        ],
        "DSA": [
            ("What is the worst-case time complexity of Binary Search on a sorted array of size n?", lambda: "O(log n)", ["O(n)", "O(n log n)", "O(1)"], "Each step halves the remaining search interval."),
            ("Which data structure is used for Breadth-First Search (BFS) of a graph?", lambda: "Queue", ["Stack", "Priority Queue", "Union-Find"], "BFS explores neighbors level by level using FIFO Queue."),
            ("In a min-heap with n elements, finding the minimum element takes:", lambda: "O(1)", ["O(log n)", "O(n)", "O(n log n)"], "The minimum element is always at the root of the min-heap."),
            ("Which sorting algorithm has guaranteed O(n log n) worst-case time complexity?", lambda: "Merge Sort", ["Quick Sort", "Insertion Sort", "Bubble Sort"], "Merge Sort divides and merges in O(n log n) across all inputs."),
            ("Detecting a cycle in a linked list in O(1) space uses:", lambda: "Floyd's slow and fast pointers", ["HashSet of nodes", "Recursion stack", "Binary search"], "Two-pointer tortoise and hare detects cycles in O(1) extra space."),
        ],
        "CS Core": [
            ("Which normal form eliminates transitive functional dependencies?", lambda: "3NF", ["1NF", "2NF", "UNF"], "Third Normal Form (3NF) removes transitive dependencies on non-prime attributes."),
            ("Which scheduling algorithm can cause starvation for long processes?", lambda: "Shortest Job First (SJF)", ["Round Robin", "FCFS", "FIFO"], "Continuous arrival of short jobs can starve long jobs in SJF."),
            ("Which HTTP status code indicates authenticated user lacks permission?", lambda: "403 Forbidden", ["401 Unauthorized", "404 Not Found", "422 Unprocessable"], "401 is unauthenticated; 403 means authenticated but forbidden by RBAC."),
            ("In TCP, what prevents a fast sender from overwhelming a slow receiver?", lambda: "Flow control (sliding window)", ["DNS caching", "ARP broadcast", "UDP checksum"], "TCP flow control uses the receiver advertised window size."),
            ("Which ACID property guarantees committed data survives a crash?", lambda: "Durability", ["Atomicity", "Isolation", "Consistency"], "Durability ensures committed transactions persist across power/system failures."),
        ],
    }

    questions = []
    pool = templates[category]
    for i in range(25):
        tpl = pool[i % len(pool)]
        q_text = tpl[0]
        if category == "Aptitude":
            idx = i % 5
            if idx == 0:
                a = 100 + i * 20
                t = 10 + (i % 5) * 2
                ans = f"{round(a / t * 3.6, 1)} km/h"
                q_text = q_text.format(a=a, t=t)
                wrongs = [f"{round(a / t * 3.6, 1) + 9} km/h", f"{round(a / t * 3.6, 1) - 6} km/h", "50 km/h"]
            elif idx == 1:
                p = 60 + (i % 7) * 5
                m = 200 + (i % 4) * 100
                ans = str(int(p * m / 100))
                q_text = q_text.format(p=p, m=m)
                wrongs = [str(int(p * m / 100) + 12), str(int(p * m / 100) - 8), str(int(p * m / 100) + 20)]
            elif idx == 2:
                p = 10 + (i % 6) * 5
                r = 5 + (i % 4)
                t = 2 + (i % 3)
                ans = f"Rs.{p * r * t}"
                q_text = q_text.format(p=p, r=r, t=t)
                wrongs = [f"Rs.{p * r * t + 150}", f"Rs.{p * r * t - 100}", f"Rs.{p * (r + 1) * t}"]
            elif idx == 3:
                x, y = 2 + (i % 3), 3 + (i % 2)
                s = (x + y) * (10 + i)
                ans = str(int(s * x / (x + y)))
                q_text = q_text.format(x=x, y=y, s=s)
                wrongs = [str(int(s * y / (x + y))), str(int(s / (x + y))), str(int(s * x / (x + y)) + 5)]
            else:
                h = 4 + (i % 8)
                ans = f"1/{h}"
                q_text = q_text.format(h=h)
                wrongs = [f"1/{h + 2}", f"2/{h}", f"1/{max(1, h - 1)}"]
        elif category == "Logical" and i % 5 == 0:
            step = 3 + (i % 5)
            a = 2 + i
            b, c, d, nxt = a + step, a + 2 * step, a + 3 * step, a + 4 * step
            q_text = q_text.format(a=a, b=b, c=c, d=d)
            ans = str(nxt)
            wrongs = [str(nxt + 3), str(nxt - 2), str(nxt + 7)]
        elif category == "Logical" and i % 5 == 4:
            w = 19 + i * 2
            q_text = q_text.format(x=16, y=25, z=36, w=w)
            ans = str(w)
            wrongs = ["16", "25", "36"]
        else:
            q_text = f"[Set {quiz_idx}-{i+1}] {q_text}"
            ans = tpl[1]()
            wrongs = tpl[2]

        options = [ans] + wrongs[:3]
        RNG.shuffle(options)
        correct_idx = options.index(ans)
        diff = ["Easy", "Medium", "Hard"][i % 3]
        questions.append(
            {
                "text": q_text,
                "options": options,
                "correct_index": correct_idx,
                "explanation": tpl[3],
                "difficulty": diff,
            }
        )
    return questions


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(User).count() > 0:
            print("Database already seeded. Skipping duplicate seed.")
            return

        print("Seeding PlaceIQ database...")
        now = datetime.now(timezone.utc)

        admin_hash = hash_password("Admin@123")
        recruiter_hash = hash_password("Recruiter@123")
        student_hash = hash_password("Student@123")

        # 1. Admin
        admin = User(
            name="Dr. Meera Kulkarni (TPO)",
            email="tpo@placeiq.edu",
            password_hash=admin_hash,
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.flush()

        # 2. Skills
        skill_objs = []
        for s_name, s_cat in SKILLS_DATA:
            sk = Skill(name=s_name, category=s_cat)
            db.add(sk)
            skill_objs.append(sk)
        db.flush()
        skill_by_name = {s.name: s for s in skill_objs}

        # 3. Roles Catalog (20 roles)
        for r_name, req_skills, avg_lpa, desc in ROLES_CATALOG_DATA:
            db.add(
                RoleCatalog(
                    name=r_name,
                    required_skills=req_skills,
                    avg_salary_lpa=avg_lpa,
                    description=desc,
                )
            )

        # 4. Companies (15) & Recruiters (2)
        company_objs = []
        for idx, (c_name, ind, web, desc) in enumerate(COMPANIES_DATA, start=1):
            comp = Company(
                name=c_name,
                industry=ind,
                website=web,
                description=desc,
                logo_url=f"https://api.dicebear.com/7.x/initials/svg?seed={c_name.replace(' ', '')}",
            )
            db.add(comp)
            company_objs.append(comp)
        db.flush()

        for r_idx, (r_email, r_name, comp) in enumerate(
            [
                ("recruiter1@techcorp.com", "Vikram Malhotra", company_objs[0]),
                ("recruiter2@cloudnova.io", "Priya Nair", company_objs[1]),
            ],
            start=1,
        ):
            r_user = User(
                name=r_name,
                email=r_email,
                password_hash=recruiter_hash,
                role="recruiter",
                is_active=True,
            )
            db.add(r_user)
            db.flush()
            db.add(Recruiter(user_id=r_user.id, company_id=comp.id))

        # 4b. Seed MCA FY Batches A-E
        for div in ("A", "B", "C", "D", "E"):
            db.add(Batch(program="MCA", year="FY", division=div, student_count=0))
        db.flush()

        # 5. Optional Demo Students (150) — gated behind SEED_DEMO_DATA=true
        seed_demo = os.environ.get("SEED_DEMO_DATA", "").lower() == "true" or get_settings().SEED_DEMO_DATA
        student_objs = []
        role_names = [r[0] for r in ROLES_CATALOG_DATA[:10]]
        if seed_demo:
            for i in range(1, 151):
                fname = FIRST_NAMES[(i - 1) % len(FIRST_NAMES)]
                lname = LAST_NAMES[((i - 1) * 3) % len(LAST_NAMES)]
                branch = RNG.choices(BRANCHES, weights=BRANCH_WEIGHTS, k=1)[0]
                cgpa = round(min(9.9, max(5.2, RNG.gauss(7.85, 0.95))), 2)
                backlogs = 0 if cgpa >= 7.0 or RNG.random() < 0.72 else RNG.choice([1, 1, 2, 3])
                tenth = round(min(98.5, max(62.0, cgpa * 9.5 + RNG.uniform(-4, 6))), 1)
                twelfth = round(min(98.0, max(60.0, cgpa * 9.2 + RNG.uniform(-5, 6))), 1)

                u = User(
                    name=f"{fname} {lname}",
                    email=f"student{i}@placeiq.edu",
                    password_hash=student_hash,
                    role="student",
                    is_active=True,
                )
                db.add(u)
                db.flush()

                target = role_names[i % len(role_names)]
                st = Student(
                    user_id=u.id,
                    roll_no=f"{branch}2026{i:03d}",
                    display_name=f"{fname} {lname}",
                    program="B.Tech",
                    year="BE",
                    batch_division=RNG.choice(["A", "B", "C", "D", "E"]),
                    academic_year="2025-26",
                    semester=8,
                    profile_claimed=True,
                    branch=branch,
                    passout_year=2026,
                    cgpa=cgpa,
                    backlogs=backlogs,
                    tenth_pct=tenth,
                    twelfth_pct=twelfth,
                    phone=f"+91 98{RNG.randint(10000000, 99999999)}",
                    github_url=f"https://github.com/{fname.lower()}{i}",
                    linkedin_url=f"https://linkedin.com/in/{fname.lower()}-{lname.lower()}-{i}",
                    target_role=target,
                    about=f"Final-year {branch} undergraduate passionate about {target} and scalable problem solving.",
                )
                db.add(st)
                student_objs.append(st)

                # Assign 5-9 skills
                chosen_skills = RNG.sample(skill_objs, k=RNG.randint(5, 9))
                for sk in chosen_skills:
                    lvl = RNG.randint(2, 5) if cgpa >= 7.5 else RNG.randint(1, 4)
                    db.add(StudentSkill(student_id=u.id, skill_id=sk.id, level=lvl))

                # Assign 1-3 projects
                for p_idx in range(RNG.randint(1, 3)):
                    db.add(
                        Project(
                            student_id=u.id,
                            title=f"{['Smart', 'Cloud', 'AI', 'Distributed', 'Real-Time'][p_idx % 5]} {target.split()[0]} Platform {p_idx+1}",
                            description="Built end-to-end architecture with automated tests, REST APIs, and responsive analytics dashboard.",
                            tech_stack=", ".join([s.name for s in chosen_skills[:3]]),
                            link=f"https://github.com/{fname.lower()}{i}/project-{p_idx+1}",
                        )
                    )

                # Internships for ~55% of students
                if RNG.random() < 0.55:
                    db.add(
                        Internship(
                            student_id=u.id,
                            company=RNG.choice(COMPANIES_DATA)[0],
                            role=f"{target} Intern",
                            duration_months=RNG.choice([2, 3, 6]),
                            description="Contributed to production sprint deliverables, API optimization, and unit test coverage.",
                        )
                    )

                # Certifications
                if RNG.random() < 0.7:
                    db.add(
                        Certification(
                            student_id=u.id,
                            title=RNG.choice([
                                "AWS Certified Cloud Practitioner",
                                "Google Data Analytics Professional",
                                "DeepLearning.AI ML Specialization",
                                "Meta Front-End Developer",
                                "Oracle Java Foundations",
                            ]),
                            issuer=RNG.choice(["AWS", "Coursera", "Google", "NPTEL"]),
                            year=RNG.choice([2024, 2025, 2026]),
                            link="https://credentials.example.com/cert",
                        )
                    )

                # Initial ML prediction snapshot
                prob = round(min(96.0, max(18.0, (cgpa - 5.0) * 16.0 - backlogs * 14.0 + RNG.uniform(-6, 8))), 1)
                risk = "Low" if prob >= 70 else "Medium" if prob >= 45 else "High"
                band = "10-16 LPA" if prob >= 80 else "6-10 LPA" if prob >= 55 else "3.5-6 LPA"
                db.add(
                    Prediction(
                        student_id=u.id,
                        probability=prob,
                        risk_level=risk,
                        predicted_package_band=band,
                        factors=[
                            {"feature": "CGPA", "impact": round((cgpa - 7.5) * 0.08, 3), "direction": "positive" if cgpa >= 7.5 else "negative"},
                            {"feature": "Backlogs", "impact": round(-backlogs * 0.12, 3), "direction": "negative" if backlogs > 0 else "positive"},
                            {"feature": "Skills & Projects", "impact": 0.065, "direction": "positive"},
                        ],
                        model_version="seed-baseline-v1",
                    )
                )
            db.flush()

        # 6. Jobs (30) & Drives (12)
        job_objs = []
        job_titles = [
            "Software Development Engineer I",
            "Associate Full Stack Engineer",
            "ML & Data Science Trainee",
            "Cloud & DevOps Associate",
            "Frontend React Developer",
            "Backend Python/FastAPI Engineer",
            "Data Analyst - Campus Hire",
            "Embedded Systems Engineer",
            "Cybersecurity Associate",
            "Graduate Engineer Trainee",
        ]
        for j_idx in range(30):
            comp = company_objs[j_idx % len(company_objs)]
            role_entry = ROLES_CATALOG_DATA[j_idx % len(ROLES_CATALOG_DATA)]
            title = job_titles[j_idx % len(job_titles)]
            min_cgpa = RNG.choice([6.0, 6.5, 7.0, 7.5, 8.0])
            max_back = RNG.choice([0, 0, 1])
            branches = ["MCA", "CSE", "IT", "ECE"] if min_cgpa >= 7.0 else ["MCA"] + BRANCHES
            lpa = round(role_entry[2] + RNG.uniform(-1.5, 4.5), 1)
            job = Job(
                company_id=comp.id,
                title=title,
                description=f"Join {comp.name} as {title}. Work with modern stacks including {', '.join(role_entry[1][:4])}.",
                required_skills=role_entry[1],
                package_lpa=max(4.5, lpa),
                location=RNG.choice(["Bengaluru", "Hyderabad", "Pune", "Gurugram", "Remote"]),
                job_type=RNG.choice(["Full-Time", "Full-Time", "Internship + PPO"]),
                min_cgpa=min_cgpa,
                max_backlogs=max_back,
                allowed_branches=branches,
                deadline=now + timedelta(days=RNG.randint(10, 45)),
                status="open",
            )
            db.add(job)
            job_objs.append(job)
        db.flush()

        for d_idx in range(12):
            db.add(
                Drive(
                    job_id=job_objs[d_idx].id,
                    drive_date=now + timedelta(days=3 + d_idx * 3),
                    mode=RNG.choice(["On-Campus", "Virtual", "Hybrid"]),
                    rounds=["Online Assessment", "Technical Round 1", "Technical Round 2", "HR Interview"],
                    status="scheduled" if d_idx < 9 else "completed",
                )
            )

        # 7. Applications (400) — only when demo students exist
        statuses = ["applied", "shortlisted", "interview", "selected", "rejected"]
        status_weights = [0.35, 0.25, 0.16, 0.14, 0.10]
        app_pairs = set()
        created_apps = 0
        attempts = 0
        while student_objs and created_apps < 400 and attempts < 5000:
            attempts += 1
            st = RNG.choice(student_objs)
            jb = RNG.choice(job_objs)
            if (st.user_id, jb.id) in app_pairs:
                continue
            if st.cgpa < jb.min_cgpa or st.backlogs > jb.max_backlogs or st.branch not in jb.allowed_branches:
                continue
            app_pairs.add((st.user_id, jb.id))
            status = RNG.choices(statuses, weights=status_weights, k=1)[0]
            match_sc = round(min(98.0, max(52.0, 62.0 + (st.cgpa - 6.0) * 6.5 + RNG.uniform(-8, 12))), 1)
            applied_dt = now - timedelta(days=RNG.randint(1, 35))
            db.add(
                Application(
                    student_id=st.user_id,
                    job_id=jb.id,
                    status=status,
                    match_score=match_sc,
                    remarks="Strong problem-solving skills." if status in ("shortlisted", "selected") else "",
                    applied_at=applied_dt,
                    updated_at=applied_dt + timedelta(days=RNG.randint(0, 5)),
                )
            )
            created_apps += 1

        # 8. Quizzes (10 quizzes -> 250 questions) & sample QuizAttempts
        categories = ["Aptitude", "Logical", "Verbal", "DSA", "CS Core"]
        quiz_objs = []
        for cat in categories:
            for q_num in (1, 2):
                qz = Quiz(category=cat, title=f"{cat} Placement Sprint #{q_num}")
                db.add(qz)
                db.flush()
                quiz_objs.append(qz)
                for q_data in build_quiz_questions(cat, q_num):
                    db.add(Question(quiz_id=qz.id, **q_data))

        for st in student_objs[:60]:
            for qz in RNG.sample(quiz_objs, k=3):
                sc = round(min(100.0, max(32.0, 50.0 + (st.cgpa - 6.5) * 9.0 + RNG.uniform(-12, 16))), 1)
                db.add(
                    QuizAttempt(
                        student_id=st.user_id,
                        quiz_id=qz.id,
                        score=sc,
                        time_taken=RNG.randint(180, 600),
                        answers=[],
                        created_at=now - timedelta(days=RNG.randint(1, 20)),
                    )
                )

        # 9. Alumni Stories (10)
        alumni_data = [
            ("Anirudh Deshmukh", 2024, "CSE", "TechCorp Global", 18.5, "Focused on DSA consistency and built 2 deployed full-stack projects.", "Master trees, graphs, and explain trade-offs clearly during system design."),
            ("Sneha Chatterjee", 2024, "IT", "Veloce AI", 21.0, "Published an NLP capstone and contributed to open-source FastAPI tools.", "Know your resume projects line-by-line, especially evaluation metrics."),
            ("Karthik Subramanian", 2023, "ECE", "SiliconPulse", 14.0, "Bridged embedded C with Python test automation.", "Revise OS concepts, memory layout, and pointers thoroughly."),
            ("Rhea Kapoor", 2025, "CSE", "QuantEdge Labs", 24.5, "Solved 350+ medium/hard problems and practiced timed mocks.", "Think aloud while coding; edge cases matter as much as optimal Big-O."),
            ("Siddharth Jain", 2024, "IT", "CloudNova Systems", 16.0, "Got AWS & Docker certified and built a CI/CD pipeline project.", "Understand Linux networking, containers, and SQL indexing."),
            ("Divya Menon", 2025, "CSE", "OrbitCommerce", 19.2, "Led college coding club and completed a 6-month summer internship.", "Prepare STAR-format stories for behavioral rounds."),
            ("Arpit Tiwari", 2023, "EEE", "NexaGrid Energy", 11.5, "Applied Python data pipelines to smart-meter telemetry.", "Demonstrate curiosity about the company's product domain."),
            ("Meghna Rao", 2024, "CSE", "FinTrust Bank Tech", 15.0, "Focused on DBMS transactions, Java Spring Boot, and REST security.", "Never skip CS Core fundamentals like ACID and TCP/IP."),
            ("Prateek Bansal", 2025, "ME", "AeroMech Dynamics", 10.5, "Combined CAD automation with Python simulation scripts.", "Highlight measurable impact in every project bullet."),
            ("Niharika Joshi", 2024, "IT", "DataWeave Analytics", 13.8, "Built real-time BI dashboards and mastered SQL window functions.", "Practice SQL joins, CTEs, and explaining business KPIs."),
        ]
        for a_name, a_batch, a_branch, a_comp, a_lpa, a_story, a_tips in alumni_data:
            db.add(
                AlumniStory(
                    name=a_name,
                    batch=a_batch,
                    branch=a_branch,
                    company=a_comp,
                    package_lpa=a_lpa,
                    story=a_story,
                    interview_tips=a_tips,
                )
            )

        # 10. Placement History (1000 rows for ML training & historical stats)
        company_names = [c[0] for c in COMPANIES_DATA]
        for h_idx in range(1000):
            cgpa = round(min(9.95, max(5.0, RNG.gauss(7.6, 1.05))), 2)
            backlogs = 0 if cgpa >= 7.2 or RNG.random() < 0.7 else RNG.choice([1, 1, 2, 3])
            tenth = round(min(99.0, max(55.0, cgpa * 9.3 + RNG.uniform(-7, 7))), 1)
            twelfth = round(min(99.0, max(55.0, cgpa * 9.1 + RNG.uniform(-8, 7))), 1)
            projects_cnt = RNG.choices([0, 1, 2, 3, 4, 5], weights=[0.05, 0.18, 0.34, 0.25, 0.12, 0.06])[0]
            intern_cnt = RNG.choices([0, 1, 2], weights=[0.42, 0.45, 0.13])[0]
            cert_cnt = RNG.choices([0, 1, 2, 3], weights=[0.25, 0.40, 0.25, 0.10])[0]
            skills_cnt = RNG.randint(2, 11)
            avg_skill = round(min(5.0, max(1.5, 2.2 + (cgpa - 6.0) * 0.45 + RNG.uniform(-0.5, 0.6))), 2)
            apt_avg = round(min(98.0, max(25.0, 42.0 + (cgpa - 5.5) * 8.5 + RNG.uniform(-14, 14))), 1)
            code_avg = round(min(98.0, max(20.0, 35.0 + projects_cnt * 7.5 + (cgpa - 6.0) * 6.0 + RNG.uniform(-15, 15))), 1)
            comm_score = round(min(10.0, max(3.0, 5.2 + intern_cnt * 1.1 + RNG.uniform(-1.5, 2.0))), 1)

            # Ground-truth latent placement score (strictly no protected attributes)
            logit = (
                (cgpa - 7.1) * 1.35
                - backlogs * 1.45
                + (projects_cnt - 1.5) * 0.48
                + intern_cnt * 0.95
                + cert_cnt * 0.28
                + (skills_cnt - 5) * 0.18
                + (avg_skill - 3.0) * 0.55
                + (apt_avg - 60.0) * 0.035
                + (code_avg - 55.0) * 0.042
                + (comm_score - 6.5) * 0.45
                + RNG.gauss(0, 0.65)
            )
            placed = 1 if logit > 0.25 else 0
            pkg = round(min(28.0, max(3.6, 4.5 + max(0, logit) * 2.4 + intern_cnt * 1.2 + RNG.uniform(-0.8, 1.5))), 1) if placed else 0.0

            db.add(
                PlacementHistory(
                    student_id=None,
                    company=RNG.choice(company_names) if placed else "Unplaced",
                    package_lpa=pkg,
                    year=RNG.choice([2022, 2023, 2024, 2025]),
                    cgpa=cgpa,
                    backlogs=backlogs,
                    tenth_pct=tenth,
                    twelfth_pct=twelfth,
                    projects_count=projects_cnt,
                    internships_count=intern_cnt,
                    certifications_count=cert_cnt,
                    skills_count=skills_cnt,
                    avg_skill_level=avg_skill,
                    aptitude_avg=apt_avg,
                    coding_avg=code_avg,
                    communication_score=comm_score,
                    placed=placed,
                )
            )

        # 11. Announcements & Sample Notifications
        db.add_all(
            [
                Announcement(
                    title="TechCorp Global Campus Drive — Pre-Placement Talk",
                    body="Eligible CSE/IT/ECE students (CGPA >= 7.0, 0 backlogs) are invited to Auditorium A.",
                    event_date=now + timedelta(days=3),
                    category="Drive",
                    created_by=admin.id,
                ),
                Announcement(
                    title="Resume Clinic & AI ATS Check Deadline",
                    body="Upload your latest PDF resume in PlaceIQ Resume Analyzer before Friday 5 PM.",
                    event_date=now + timedelta(days=5),
                    category="Workshop",
                    created_by=admin.id,
                ),
                Announcement(
                    title="Mock Interview Marathon Week",
                    body="Complete at least 2 AI Mock Interviews across Technical and Behavioral tracks.",
                    event_date=now + timedelta(days=7),
                    category="Practice",
                    created_by=admin.id,
                ),
            ]
        )

        for st in student_objs[:10]:
            db.add(
                Notification(
                    user_id=st.user_id,
                    title="New Campus Drive Open: TechCorp Global",
                    body="Check your eligibility and submit your one-click application before the deadline.",
                    type="drive",
                )
            )

        db.commit()
        print("PlaceIQ database seeded successfully!")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
