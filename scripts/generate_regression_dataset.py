import json
from pathlib import Path

regression_dir = Path("f:/AIproject/tests/regression")
regression_dir.mkdir(parents=True, exist_ok=True)

questions = []

categories = ["Engineering", "HR", "Finance", "Operations"]
documents = {
    "Engineering": ["MaxDNA_Installation_Manual.pdf", "Control_System_Architecture.pdf", "API_Specification_v2.pdf"],
    "HR": ["Employee_Handbook_2026.pdf", "Remote_Work_Policy.pdf", "Benefits_Guide.pdf"],
    "Finance": ["Q4_Financial_Report.pdf", "Procurement_Guidelines.pdf", "Travel_Expense_Policy.pdf"],
    "Operations": ["Standard_Operating_Procedures.pdf", "Safety_Protocol_v3.pdf", "Maintenance_Schedule.pdf"],
}

topics = [
    ("operating temperature", ["temperature", "operating", "70°C", "celsius"], "MaxDNA_Installation_Manual.pdf", 23, "What is the maximum operating temperature specification of the controller?"),
    ("cooling requirements", ["cooling", "fan", "airflow", "forced"], "MaxDNA_Installation_Manual.pdf", 24, "What cooling mechanisms are required for high temperature operations?"),
    ("power supply voltage", ["voltage", "power", "24V", "DC"], "MaxDNA_Installation_Manual.pdf", 12, "What is the rated input power supply voltage for the module?"),
    ("redundancy configuration", ["redundancy", "failover", "primary", "secondary"], "Control_System_Architecture.pdf", 5, "How is controller redundancy configured in the network?"),
    ("bus speed specifications", ["bus", "baud rate", "Mbps", "speed"], "Control_System_Architecture.pdf", 18, "What is the maximum communication bus speed for field devices?"),
    ("API authentication protocol", ["JWT", "bearer", "token", "auth"], "API_Specification_v2.pdf", 3, "Which authentication scheme is required for secure API endpoints?"),
    ("rate limiting parameters", ["rate limit", "requests", "minute", "quota"], "API_Specification_v2.pdf", 9, "What are the default rate limiting thresholds for API calls?"),
    ("data encryption standards", ["AES-256", "TLS", "encryption", "cipher"], "API_Specification_v2.pdf", 14, "What encryption standard is used for data at rest and in transit?"),
    ("leave policy duration", ["paid time off", "PTO", "vacation", "days"], "Employee_Handbook_2026.pdf", 15, "How many annual paid leave days are allocated to full-time employees?"),
    ("remote work eligibility", ["remote", "hybrid", "telecommute", "approval"], "Remote_Work_Policy.pdf", 2, "Who is eligible for the hybrid remote work program?"),
    ("health insurance coverage", ["health", "medical", "premium", "coverage"], "Benefits_Guide.pdf", 8, "What percentage of health insurance premiums is covered by the company?"),
    ("expense reimbursement timeline", ["reimbursement", "receipt", "days", "expense"], "Travel_Expense_Policy.pdf", 4, "Within how many days must travel expense receipts be submitted?"),
    ("procurement approval limits", ["procurement", "purchase", "approval", "limit"], "Procurement_Guidelines.pdf", 7, "What is the monetary approval threshold for department heads?"),
    ("safety equipment checklist", ["PPE", "helmet", "goggles", "safety"], "Safety_Protocol_v3.pdf", 11, "What personal protective equipment is mandatory on the factory floor?"),
    ("maintenance inspection cycle", ["inspection", "monthly", "checklist", "maintenance"], "Maintenance_Schedule.pdf", 6, "How frequently must primary turbines undergo preventative maintenance?"),
]

for i in range(1, 101):
    topic_idx = (i - 1) % len(topics)
    keyword_stem, keywords, doc_name, page_num, base_q = topics[topic_idx]
    col = categories[(i - 1) % len(categories)]
    
    q_text = f"{base_q} (Variant {i})" if i > len(topics) else base_q
    
    questions.append({
        "id": f"REG-{i:03d}",
        "category": col,
        "question": q_text,
        "expected_answer": f"The document specifies clear requirements for {keyword_stem} under standard operating guidelines.",
        "expected_document": doc_name,
        "expected_page": page_num,
        "expected_keywords": keywords,
        "answer_correctness_target": 4.5,
        "citation_correctness_target": 4.8,
        "confidence_floor": 0.70
    })

with open(regression_dir / "questions.json", "w") as f:
    json.dump(questions, f, indent=2)

print(f"Generated {len(questions)} regression questions in {regression_dir / 'questions.json'}")
