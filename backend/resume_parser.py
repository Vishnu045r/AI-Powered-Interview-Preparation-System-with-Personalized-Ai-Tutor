import io
import os
import re
from typing import Dict, List, Any, Optional
import pdfplumber
import ai_engine
import document_reader
import rag_engine
from question_bank import LEARNING_RESOURCES

# ---------------------------------------------------------------------------
# Comprehensive skill definitions with canonical display names and topics
# ---------------------------------------------------------------------------
SKILL_DEFINITIONS: Dict[str, Dict[str, str]] = {
    # Programming Languages
    "python":              {"display": "Python", "topic": "programming"},
    "java":                {"display": "Java", "topic": "programming"},
    "c++":                 {"display": "C++", "topic": "programming"},
    "cpp":                 {"display": "C++", "topic": "programming"},
    "c#":                  {"display": "C#", "topic": "programming"},
    "c language":          {"display": "C", "topic": "programming"},
    "golang":              {"display": "Go", "topic": "programming"},
    "go":                  {"display": "Go", "topic": "programming"},
    "rust":                {"display": "Rust", "topic": "programming"},
    "javascript":          {"display": "JavaScript", "topic": "web"},
    "typescript":          {"display": "TypeScript", "topic": "web"},
    "kotlin":              {"display": "Kotlin", "topic": "mobile"},
    "swift":               {"display": "Swift", "topic": "mobile"},
    "php":                 {"display": "PHP", "topic": "web"},
    "ruby":                {"display": "Ruby", "topic": "web"},

    # Frontend
    "react":               {"display": "React", "topic": "frontend"},
    "react.js":            {"display": "React", "topic": "frontend"},
    "reactjs":             {"display": "React", "topic": "frontend"},
    "next.js":             {"display": "Next.js", "topic": "frontend"},
    "nextjs":              {"display": "Next.js", "topic": "frontend"},
    "vue":                 {"display": "Vue.js", "topic": "frontend"},
    "vue.js":              {"display": "Vue.js", "topic": "frontend"},
    "angular":             {"display": "Angular", "topic": "frontend"},
    "html":                {"display": "HTML5", "topic": "frontend"},
    "html5":               {"display": "HTML5", "topic": "frontend"},
    "css":                 {"display": "CSS3", "topic": "frontend"},
    "css3":                {"display": "CSS3", "topic": "frontend"},
    "tailwind":            {"display": "Tailwind CSS", "topic": "frontend"},
    "tailwind css":        {"display": "Tailwind CSS", "topic": "frontend"},
    "bootstrap":           {"display": "Bootstrap", "topic": "frontend"},
    "redux":               {"display": "Redux", "topic": "frontend"},

    # Backend & Frameworks
    "node.js":             {"display": "Node.js", "topic": "backend"},
    "nodejs":              {"display": "Node.js", "topic": "backend"},
    "express":             {"display": "Express.js", "topic": "backend"},
    "express.js":          {"display": "Express.js", "topic": "backend"},
    "django":              {"display": "Django", "topic": "backend"},
    "flask":               {"display": "Flask", "topic": "backend"},
    "fastapi":             {"display": "FastAPI", "topic": "backend"},
    "spring boot":         {"display": "Spring Boot", "topic": "backend"},
    "springboot":          {"display": "Spring Boot", "topic": "backend"},
    "graphql":             {"display": "GraphQL", "topic": "backend"},
    "rest api":            {"display": "REST APIs", "topic": "backend"},
    "restful api":         {"display": "REST APIs", "topic": "backend"},
    "rest apis":           {"display": "REST APIs", "topic": "backend"},
    "microservices":       {"display": "Microservices", "topic": "backend"},

    # Databases & Caching
    "sql":                 {"display": "SQL", "topic": "database"},
    "mysql":               {"display": "MySQL", "topic": "database"},
    "postgresql":          {"display": "PostgreSQL", "topic": "database"},
    "postgres":            {"display": "PostgreSQL", "topic": "database"},
    "mongodb":             {"display": "MongoDB", "topic": "database"},
    "redis":               {"display": "Redis", "topic": "database"},
    "sqlite":              {"display": "SQLite", "topic": "database"},
    "oracle":              {"display": "Oracle DB", "topic": "database"},
    "dbms":                {"display": "DBMS", "topic": "database"},
    "database":            {"display": "Databases", "topic": "database"},

    # Core Computer Science
    "data structures":     {"display": "Data Structures", "topic": "dsa"},
    "algorithms":          {"display": "Algorithms", "topic": "dsa"},
    "dsa":                 {"display": "Data Structures & Algorithms", "topic": "dsa"},
    "oop":                 {"display": "Object-Oriented Programming", "topic": "oop"},
    "object-oriented":     {"display": "Object-Oriented Programming", "topic": "oop"},
    "operating system":    {"display": "Operating Systems", "topic": "os"},
    "operating systems":   {"display": "Operating Systems", "topic": "os"},
    "system design":       {"display": "System Design", "topic": "system_design"},
    "computer networks":   {"display": "Computer Networks", "topic": "os"},

    # AI, ML & Data
    "machine learning":    {"display": "Machine Learning", "topic": "ai_ml"},
    "deep learning":       {"display": "Deep Learning", "topic": "ai_ml"},
    "pytorch":             {"display": "PyTorch", "topic": "ai_ml"},
    "tensorflow":          {"display": "TensorFlow", "topic": "ai_ml"},
    "keras":               {"display": "Keras", "topic": "ai_ml"},
    "pandas":              {"display": "Pandas", "topic": "data"},
    "numpy":               {"display": "NumPy", "topic": "data"},
    "scikit-learn":        {"display": "Scikit-Learn", "topic": "ai_ml"},
    "sklearn":             {"display": "Scikit-Learn", "topic": "ai_ml"},
    "nlp":                 {"display": "Natural Language Processing", "topic": "ai_ml"},
    "computer vision":     {"display": "Computer Vision", "topic": "ai_ml"},
    "llm":                 {"display": "Large Language Models", "topic": "ai_ml"},
    "data visualization":  {"display": "Data Visualization", "topic": "data"},
    "power bi":            {"display": "Power BI", "topic": "data"},
    "tableau":             {"display": "Tableau", "topic": "data"},
    "statistics":          {"display": "Statistics", "topic": "data"},

    # Cloud, DevOps & Tools
    "aws":                 {"display": "AWS", "topic": "cloud"},
    "amazon web services": {"display": "AWS", "topic": "cloud"},
    "azure":               {"display": "Microsoft Azure", "topic": "cloud"},
    "gcp":                 {"display": "Google Cloud Platform", "topic": "cloud"},
    "google cloud":        {"display": "Google Cloud Platform", "topic": "cloud"},
    "docker":              {"display": "Docker", "topic": "devops"},
    "kubernetes":          {"display": "Kubernetes", "topic": "devops"},
    "k8s":                 {"display": "Kubernetes", "topic": "devops"},
    "ci/cd":               {"display": "CI/CD", "topic": "devops"},
    "jenkins":             {"display": "Jenkins", "topic": "devops"},
    "git":                 {"display": "Git", "topic": "tools"},
    "github":              {"display": "GitHub", "topic": "tools"},
    "linux":               {"display": "Linux", "topic": "tools"},

    # Mobile
    "flutter":             {"display": "Flutter", "topic": "mobile"},
    "react native":        {"display": "React Native", "topic": "mobile"},
    "android":             {"display": "Android Development", "topic": "mobile"},
    "ios":                 {"display": "iOS Development", "topic": "mobile"},

    # Security & Testing
    "cybersecurity":       {"display": "Cybersecurity", "topic": "security"},
    "ethical hacking":     {"display": "Ethical Hacking", "topic": "security"},
    "unit testing":        {"display": "Unit Testing", "topic": "testing"},
    "pytest":              {"display": "PyTest", "topic": "testing"},
    "jest":                {"display": "Jest", "topic": "testing"},
    "selenium":            {"display": "Selenium", "topic": "testing"},
    "junit":               {"display": "JUnit", "topic": "testing"},

    # Data Engineering & Messaging
    "kafka":               {"display": "Apache Kafka", "topic": "backend"},
    "rabbitmq":            {"display": "RabbitMQ", "topic": "backend"},
    "spark":               {"display": "Apache Spark", "topic": "data"},
    "hadoop":              {"display": "Hadoop", "topic": "data"},
    "airflow":             {"display": "Apache Airflow", "topic": "data"},
    "elasticsearch":       {"display": "Elasticsearch", "topic": "backend"},
    "matplotlib":          {"display": "Matplotlib", "topic": "data"},
    "seaborn":             {"display": "Seaborn", "topic": "data"},
    "opencv":              {"display": "OpenCV", "topic": "ai_ml"},
    "excel":               {"display": "Excel", "topic": "data"},
    "matlab":              {"display": "MATLAB", "topic": "programming"},

    # Infra / DevOps extras
    "terraform":           {"display": "Terraform", "topic": "devops"},
    "ansible":             {"display": "Ansible", "topic": "devops"},
    "prometheus":          {"display": "Prometheus", "topic": "devops"},
    "grafana":             {"display": "Grafana", "topic": "devops"},
    "firebase":            {"display": "Firebase", "topic": "cloud"},
    "heroku":              {"display": "Heroku", "topic": "cloud"},
    "vercel":              {"display": "Vercel", "topic": "cloud"},
    "webpack":             {"display": "Webpack", "topic": "frontend"},
    "vite":                {"display": "Vite", "topic": "frontend"},

    # Process / Collaboration tools
    "jira":                {"display": "Jira", "topic": "tools"},
    "agile":               {"display": "Agile", "topic": "tools"},
    "scrum":               {"display": "Scrum", "topic": "tools"},
    "postman":             {"display": "Postman", "topic": "tools"},
    "figma":               {"display": "Figma", "topic": "tools"},
    "jwt":                 {"display": "JWT", "topic": "backend"},
    "oauth":               {"display": "OAuth", "topic": "backend"},
    "websocket":           {"display": "WebSockets", "topic": "backend"},
    "socket.io":           {"display": "Socket.IO", "topic": "backend"},
}


# ---------------------------------------------------------------------------
# Industry Benchmarks for Career Roles
# ---------------------------------------------------------------------------
ROLE_BENCHMARKS: Dict[str, Dict[str, Any]] = {
    "software engineer": {
        "title": "Software Engineer",
        "category": "Core Software Engineering",
        "description": "Designs, develops, tests, and maintains robust software applications and distributed systems.",
        "core_skills": ["Data Structures", "Algorithms", "Python", "Java", "C++", "SQL", "Git", "System Design", "Object-Oriented Programming"],
        "recommended_skills": ["Docker", "REST APIs", "Linux", "CI/CD", "DBMS", "Operating Systems"],
        "roadmap_phases": [
            {
                "phase": "Phase 1: CS Fundamentals & Problem Solving",
                "duration": "4-6 Weeks",
                "focus": "Master core DSA (Arrays, Linked Lists, Trees, Graphs, DP) and write clean OOP code.",
                "resources": ["NeetCode 150 Problem Roadmap", "Cracking the Coding Interview", "CS50 Introduction to Computer Science"]
            },
            {
                "phase": "Phase 2: Full-Stack Foundations & APIs",
                "duration": "4-6 Weeks",
                "focus": "Build RESTful APIs with relational databases (PostgreSQL/MySQL), authentication, and clean architecture.",
                "resources": ["Official FastAPI / Spring Boot Documentation", "SQL Antipatterns & Query Optimization", "Postman API Engineering"]
            },
            {
                "phase": "Phase 3: Production Capstone Projects",
                "duration": "3-4 Weeks",
                "focus": "Build & deploy 2 full-scale projects: (1) Scalable Task/E-commerce Engine with Redis & Docker, (2) Real-time collaboration app.",
                "resources": ["Docker & Containerization Guide", "GitHub Actions CI/CD Pipeline Setup", "AWS Free Tier Deployment"]
            },
            {
                "phase": "Phase 4: System Design & Mock Interviews",
                "duration": "2-3 Weeks",
                "focus": "Learn High-Level & Low-Level System Design (Caching, Load Balancing, Microservices) and practice LeetCode Medium/Hard.",
                "resources": ["System Design Primer by Donne Martin", "InterviewIQ Mock Coding Challenges", "Grokking the System Design Interview"]
            }
        ],
        "project_ideas": [
            "Distributed URL Shortener & Analytics Service with Redis caching & rate limiting",
            "Full-Stack Collaborative Issue Tracker with JWT Auth & WebSocket real-time updates",
            "High-Performance File Storage & Streaming Microservice with S3 and Docker"
        ]
    },
    "full stack developer": {
        "title": "Full Stack Developer",
        "category": "Web & Cloud Development",
        "description": "Builds end-to-end web applications combining responsive frontend UIs with scalable backend APIs and databases.",
        "core_skills": ["JavaScript", "TypeScript", "React", "Node.js", "HTML5", "CSS3", "SQL", "REST APIs", "Git"],
        "recommended_skills": ["Next.js", "Tailwind CSS", "MongoDB", "PostgreSQL", "Docker", "AWS", "Redis"],
        "roadmap_phases": [
            {
                "phase": "Phase 1: Modern Frontend Mastery",
                "duration": "4 Weeks",
                "focus": "Deep dive into React, Next.js, state management (Redux/Zustand), and responsive styling with Tailwind CSS.",
                "resources": ["React.dev Official Documentation", "Next.js App Router Masterclass", "Tailwind CSS Components Guide"]
            },
            {
                "phase": "Phase 2: Scalable Backend & Databases",
                "duration": "4 Weeks",
                "focus": "Build Node.js/Express or Python/FastAPI microservices, PostgreSQL schema modeling, Prisma ORM, and JWT Auth.",
                "resources": ["Node.js Best Practices GitHub Repo", "PostgreSQL Tutorial & Performance Tuning", "RESTful API Design Standards"]
            },
            {
                "phase": "Phase 3: Real-World Portfolio Projects",
                "duration": "4 Weeks",
                "focus": "Develop 2 complete full-stack web applications with payments (Stripe), email alerts, and cloud deployment.",
                "resources": ["Full Stack Open by University of Helsinki", "AWS / Vercel Production Deployment Guides", "Docker Compose for Web Apps"]
            },
            {
                "phase": "Phase 4: Optimization, Security & Interview Prep",
                "duration": "2-3 Weeks",
                "focus": "Frontend web vitals optimization, backend caching with Redis, OWASP web security, and technical interview drills.",
                "resources": ["Web.dev Core Web Vitals", "OWASP Top 10 Security Checklist", "InterviewIQ Technical & HR Simulation"]
            }
        ],
        "project_ideas": [
            "AI-Powered SaaS Application with subscription tiers, Stripe billing, and dashboard analytics",
            "Real-time Kanban Task Management Platform with drag-and-drop UI and WebSockets",
            "Modern E-Commerce Store with Next.js 14, server actions, PostgreSQL, and full checkout flow"
        ]
    },
    "frontend developer": {
        "title": "Frontend Developer",
        "category": "User Interface & Experience",
        "description": "Specializes in crafting responsive, interactive, accessible, and high-performance user interfaces.",
        "core_skills": ["HTML5", "CSS3", "JavaScript", "TypeScript", "React", "Tailwind CSS", "Git", "REST APIs"],
        "recommended_skills": ["Next.js", "Redux", "Vue.js", "Jest", "Data Structures", "System Design"],
        "roadmap_phases": [
            {
                "phase": "Phase 1: Advanced JavaScript & Modern CSS",
                "duration": "3-4 Weeks",
                "focus": "Master ES6+, Async/Await, Closures, DOM manipulation, CSS Grid, Flexbox, and Tailwind CSS.",
                "resources": ["JavaScript.info (Modern JS Guide)", "CSS-Tricks Flexbox & Grid Guides", "TypeScript in 50 Lessons"]
            },
            {
                "phase": "Phase 2: React & Next.js Architecture",
                "duration": "4 Weeks",
                "focus": "Hooks, Context, Server Components, SSR/SSG, routing, form validation with Zod, and UI state management.",
                "resources": ["Epic React by Kent C. Dodds", "Next.js Official Documentation", "Shadcn UI & Component Architecture"]
            },
            {
                "phase": "Phase 3: Component Libraries & Showcase Projects",
                "duration": "3 Weeks",
                "focus": "Build a rich portfolio: (1) Interactive Crypto/Stock Analytics Dashboard, (2) Creative UI component library.",
                "resources": ["Framer Motion Animation Tutorial", "Storybook Component Testing", "Vercel / Netlify Deployments"]
            },
            {
                "phase": "Phase 4: Web Performance, Accessibility & Mock Interviews",
                "duration": "2 Weeks",
                "focus": "Lighthouse 100/100 optimization, WCAG accessibility, unit testing with Jest/React Testing Library, UI interview rounds.",
                "resources": ["A11y Project Accessibility Guide", "Frontend Masters Testing Course", "InterviewIQ Frontend Drills"]
            }
        ],
        "project_ideas": [
            "Interactive Data Visualizer & Financial Dashboard with Chart.js, filters, and dark mode",
            "Design System & UI Component Library published to NPM with Storybook",
            "Pixel-Perfect Social Media Feed with infinite scroll, media upload, and animations"
        ]
    },
    "backend developer": {
        "title": "Backend Developer",
        "category": "Systems & Server Architecture",
        "description": "Architects high-throughput APIs, server logic, database management systems, and background processing pipelines.",
        "core_skills": ["Python", "Java", "Node.js", "FastAPI", "Django", "SQL", "PostgreSQL", "REST APIs", "Git"],
        "recommended_skills": ["Docker", "Redis", "Microservices", "System Design", "AWS", "Kafka", "GraphQL"],
        "roadmap_phases": [
            {
                "phase": "Phase 1: Backend Language Mastery & DSA",
                "duration": "4 Weeks",
                "focus": "Deep dive into Python/Java/Node.js, memory handling, async programming, and core algorithms.",
                "resources": ["Fluent Python / Effective Java", "NeetCode DSA Roadmap", "Clean Architecture Principles"]
            },
            {
                "phase": "Phase 2: Database Modeling, Caching & ORMs",
                "duration": "4 Weeks",
                "focus": "PostgreSQL indexing, transaction isolation levels, Redis caching layers, migrations, and query tuning.",
                "resources": ["Use The Index, Luke (SQL Indexing Guide)", "Redis University Caching Course", "SQLAlchemy / Hibernate In-Depth"]
            },
            {
                "phase": "Phase 3: Distributed Systems & Microservices",
                "duration": "4 Weeks",
                "focus": "Build distributed microservices with Docker, message queues (RabbitMQ/Kafka), and API Gateways.",
                "resources": ["Designing Data-Intensive Applications by Martin Kleppmann", "Docker & Kubernetes Handbook", "gRPC & Protocol Buffers"]
            },
            {
                "phase": "Phase 4: Security, High-Level System Design & Drills",
                "duration": "2-3 Weeks",
                "focus": "Rate limiting, OAuth2/JWT auth, DDoS mitigation, System Design interview prep, and technical drills.",
                "resources": ["System Design Primer", "Grokking Modern System Design", "InterviewIQ Technical Coding Mode"]
            }
        ],
        "project_ideas": [
            "Distributed Event-Driven Payment Gateway with Kafka, idempotency keys, and webhook dispatchers",
            "High-Throughput In-Memory Key-Value Store implementation in Python/Go",
            "Scalable Video Transcoding & Upload Pipeline with S3 and async background worker queues"
        ]
    },
    "data scientist": {
        "title": "Data Scientist",
        "category": "Data Science & Advanced Analytics",
        "description": "Extracts actionable insights, builds statistical predictive models, and delivers data-driven business decisions.",
        "core_skills": ["Python", "SQL", "Pandas", "NumPy", "Scikit-Learn", "Statistics", "Data Visualization", "Git"],
        "recommended_skills": ["Machine Learning", "Deep Learning", "Power BI", "Tableau", "AWS", "BigQuery"],
        "roadmap_phases": [
            {
                "phase": "Phase 1: Mathematics, Statistics & Python for Data",
                "duration": "4 Weeks",
                "focus": "Linear algebra, probability distributions, hypothesis testing, A/B testing, Pandas, and NumPy.",
                "resources": ["StatQuest by Josh Starmer", "Khan Academy Statistics & Probability", "Python for Data Analysis (Wes McKinney)"]
            },
            {
                "phase": "Phase 2: Machine Learning & Feature Engineering",
                "duration": "5 Weeks",
                "focus": "Supervised & unsupervised models (Regression, Random Forests, XGBoost, Clustering), model evaluation, cross-validation.",
                "resources": ["Hands-On Machine Learning (Aurélien Géron)", "Kaggle Micro-Courses", "Scikit-Learn Official User Guide"]
            },
            {
                "phase": "Phase 3: End-to-End ML Projects & Pipelines",
                "duration": "4 Weeks",
                "focus": "Build end-to-end predictive projects with Streamlit/FastAPI deployment, model explainability (SHAP), and data dashboards.",
                "resources": ["Streamlit Data Apps Guide", "SHAP & LIME Interpretability", "Kaggle Competition Practice"]
            },
            {
                "phase": "Phase 4: Advanced Modeling & Interview Preparation",
                "duration": "2-3 Weeks",
                "focus": "Time-series analysis, SQL interview drills (window functions), ML case studies, and behavioral interview practice.",
                "resources": ["Mode Analytics Advanced SQL", "Ace the Data Science Interview", "InterviewIQ HR & Technical Practice"]
            }
        ],
        "project_ideas": [
            "Customer Churn Prediction & Retention Dashboard with XGBoost and interactive SHAP feature importance",
            "Algorithmic Stock Market & Crypto Trend Predictor using Time Series (Prophet/LSTM)",
            "Automated Real Estate Price Valuation Engine with GIS mapping and automated data scraping"
        ]
    },
    "machine learning engineer": {
        "title": "Machine Learning Engineer",
        "category": "Artificial Intelligence & MLOps",
        "description": "Designs, trains, deploys, and monitors scalable deep learning & machine learning models in production.",
        "core_skills": ["Python", "PyTorch", "TensorFlow", "Scikit-Learn", "Machine Learning", "Deep Learning", "Docker", "Git"],
        "recommended_skills": ["FastAPI", "AWS", "Large Language Models", "Natural Language Processing", "Computer Vision", "CI/CD", "Kubernetes"],
        "roadmap_phases": [
            {
                "phase": "Phase 1: ML Foundations & Mathematical Rigor",
                "duration": "4 Weeks",
                "focus": "Optimization algorithms (Gradient Descent, Adam), Loss functions, Matrix calculus, Scikit-Learn pipelines.",
                "resources": ["Deep Learning Specialization by Andrew Ng (Coursera)", "Mathematics for Machine Learning Textbook"]
            },
            {
                "phase": "Phase 2: Deep Learning & Neural Architectures",
                "duration": "5 Weeks",
                "focus": "PyTorch tensor operations, CNNs, Transformers, Attention mechanisms, and Transfer Learning with HuggingFace.",
                "resources": ["PyTorch Official Deep Learning Tutorials", "HuggingFace NLP Course", "Attention Is All You Need Paper Breakdown"]
            },
            {
                "phase": "Phase 3: Model Serving & Production MLOps",
                "duration": "4 Weeks",
                "focus": "Wrap models into low-latency FastAPI endpoints, ONNX runtime optimization, Docker containerization, and AWS deployment.",
                "resources": ["MLOps Specialization by DeepLearning.AI", "FastAPI Model Serving Guide", "Triton Inference Server Basics"]
            },
            {
                "phase": "Phase 4: LLMs, Fine-Tuning & System Design",
                "duration": "3 Weeks",
                "focus": "RAG architectures (LangChain/LlamaIndex, Vector DBs), LoRA fine-tuning, ML System Design interview preparation.",
                "resources": ["LangChain & Vector Databases Guide", "Machine Learning System Design by Chip Huyen", "InterviewIQ Technical Practice"]
            }
        ],
        "project_ideas": [
            "Production RAG AI Assistant with Vector Search (ChromaDB), FastAPI, and LangChain",
            "Real-Time Object Detection & Tracking System with YOLOv8 and PyTorch",
            "Fine-Tuned Domain-Specific LLM with LoRA for Financial Document Summarization"
        ]
    },
    "devops engineer": {
        "title": "DevOps & Cloud Engineer",
        "category": "Cloud Infrastructure & Automation",
        "description": "Automates deployment pipelines, manages cloud infrastructure as code, and ensures high system availability.",
        "core_skills": ["Linux", "Docker", "Kubernetes", "AWS", "CI/CD", "Git", "Python", "System Design"],
        "recommended_skills": ["Terraform", "Jenkins", "Ansible", "Prometheus", "Grafana", "Google Cloud Platform", "Cybersecurity"],
        "roadmap_phases": [
            {
                "phase": "Phase 1: Linux Administration & Networking",
                "duration": "3-4 Weeks",
                "focus": "Bash scripting, Linux process & memory management, SSH, DNS, SSL/TLS, TCP/IP networking fundamentals.",
                "resources": ["Linux Command Line & Shell Scripting Bible", "Computer Networking: A Top-Down Approach", "OverTheWire Wargames"]
            },
            {
                "phase": "Phase 2: Containerization & Orchestration",
                "duration": "4 Weeks",
                "focus": "Multi-stage Dockerfiles, Docker networking, Kubernetes pods, deployments, services, ingress, and Helm charts.",
                "resources": ["Kubernetes Up and Running (O'Reilly)", "Docker Deep Dive by Nigel Poulton", "KodeKloud CKA Labs"]
            },
            {
                "phase": "Phase 3: CI/CD Automation & Infrastructure as Code",
                "duration": "4 Weeks",
                "focus": "GitHub Actions / GitLab CI pipelines, Terraform AWS provisioning, Ansible configuration management.",
                "resources": ["Terraform Up & Running (Yevgeniy Brikman)", "GitHub Actions Documentation & Best Practices", "AWS Free Tier Labs"]
            },
            {
                "phase": "Phase 4: Monitoring, Observability & Cloud Security",
                "duration": "2-3 Weeks",
                "focus": "Prometheus & Grafana dashboards, centralized logging (ELK/Loki), DevSecOps practices, and mock interview drills.",
                "resources": ["Prometheus: Up & Running", "AWS Certified Solutions Architect Study Guide", "InterviewIQ Technical Simulations"]
            }
        ],
        "project_ideas": [
            "Complete GitOps CI/CD Pipeline on Kubernetes with ArgoCD and Helm",
            "Multi-Region High Availability AWS Infrastructure Automated with Terraform",
            "Centralized Observability Stack with Prometheus, Grafana, and Alertmanager for Microservices"
        ]
    },
    "python developer": {
        "title": "Python Developer",
        "category": "Backend & Automation Engineering",
        "description": "Builds web backends, APIs, automation tools and data-driven applications in Python using frameworks such as Django, Flask and FastAPI.",
        "core_skills": ["Python", "Data Structures", "Algorithms", "Object-Oriented Programming", "Django", "Flask", "FastAPI", "SQL", "REST APIs", "Git"],
        "recommended_skills": ["PostgreSQL", "Docker", "PyTest", "Linux", "AWS", "Redis", "CI/CD"],
        "roadmap_phases": [
            {
                "phase": "Phase 1: Python Fundamentals & Problem Solving",
                "duration": "3-4 Weeks",
                "focus": "Idiomatic Python (comprehensions, generators, decorators, context managers), OOP, and core data structures & algorithms.",
                "resources": ["Fluent Python by Luciano Ramalho", "NeetCode 150 Problem Roadmap", "Python Official Tutorial"]
            },
            {
                "phase": "Phase 2: Web Frameworks & REST APIs",
                "duration": "4 Weeks",
                "focus": "Build CRUD APIs with Flask/FastAPI and Django REST Framework: routing, validation, authentication (JWT), and error handling.",
                "resources": ["Official FastAPI Documentation", "Django REST Framework Tutorial", "Postman API Engineering"]
            },
            {
                "phase": "Phase 3: Databases, Testing & Deployment",
                "duration": "3-4 Weeks",
                "focus": "SQL and ORMs (SQLAlchemy / Django ORM), migrations, PyTest unit and integration tests, Docker, and CI pipelines.",
                "resources": ["SQLZoo & Mode SQL Tutorial", "PyTest Official Documentation", "Docker Get Started Guide"]
            },
            {
                "phase": "Phase 4: Production Projects & Interview Practice",
                "duration": "3 Weeks",
                "focus": "Ship 2 deployed projects, learn async Python and caching, and practise Python-focused DSA and system-design questions.",
                "resources": ["InterviewIQ Technical Coding Mode", "Real Python Tutorials", "System Design Primer"]
            }
        ],
        "project_ideas": [
            "Task & Habit Tracker REST API with FastAPI, PostgreSQL, JWT auth and PyTest coverage",
            "Web Scraper + Price Alert Service with Celery background jobs and email notifications",
            "Library / Inventory Management System in Django with role-based access and an admin dashboard"
        ]
    },
    "java developer": {
        "title": "Java Developer",
        "category": "Enterprise & Backend Engineering",
        "description": "Designs and builds scalable enterprise applications and microservices in Java using Spring Boot, relational databases and robust testing practices.",
        "core_skills": ["Java", "Object-Oriented Programming", "Data Structures", "Algorithms", "Spring Boot", "SQL", "MySQL", "REST APIs", "Git", "JUnit"],
        "recommended_skills": ["Hibernate", "Maven", "Docker", "Microservices", "PostgreSQL", "AWS", "CI/CD"],
        "roadmap_phases": [
            {
                "phase": "Phase 1: Core Java & OOP Mastery",
                "duration": "4 Weeks",
                "focus": "Collections, generics, streams & lambdas, exceptions, multithreading basics, SOLID principles and design patterns.",
                "resources": ["Effective Java by Joshua Bloch", "Java Official Tutorials (Oracle)", "NeetCode 150 Problem Roadmap"]
            },
            {
                "phase": "Phase 2: Spring Boot & REST APIs",
                "duration": "4-5 Weeks",
                "focus": "Spring Boot, dependency injection, controllers/services/repositories, validation, Spring Security with JWT, and exception handling.",
                "resources": ["Spring Boot Official Guides", "Baeldung Spring Tutorials", "Postman API Engineering"]
            },
            {
                "phase": "Phase 3: Persistence, Testing & Build Tools",
                "duration": "3-4 Weeks",
                "focus": "JPA/Hibernate with MySQL/PostgreSQL, transactions and indexing, JUnit + Mockito testing, Maven/Gradle, and Docker.",
                "resources": ["Hibernate ORM Documentation", "JUnit 5 User Guide", "Docker Get Started Guide"]
            },
            {
                "phase": "Phase 4: Microservices & Interview Practice",
                "duration": "3 Weeks",
                "focus": "Build a small microservices system, learn messaging basics, and practise Java DSA, concurrency and system-design questions.",
                "resources": ["InterviewIQ Technical Coding Mode", "Designing Data-Intensive Applications", "System Design Primer"]
            }
        ],
        "project_ideas": [
            "Online Banking / Wallet REST API with Spring Boot, MySQL, JWT security and transactional transfers",
            "Employee & Leave Management System with Spring Boot, Hibernate and role-based access",
            "Microservices E-commerce Backend (catalog, orders, payments) with Docker Compose"
        ]
    },
    "data analyst": {
        "title": "Data Analyst",
        "category": "Business Intelligence & Analytics",
        "description": "Analyzes complex datasets, generates executive visual dashboards, and translates data into strategic business insights.",
        "core_skills": ["SQL", "Python", "Pandas", "Power BI", "Tableau", "Statistics", "Data Visualization"],
        "recommended_skills": ["MySQL", "PostgreSQL", "NumPy", "Git", "AWS", "REST APIs"],
        "roadmap_phases": [
            {
                "phase": "Phase 1: Advanced SQL Mastery",
                "duration": "3-4 Weeks",
                "focus": "Joins, Aggregations, CTEs, Window Functions (ROW_NUMBER, RANK, LEAD/LAG), and complex subqueries.",
                "resources": ["SQL for Data Analysis by Cathy Tanimura", "Mode Analytics SQL Tutorial", "LeetCode SQL 50 Study Plan"]
            },
            {
                "phase": "Phase 2: Business Intelligence Dashboards",
                "duration": "3 Weeks",
                "focus": "Power BI / Tableau data modeling, DAX formulas, interactive KPI dashboards, drill-downs, and storytelling.",
                "resources": ["Microsoft Power BI Guided Learning", "Tableau Desktop Specialist Training", "Storytelling with Data (Cole Nussbaumer)"]
            },
            {
                "phase": "Phase 3: Python Data Wrangling & Analytics",
                "duration": "3 Weeks",
                "focus": "Pandas data cleaning, NumPy arrays, Matplotlib / Seaborn charts, exploratory data analysis (EDA).",
                "resources": ["Python for Data Analysis (O'Reilly)", "Kaggle EDA Notebooks", "Google Data Analytics Certificate"]
            },
            {
                "phase": "Phase 4: Business Case Studies & Interview Practice",
                "duration": "2 Weeks",
                "focus": "Product metrics (Retention, LTV, CAC, Funnels), A/B testing analysis, live SQL mock interviews.",
                "resources": ["Trustworthy Online Controlled Experiments (A/B Testing)", "InterviewIQ Data Analyst Questions"]
            }
        ],
        "project_ideas": [
            "Executive E-Commerce Sales & Customer Lifetime Value Dashboard in Power BI",
            "End-to-End Exploratory Data Analysis & Churn Insights Pipeline in Python & SQL",
            "Healthcare Patient Outcomes & Hospital Resource Utilization Interactive Report"
        ]
    }
}


# ---------------------------------------------------------------------------
# Text & PDF Parsing Logic
# ---------------------------------------------------------------------------

def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract raw text from PDF bytes using pdfplumber."""
    text_parts = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            text_parts.append(page_text)
    return "\n".join(text_parts)


def _name_from_spoken(text: str) -> str:
    """'Hi, my name is Rohit Sharma and I...' -> 'Rohit Sharma' (used for audio/video resumes)."""
    m = re.search(r"(?i:my name is|my name's|i am|i'm|this is|myself)\s+([A-Z][a-zA-Z'\-]+(?:\s+[A-Z][a-zA-Z'\-]+){0,2})", text)
    if m:
        name = m.group(1).strip()
        if name.lower().split()[0] not in ("a", "an", "the", "currently", "from", "in", "very", "also", "so"):
            return name.title()
    return "Candidate"


_NAME_STOP_WORDS = ["resume", "curriculum vitae", "cv", "profile", "summary", "experience", "education", "skills",
                    "projects", "contact", "developer", "engineer", "objective", "address", "linkedin", "github"]


def _looks_like_name(text: str) -> bool:
    words = text.split()
    return (2 <= len(words) <= 4 and 3 <= len(text) <= 40
            and all(re.match(r"^[A-Za-z\.\'\-]+$", w) for w in words)
            and not any(k in text.lower() for k in _NAME_STOP_WORDS))


def _extract_candidate_name_heuristic(resume_text: str) -> str:
    """Extracts the candidate name from the top of a resume. Handles the very common layout where the name
    shares a line with the contact details ('Rohit Sharma | rohit@mail.com | +91 98765 43210')."""
    lines = [line.strip() for line in resume_text.splitlines() if line.strip()]
    if not lines:
        return "Candidate"

    # The name always comes BEFORE the first section heading (Education / Experience / Projects ...);
    # never look past it, or a project title could be mistaken for the name.
    header_lines = []
    for line in lines[:10]:
        if len(line.split()) <= 5 and _ANY_HEADER.match(line):
            break
        header_lines.append(line)

    for line in header_lines:
        # first piece of a 'Name | email | phone' line
        first_piece = re.split(r"\s*[|\u2022\u00b7\u25cf\u25aa\u2013\u2014]\s*|\s{2,}|\t", line)[0].strip(" ,")
        if len(first_piece.split()) == 1 and len(first_piece) >= 8 and re.search(r"[a-z][A-Z]", first_piece):
            first_piece = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", first_piece)      # OCR: 'RohitSharma' -> 'Rohit Sharma'
        if _looks_like_name(first_piece):
            return first_piece.title()
        if re.search(r"@|www\.|http|\.com|\.in|\.org|\+?\d{10,}", line):
            continue
        if _looks_like_name(line):
            return line.title()

    first_line = header_lines[0] if header_lines else lines[0]
    first_piece = re.split(r"\s*[|\u2022\u00b7]\s*|\s{2,}", first_line)[0].strip()
    if 1 <= len(first_piece.split()) <= 4 and not re.search(r"[@\d]", first_piece) and not any(k in first_piece.lower() for k in _NAME_STOP_WORDS):
        return first_piece.title()

    return "Candidate"


def extract_candidate_name(resume_text: str) -> str:
    return _extract_candidate_name_heuristic(professional_text(resume_text))


def _extract_projects_heuristic(resume_text: str) -> List[Dict[str, Any]]:
    """Extracts project titles and key descriptions from the resume."""
    projects = []
    lines = resume_text.splitlines()

    in_project_section = False
    current_proj = None

    project_header_regex = re.compile(r"^(?:academic\s+|personal\s+|key\s+)?projects?(?:\s+and\s+experience)?", re.IGNORECASE)
    section_end_regex = re.compile(r"^(?:education|experience|work\s+experience|skills|technical\s+skills|certifications|achievements|languages|interests)\b", re.IGNORECASE)

    for line in lines:
        clean = line.strip()
        if not clean:
            continue

        if project_header_regex.match(clean) and len(clean.split()) <= 4:
            in_project_section = True
            continue

        if in_project_section and section_end_regex.match(clean) and len(clean.split()) <= 4:
            if current_proj:
                projects.append(current_proj)
                current_proj = None
            in_project_section = False
            continue

        if in_project_section:
            is_bullet = clean.startswith(("-", "•", "*", "–", "—", ">")) or re.match(r"^\d+\.", clean)
            if not is_bullet and (len(clean) < 60 or "|" in clean or " - " in clean) and not clean.endswith("."):
                if current_proj:
                    projects.append(current_proj)
                title = clean.split("|")[0].split(" - ")[0].strip()
                tech = clean.split("|")[1].strip() if "|" in clean else ""
                current_proj = {"title": title, "tech": tech, "description": []}
            elif current_proj:
                cleaned_desc = re.sub(r"^[-•*–—>]\s*", "", clean)
                current_proj["description"].append(cleaned_desc)

    if current_proj:
        projects.append(current_proj)

    formatted = []
    for p in projects[:5]:
        desc_text = " ".join(p["description"]) if isinstance(p["description"], list) else str(p["description"])
        formatted.append({
            "title": p["title"],
            "tech": p.get("tech", ""),
            "description": desc_text[:250] if desc_text else ""
        })

    if not formatted:
        project_keywords = ["developed", "built", "implemented", "created", "designed"]
        found = []
        for line in lines:
            if any(kw in line.lower() for kw in project_keywords) and len(line.strip()) > 20:
                found.append({
                    "title": _title_from_sentence(line, len(found) + 1),
                    "tech": _tech_from_sentence(line),
                    "description": re.sub(r"^\s*(?:\d+[\.\)]|[-\u2022*\u2013\u2014>])\s*", "", line.strip())[:200],
                })
                if len(found) >= 2:
                    break
        formatted = found

    return formatted


def _title_from_sentence(line: str, index: int = 1) -> str:
    """Derives a readable project title from a sentence like
    '1. Built a food delivery app using React and Flask' -> 'Food Delivery App'.
    (Replaces the old generic 'Featured Project' placeholder, which then leaked into interview questions.)"""
    s = re.sub(r"^\s*(?:\d+[\.\)]|[-\u2022*\u2013\u2014>])\s*", "", line.strip())
    s = re.sub(r"^(?:i\s+)?(?:developed|built|implemented|created|designed|engineered|deployed|made|led|worked on)\s+(?:and\s+\w+\s+)?(?:an?|the)?\s*", "", s, flags=re.I)
    s = re.split(r"\s+(?:using|with|in|for|that|which|to|by|on|leveraging|where|so that|based on)\b|[,.;:|]", s, maxsplit=1, flags=re.I)[0]
    s = " ".join(s.split()[:6]).strip(" -")
    if len(s) < 4:
        return f"Project {index}"
    return s.title() if s.islower() else s[0].upper() + s[1:]


def _tech_from_sentence(line: str) -> str:
    m = re.search(r"\b(?:using|with|in|leveraging)\s+(.+?)(?:[.;]|$)", line, flags=re.I)
    return m.group(1).strip()[:100] if m else ""


def extract_projects(resume_text: str) -> List[Dict[str, Any]]:
    return _extract_projects_heuristic(professional_text(resume_text))


def _find_skills_section_text(resume_text: str) -> str:
    """Isolates the text of the 'Skills' section (however it's labeled) so we can
    scan it literally, rather than guessing across the whole resume."""
    lines = resume_text.splitlines()
    header_regex = re.compile(
        r"^(?:technical\s+|core\s+|key\s+)?skills?(?:\s*&\s*|\s+and\s+|\s*/\s*)?(?:tools?|technologies|competencies)?\s*:?\s*$",
        re.IGNORECASE,
    )
    section_end_regex = re.compile(
        r"^(?:education|experience|work\s+experience|projects?|certifications?|achievements?|"
        r"languages?(?!.{0,3}:)|interests|hobbies|references|publications|awards)\b",
        re.IGNORECASE,
    )

    collected = []
    in_section = False
    for line in lines:
        clean = line.strip()
        if not clean:
            continue
        if not in_section and header_regex.match(clean) and len(clean.split()) <= 5:
            in_section = True
            continue
        if in_section and section_end_regex.match(clean) and len(clean.split()) <= 5:
            break
        if in_section:
            collected.append(clean)

    return "\n".join(collected)


def _extract_raw_skill_tokens(skills_section_text: str) -> List[str]:
    """Splits a Skills-section block into literal tokens exactly as the candidate
    wrote them (e.g. 'Kubernetes', 'Power Automate'), for skills that fall outside
    our canonical dictionary. Filters out obvious noise (category labels, stray
    punctuation, overly long lines that are really sentences)."""
    tokens = []
    for line in skills_section_text.splitlines():
        # Lines like "Languages: Python, Java, C++" -> drop the "Languages:" label
        line = re.sub(r"^[A-Za-z /&]{2,30}:\s*", "", line)
        # Split on common delimiters used in skills lists
        parts = re.split(r"[,;•|/\u2022\u2023\u25E6\u2043\u2219]| - |\t", line)
        for part in parts:
            token = part.strip(" .\u2022-")
            if not token:
                continue
            word_count = len(token.split())
            if word_count > 4 or len(token) > 35 or len(token) < 2:
                continue  # likely a sentence fragment, not a skill token
            if re.search(r"\d{4,}", token):
                continue  # phone numbers / years that slipped through
            tokens.append(token)
    return tokens


def extract_skills(resume_text: str, llm_extra: Optional[List[str]] = None, tolerant: bool = False) -> Dict[str, Any]:
    """Returns extracted skills, canonical names, and general topic groupings.

    Two passes:
    1. Canonical dictionary match (gives topic tags used for question generation
       and the career-path roadmap).
    2. A literal scan of the resume's own "Skills" section, so anything the
       candidate wrote that isn't in our dictionary (e.g. a niche tool) still
       shows up, verbatim, instead of silently disappearing.
    """
    text_lower = resume_text.lower()
    matched_skills = []
    seen_keys = set()
    seen_displays = set()

    # Pass 1: canonical dictionary, longest keyword first so multi-word phrases
    # (e.g. "machine learning") are claimed before shorter overlapping ones.
    # Uses lookaround instead of \b so keywords ending in symbols (C++, C#)
    # are matched correctly -- \b never fires after a non-word character.
    for keyword in sorted(SKILL_DEFINITIONS.keys(), key=len, reverse=True):
        if keyword in seen_keys:
            continue
        if keyword not in text_lower:
            continue
        pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"
        if re.search(pattern, text_lower):
            info = SKILL_DEFINITIONS[keyword]
            if info["display"] not in seen_displays:
                matched_skills.append({
                    "key": keyword,
                    "display": info["display"],
                    "topic": info["topic"]
                })
                seen_displays.add(info["display"])
            seen_keys.add(keyword)

    # Pass 1b (OCR text only): scanned/photographed resumes often lose the spaces between words, so a
    # multi-word skill like "Machine Learning" can arrive as "MachineLearning". Compare with spaces removed.
    if tolerant:
        squashed = re.sub(r"[^a-z0-9+#]", "", text_lower)
        for keyword in sorted(SKILL_DEFINITIONS.keys(), key=len, reverse=True):
            if keyword in seen_keys or not (" " in keyword or "-" in keyword):
                continue
            sq = re.sub(r"[^a-z0-9+#]", "", keyword)
            if len(sq) >= 7 and sq in squashed:
                info = SKILL_DEFINITIONS[keyword]
                if info["display"] not in seen_displays:
                    matched_skills.append({"key": keyword, "display": info["display"], "topic": info["topic"]})
                    seen_displays.add(info["display"])
                seen_keys.add(keyword)

    # Pass 2: literal tokens from the resume's own Skills section that weren't
    # already captured above -- shown exactly as the candidate wrote them.
    skills_block = _find_skills_section_text(resume_text)
    if skills_block:
        for raw in _extract_raw_skill_tokens(skills_block):
            raw_lower = raw.lower().strip()
            if not raw_lower or raw_lower in seen_keys:
                continue
            # Skip if it's just a different surface form of something we already matched
            already_covered = any(
                raw_lower == d.lower() or raw_lower in d.lower() or d.lower() in raw_lower
                for d in seen_displays
            )
            if already_covered:
                continue
            display = raw if raw.isupper() and len(raw) <= 6 else raw.title()
            matched_skills.append({"key": raw_lower, "display": display, "topic": "general"})
            seen_keys.add(raw_lower)
            seen_displays.add(display)

    # Explicit optional hints only. Never send raw profile text for skill discovery.
    extra = llm_extra
    if isinstance(extra, list):
        for raw in extra[:15]:
            if not isinstance(raw, str):
                continue
            raw = raw.strip()
            raw_lower = raw.lower()
            if not raw_lower or len(raw) > 40 or raw_lower in seen_keys:
                continue
            already_covered = any(
                raw_lower == d.lower() or raw_lower in d.lower() or d.lower() in raw_lower
                for d in seen_displays
            )
            if already_covered:
                continue
            display = raw if raw.isupper() and len(raw) <= 6 else raw.title()
            matched_skills.append({"key": raw_lower, "display": display, "topic": "general"})
            seen_keys.add(raw_lower)
            seen_displays.add(display)

    return {
        "skills": matched_skills,
        "skill_names": [s["display"] for s in matched_skills],
        "topics": sorted({s["topic"] for s in matched_skills}),
    }


# ---------------------------------------------------------------------------
# Professional experience and section boundaries
# ---------------------------------------------------------------------------

_SECTION_WORDS = (
    r"education(?:al)?(?:\s+(?:background|qualifications?))?|academics?(?:\s+(?:background|qualifications?))?|qualifications?|"
    r"(?:professional|work|relevant|industry)?\s*experience|work\s+history|employment(?:\s+history)?|internships?|"
    r"(?:academic\s+|personal\s+|key\s+)?projects?|(?:technical\s+|core\s+|key\s+)?skills?|certifications?|achievements?|"
    r"awards|languages|interests|hobbies|references|publications|summary|objective|profile|declaration"
)
_ANY_HEADER = re.compile(rf"^(?:{_SECTION_WORDS})\b[\s:&\w/-]*$", re.IGNORECASE)
_EDU_HEADER = re.compile(r"^(?:education(?:al)?(?:\s+(?:background|qualifications?))?|academics?(?:\s+(?:background|qualifications?))?|qualifications?)\s*:?\s*$", re.IGNORECASE)
_EXP_HEADER = re.compile(r"^(?:(?:professional|work|relevant|industry)\s+experience|experience|work\s+history|employment(?:\s+history)?|internships?(?:\s+experience)?)\s*:?\s*$", re.IGNORECASE)

_YEAR_RANGE = re.compile(r"((?:19|20)\d{2})(?:\s*[-\u2013\u2014to]+\s*((?:19|20)\d{2}|present|current|ongoing))?", re.IGNORECASE)
_DATE_RANGE = re.compile(
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s*(?:19|20)\d{2}|(?:19|20)\d{2})"
    r"\s*(?:[-\u2013\u2014]|to)\s*"
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s*(?:19|20)\d{2}|(?:19|20)\d{2}|present|current|ongoing)",
    re.IGNORECASE)
_DEGREE = re.compile(
    r"\b(b\.?\s?tech|b\.?\s?e\b|b\.?\s?sc|b\.?\s?c\.?a\b|b\.?\s?com|b\.?\s?a\b|m\.?\s?tech|m\.?\s?e\b|m\.?\s?sc|m\.?\s?c\.?a\b|mba|ph\.?d|"
    r"bachelor[^,|\n]*|master[^,|\n]*|diploma[^,|\n]*|intermediate|higher secondary|senior secondary|ssc|hsc|12th|10th|class (?:x|xii))\b",
    re.IGNORECASE)
_INSTITUTION = re.compile(r"\b(university|college|institute|school|academy|iit|nit|iiit|polytechnic|vidyalaya)\b", re.IGNORECASE)
_ROLE_WORDS = re.compile(r"\b(intern|engineer|developer|analyst|trainee|associate|manager|consultant|designer|scientist|architect|lead|executive|assistant|officer|administrator|tester|programmer)\b", re.IGNORECASE)
_DEGREE_OCR = re.compile(
    r"(b\.?\s?tech|m\.?\s?tech|b\.?\s?sc|m\.?\s?sc|b\.?\s?c\.?a|m\.?\s?c\.?a|mba|ph\.?d|bachelor[^,|\n]*|master[^,|\n]*|"
    r"diploma[^,|\n]*|intermediate|higher secondary|senior secondary)", re.IGNORECASE)
_INSTITUTION_OCR = re.compile(r"(university|college|institute|school|academy|polytechnic|vidyalaya)", re.IGNORECASE)
_BULLET = ("-", "\u2022", "*", "\u2013", "\u2014", ">", "\u25cf", "\u25aa")


def _collect_section(text: str, header_regex) -> List[str]:
    collected, inside = [], False
    for line in text.splitlines():
        clean = line.strip()
        if not clean:
            continue
        short = len(clean.split()) <= 5
        if not inside and short and header_regex.match(clean):
            inside = True
            continue
        if inside and short and _ANY_HEADER.match(clean) and not header_regex.match(clean):
            break
        if inside:
            collected.append(clean)
    return collected


# Only these positive sections can contribute free text to an interview.
_DROP = re.compile(r"^(?:(?:academic|educational?) (?:details|history|background|qualifications?)|education|academics?|qualifications?|(?:work|professional|industry|relevant|employment|internship|prior|job) (?:history|experience|details)|experience[s]?|employment|internships?|certificates?|certifications?|achievements?|accomplishments?|awards?|hobbies|interests|contact(?: information| details)?|personal (?:information|details|profile)|activities|extracurricular(?: activities)?|references|publications|declaration|languages known|volunteering|training|summary|objective|leadership|profile|professional summary|career objective)\b",re.I)
_PRIVATE = re.compile(r"@|https?://|www\.|(?:\+?\d[\s().-]*){8,}|\b(?:address|phone|mobile|email|dob|birth|nationality|marital|father|mother|gender|linkedin|intern(?:ship)?s?|employment|work experience|certifi\w+|achievements?|hobbies|graduat\w*|education|university|college|school|institute|cgpa|gpa|percentage|marks|degree|diploma|bachelor\w*|master['’]?s|b\.?\s?tech|m\.?\s?tech|b\.?sc|m\.?sc|mba|ph\.?d|bca|mca|academic year|passed out|ssc|hsc)\b",re.I)
_COURSES = re.compile(r"^(?:(?:relevant|core|technical|key|related|selected|academic|completed)\s+)?(?:course\s*work|courses(?: taken)?|subjects(?: studied)?)\b\s*[:–-]?\s*(.*)$",re.I)
_SKILLS = re.compile(r"^(?:(?:technical|core|professional|key|programming|computer|it)\s+)?(?:skills?(?: and tools)?|skill set|technologies|programming languages|frameworks|libraries|databases|developer tools|technical concepts|tools)\s*(?:[:–-]\s*(.*)|$)",re.I)
_PROJECTS = re.compile(r"^(?:(?:personal|academic|selected|major|key|technical|software|mini|featured|relevant)\s+)?projects?(?: undertaken)?\s*(?:[:–-]\s*(.*)|$)",re.I)
_DETAIL = re.compile(r"^(?:technology stack|tech(?:nology)? stack|technologies(?: used)?|tech|stack|tools|languages|frameworks|libraries|databases?|algorithms?|methodolog\w*|descriptions?|objectives?|features?|responsibilities|implementation|outcomes?|results?|contributions?|role|my role|impact|functionalities)\s*[:–-]",re.I)
_ACTION = re.compile(r"^(?:i\s+)?(?:developed|built|implemented|created|designed|engineered|deployed|made|led|worked on|optimized|used|improved|reduced|integrated|achieved|trained|applied|managed|tested|contributed)\b",re.I)


def private(value):
    return bool(_PRIVATE.search(value) or re.search(r"[\x00-\x1f<>]",value))


def valid_name(name):
    return bool(name and name!="Candidate" and not private(name) and _looks_like_name(name)
                and not re.search(r"\b(?:ltd|inc|llp|pvt|private|technologies|solutions|corporation|company|systems|consulting|services|labs|industries|limited|scientist|analyst|skills|projects|coursework|personal|information|details|technical|full stack|software|contact|training|qualifications|objective|awards|certifications|languages|programming|computer science|curriculum vitae)\b",name,re.I))


def _identity(text,spoken):
    if spoken:
        return _name_from_spoken(text)
    for raw in text.splitlines()[:8]:
        value=re.sub(r"^(?:candidate(?:'s)? |full )?name\s*:\s*","",raw.strip(),flags=re.I)
        if not value or value.lower() in {"resume","cv","curriculum vitae"}:continue
        if _PROJECTS.match(value) or _SKILLS.match(value) or _COURSES.match(value):break
        if _DROP.match(value) and not re.match(r"^(?:contact|personal)",value,re.I):break
        head=re.split(r"\s+[^\s]+@|\s+\+?\d|[|•·]|\s{2,}",value)[0].strip()
        if private(head):continue
        candidate=_extract_candidate_name_heuristic(head)
        if valid_name(candidate):return candidate
    return "Candidate"


def _sections(text,spoken):
    skill_lines,projects,courses,prose=[],[],[],[]
    state="header"
    current=None
    lines=re.split(r"(?<=[.!?])\s+",text) if spoken else text.splitlines()
    for raw in lines:
        line=raw.strip().strip("#* ").strip()
        if not line:continue
        plain=re.sub(r"^(?:[-•▪●>]\s*|\d+[.)]\s*)","",line).strip()
        course=_COURSES.match(plain)
        if not course:
            course=re.search(r"\b(?:relevant course\s*work|coursework)\s*:\s*(.*)",plain,re.I)
        if course:
            state="courses"
            plain=course.group(1)
        elif state=="projects" and current and _DETAIL.match(plain):
            if not private(plain):current["notes"].append(plain)
            continue
        elif _DROP.match(plain):
            state="skip"
            current=None
            continue
        elif _SKILLS.match(plain):
            state="skills"
            plain=_SKILLS.match(plain).group(1) or ""
        elif _PROJECTS.match(plain):
            state="projects"
            current=None
            plain=_PROJECTS.match(plain).group(1) or ""
        if not plain or state=="skip":continue
        if private(plain):
            if state=="courses":state="skip"
            continue
        if state=="skills" and _ACTION.match(plain):
            state="projects"
            current=None
        if state=="courses":
            if not course and re.search(r"\b(?:19|20)\d{2}\b|%",plain):
                state="skip"
                continue
            for subject in re.split(r"[,;|•]+",plain):
                subject=subject.strip(" .-")
                if (subject and len(subject)<=90 and not re.search(r"\d{4}|%|:",subject)
                    and subject.casefold() not in {"na","n/a","none","not available","nil","n.a"}):
                    courses.append(subject)
        elif state=="skills":
            if not re.search(r"\b(?:leadership|teamwork|communication|time management|adaptability)\b",plain,re.I):
                skill_lines.append(plain)
            else:
                skill_lines.extend(x for x in re.split("[,;]",plain) if not re.search(r"leadership|teamwork|communication|time management|adaptability",x,re.I))
        elif state=="projects":
            numbered=bool(re.match(r"^\d+[.)]",line))
            plain=re.sub(r"^(?:project(?:\s*(?:name|title|\d+))?|title)\s*[:–-]\s*","",plain,flags=re.I)
            if _ACTION.match(plain) and (not current or numbered):
                title=_title_from_sentence(plain)
                if not re.fullmatch(r"Project \d+",title):
                    current={"title":title,"notes":[plain]}
                    projects.append(current)
            elif current and (_ACTION.match(plain) or plain.endswith(".") or len(plain)>130 or
                              (line.startswith(("-","•")) and len(plain.split())>6)):
                current["notes"].append(plain)
            elif not _DETAIL.match(plain):
                divider=re.match(r"^(.+?)\s+[Il1]\s+(.+)$",plain)
                if divider and extract_skills(divider[2],llm_extra=[])["skill_names"]:
                    plain=divider[1]+" | "+divider[2]
                parts=re.split(r"\s*\|\s*|\s+[-–—]\s+|:\s+|\s+\((?=[^)]{2,}\)$)",plain,1)
                if not parts[0] or len(parts[0])>130:continue
                current={"title":parts[0].strip(),"notes":parts[1:]}
                projects.append(current)
        elif spoken or state=="header":
            prose.append(plain)
            if _ACTION.match(plain):
                title=_title_from_sentence(plain)
                if not re.fullmatch(r"Project \d+",title):projects.append({"title":title,"notes":[plain]})
    unique={}
    for proj in projects:
        key=proj["title"].casefold()
        if key not in unique:unique[key]={"title":proj["title"],"notes":[]}
        unique[key]["notes"].extend(proj["notes"])
    result=[]
    for proj in unique.values():
        details=" ".join(dict.fromkeys(proj["notes"]))[:4000]
        tech=extract_skills(details,llm_extra=[])["skill_names"] if details else []
        result.append({"title":proj["title"],"description":details,"tech":", ".join(tech)})
    allowed="\n".join(prose+[p["description"] for p in result]+["Skills"]+skill_lines)
    return allowed,result,list({x.casefold():x for x in courses}.values())


def professional_text(text):
    return _sections(text,False)[0]


def parse_resume_complete(file_bytes: bytes, filename: str = "", content_type: str = "") -> Dict[str, Any]:
    """Reads a resume in ANY supported format (PDF, DOCX, TXT, image, audio, video) and parses it.
    Raises document_reader.UnsupportedFileError / ExtractionError with a user-readable message."""
    doc = document_reader.read_resume(file_bytes, filename, content_type)
    parsed = parse_resume_text(doc["text"], filename=filename, source_kind=doc["kind"], method=doc["method"])
    parsed["notes"] = doc["notes"]
    return parsed


def parse_resume_text(text: str, filename: str = "", source_kind: str = "pdf", method: str = "pdf-text") -> Dict[str, Any]:
    spoken=source_kind in ("audio","video")
    name=_identity(text,spoken)
    if not valid_name(name):name=""
    allowed,projects,courses=_sections(text,spoken)
    skills_data=extract_skills(allowed,llm_extra=[],tolerant=method in ("image-ocr","pdf-ocr"))
    return {
        "coursework": courses,
        "candidate_name": name,
        "extracted_text": "",
        "skills": skills_data["skills"],
        "skill_names": skills_data["skill_names"],
        "topics": skills_data["topics"],
        "projects": projects,
        "extraction_method": "rules",
        "source_type": method,
    }


# ---------------------------------------------------------------------------
# Career Path & Skill Gap Analysis
# ---------------------------------------------------------------------------

def get_supported_roles() -> List[Dict[str, str]]:
    """Returns list of supported career roles with metadata."""
    roles = []
    for key, data in ROLE_BENCHMARKS.items():
        roles.append({
            "key": key,
            "title": data["title"],
            "category": data["category"],
            "description": data["description"]
        })
    return roles


# A benchmark skill counts as "covered" only on an exact match, or via a short,
# hand-picked list of genuinely safe implications (e.g. knowing PostgreSQL means
# you know SQL). This deliberately replaces a plain substring check, which used
# to credit candidates with "Java" just because they listed "JavaScript", or
# "Git" just because they listed "GitHub" -- naive `"java" in "javascript"`
# style matching produces false positives for any short skill name that's a
# prefix/suffix of an unrelated technology name.
_SKILL_IMPLIES: Dict[str, List[str]] = {
    "postgresql": ["sql"], "mysql": ["sql"], "sqlite": ["sql"], "mariadb": ["sql"],
    "github": ["git"], "gitlab": ["git"], "bitbucket": ["git"],
    "react native": ["react"], "next.js": ["react"], "nextjs": ["react"],
    "node.js": ["javascript"], "nodejs": ["javascript"], "express.js": ["javascript"],
    "typescript": ["javascript"],
    "pytest": ["python", "unit testing"], "jest": ["javascript", "unit testing"],
}


def _benchmark_skill_covered(benchmark_skill: str, resume_skills_lower: set) -> bool:
    """True if the candidate's resume covers this benchmark skill -- exact match,
    or via a known-safe implication (see _SKILL_IMPLIES)."""
    target = benchmark_skill.lower()
    if target in resume_skills_lower:
        return True
    for resume_skill in resume_skills_lower:
        implied = _SKILL_IMPLIES.get(resume_skill, [])
        if target in implied:
            return True
    return False


def analyze_career_path(resume_skills: List[str], target_role: str, candidate_name: str = "Candidate", projects: Optional[List[Dict[str, Any]]] = None, *, history=(), experienced=False) -> Dict[str, Any]:
    """Compares candidate skills against target role benchmarks and produces a gap analysis & learning roadmap."""
    role_key = target_role.strip().lower()
    benchmark = ROLE_BENCHMARKS.get(role_key) or next((b for b in ROLE_BENCHMARKS.values()
        if b['title'].lower() == role_key), None)

    if not benchmark:
        benchmark = ROLE_BENCHMARKS["software engineer"]
        role_key = "software engineer"

    core_benchmarks = benchmark["core_skills"]
    recommended_benchmarks = benchmark["recommended_skills"]
    all_benchmarks = core_benchmarks + recommended_benchmarks

    resume_skills_lower = {s.lower() for s in resume_skills}

    matched_core = [s for s in core_benchmarks if _benchmark_skill_covered(s, resume_skills_lower)]
    missing_core = [s for s in core_benchmarks if s not in matched_core]

    matched_rec = [s for s in recommended_benchmarks if _benchmark_skill_covered(s, resume_skills_lower)]
    missing_rec = [s for s in recommended_benchmarks if s not in matched_rec]

    matched_skills = matched_core + matched_rec
    missing_skills = missing_core + missing_rec

    core_score = (len(matched_core) / max(len(core_benchmarks), 1)) * 65
    rec_score = (len(matched_rec) / max(len(recommended_benchmarks), 1)) * 35 if recommended_benchmarks else 35
    match_percentage = min(100, round(core_score + rec_score))

    if match_percentage >= 80:
        readiness = "Job Ready (High Match)"
        readiness_badge = "success"
    elif match_percentage >= 50:
        readiness = "Moderate Match (Gap Identified)"
        readiness_badge = "warning"
    else:
        readiness = "Early Stage (Focused Upskilling Needed)"
        readiness_badge = "danger"

    import roadmap
    roadmap_phases = roadmap.career(benchmark["title"], missing_core, missing_rec,
                                     matched_skills, history, bool(projects), experienced, ai_engine)
    return {
        "candidate_name": candidate_name,
        "target_role": benchmark["title"],
        "category": benchmark["category"],
        "description": benchmark["description"],
        "match_percentage": match_percentage,
        "readiness": readiness,
        "readiness_badge": readiness_badge,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "matched_core": matched_core,
        "missing_core": missing_core,
        "recommended_missing": missing_rec,
        "projects_detected": projects or [],
        "roadmap_phases": roadmap_phases,
        "recommended_projects": benchmark["project_ideas"],
        "total_required_skills_count": len(all_benchmarks),
        "total_matched_skills_count": len(matched_skills),
    }
