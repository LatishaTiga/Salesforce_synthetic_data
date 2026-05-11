from __future__ import annotations

ACCOUNT_TYPES = [
    "Prospect",
    "Customer - Direct",
    "Customer - Channel",
    "Partner",
    "Competitor",
    "Other",
]

INDUSTRIES = [
    "Agriculture",
    "Apparel",
    "Banking",
    "Biotechnology",
    "Chemicals",
    "Communications",
    "Construction",
    "Consulting",
    "Education",
    "Electronics",
    "Energy",
    "Engineering",
    "Entertainment",
    "Environmental",
    "Finance",
    "Food & Beverage",
    "Government",
    "Healthcare",
    "Hospitality",
    "Insurance",
    "Machinery",
    "Manufacturing",
    "Media",
    "Not For Profit",
    "Recreation",
    "Retail",
    "Shipping",
    "Technology",
    "Telecommunications",
    "Transportation",
    "Utilities",
    "Other",
]

RATINGS = ["Hot", "Warm", "Cold"]
SALUTATIONS = ["Mr.", "Ms.", "Mrs.", "Dr.", "Prof."]
LEAD_SOURCES = [
    "Web",
    "Phone Inquiry",
    "Partner Referral",
    "Purchased List",
    "Trade Show",
    "Internal",
    "Employee Referral",
    "Other",
]
LEAD_STATUSES = [
    "Open - Not Contacted",
    "Working - Contacted",
    "Closed - Converted",
    "Closed - Not Converted",
]
USER_ROLES = ["AE", "SDR", "SE", "Manager", "RevOps", "CSM"]
OPPORTUNITY_STAGES = [
    "Prospecting",
    "Qualification",
    "Needs Analysis",
    "Value Proposition",
    "Id. Decision Makers",
    "Perception Analysis",
    "Proposal/Price Quote",
    "Negotiation/Review",
    "Closed Won",
    "Closed Lost",
]
FORECAST_CATEGORIES = ["Omitted", "Pipeline", "Best Case", "Commit", "Closed"]
OPPORTUNITY_TYPES = ["New Business", "Existing Business", "Add-On Business", "Renewal"]
OCR_ROLES = [
    "Business User",
    "Decision Maker",
    "Economic Buyer",
    "Economic Decision Maker",
    "Evaluator",
    "Executive Sponsor",
    "Influencer",
    "Technical Buyer",
    "Other",
]
TASK_SUBJECTS = ["Call", "Email", "Send Letter", "Send Quote", "Other"]
TASK_STATUSES = [
    "Not Started",
    "In Progress",
    "Completed",
    "Waiting on someone else",
    "Deferred",
]
TASK_PRIORITIES = ["High", "Normal", "Low"]
EVENT_TYPES = ["Call", "Email", "Meeting", "Send Letter", "Send Quote", "Other"]
EVENT_SHOW_AS = ["Busy", "Free", "Out of Office", "Tentative"]
CASE_STATUSES = ["New", "Working", "Escalated", "Closed"]
CASE_PRIORITIES = ["Low", "Medium", "High"]
CASE_ORIGINS = ["Phone", "Email", "Web"]
CASE_TYPES = ["Question", "Problem", "Feature Request"]
CASE_REASONS = [
    "User didn't attend training",
    "Complex functionality",
    "Breakdown in process",
    "Incomplete documentation",
    "Missing feature",
    "Performance",
    "Pricing",
    "Installation",
    "User didn't read documentation",
    "Other",
]
CAMPAIGN_TYPES = ["Email", "Webinar", "Conference", "Partner", "Direct Mail", "Other"]
CAMPAIGN_STATUSES = ["Planned", "In Progress", "Completed", "Aborted"]
CONTRACT_STATUSES = ["Draft", "InApproval", "Activated"]
ENGAGEMENT_TIERS = ["Strategic", "Growth", "Core", "Emerging"]
VERTICALS = [
    "Cloud Transformation",
    "Data Platform",
    "AI & Automation",
    "ERP Modernization",
    "Cybersecurity",
    "Managed Services",
]

STAGE_PROBABILITIES = {
    "Prospecting": 10,
    "Qualification": 20,
    "Needs Analysis": 35,
    "Value Proposition": 50,
    "Id. Decision Makers": 60,
    "Perception Analysis": 70,
    "Proposal/Price Quote": 80,
    "Negotiation/Review": 90,
    "Closed Won": 100,
    "Closed Lost": 0,
}

FORECAST_BY_STAGE = {
    "Prospecting": "Pipeline",
    "Qualification": "Pipeline",
    "Needs Analysis": "Best Case",
    "Value Proposition": "Best Case",
    "Id. Decision Makers": "Best Case",
    "Perception Analysis": "Commit",
    "Proposal/Price Quote": "Commit",
    "Negotiation/Review": "Commit",
    "Closed Won": "Closed",
    "Closed Lost": "Closed",
}

NEXT_STEPS = {
    "Prospecting": "Schedule discovery call",
    "Qualification": "Confirm buying criteria",
    "Needs Analysis": "Document technical requirements",
    "Value Proposition": "Align solution roadmap to business case",
    "Id. Decision Makers": "Map stakeholder committee",
    "Perception Analysis": "Address implementation objections",
    "Proposal/Price Quote": "Review SOW and pricing package",
    "Negotiation/Review": "Complete procurement and legal redlines",
    "Closed Won": "Begin onboarding and project kickoff",
    "Closed Lost": "Capture loss reason and nurture plan",
}

SERVICE_LINES = [
    "Systems Integration",
    "Cloud Implementation",
    "Data Engineering",
    "AI Solutions",
    "ERP / CRM Implementation",
    "Cybersecurity Consulting",
    "Managed Services",
    "Technical Support",
]

DEPARTMENT_TITLES = {
    "Technology": [
        ("Engineering", "VP Engineering"),
        ("IT", "CIO"),
        ("Data", "Director of Data Engineering"),
        ("Security", "Security Architect"),
    ],
    "Finance": [
        ("Finance", "CFO"),
        ("Procurement", "Procurement Manager"),
        ("Operations", "Transformation Director"),
    ],
    "Healthcare": [
        ("IT", "VP Digital Health"),
        ("Operations", "Clinical Systems Director"),
        ("Security", "Compliance Officer"),
    ],
}

REGION_COUNTRIES = {
    "North America": [
        ("United States", ["CA", "NY", "TX", "WA", "IL", "MA", "CO"]),
        ("Canada", ["ON", "BC", "QC"]),
    ],
    "EMEA": [
        ("United Kingdom", ["ENG"]),
        ("Germany", ["BE", "BW", "BY"]),
        ("France", ["IDF", "ARA"]),
        ("United Arab Emirates", ["DU", "AZ"]),
    ],
    "APAC": [
        ("India", ["KA", "MH", "DL", "TG"]),
        ("Singapore", ["SG"]),
        ("Australia", ["NSW", "VIC"]),
        ("Japan", ["13", "27"]),
    ],
    "LATAM": [
        ("Brazil", ["SP", "RJ", "MG"]),
        ("Mexico", ["CMX", "JAL"]),
        ("Chile", ["RM"]),
        ("Colombia", ["DC", "ANT"]),
    ],
}

REGION_WEIGHTS = {
    "North America": 0.42,
    "EMEA": 0.26,
    "APAC": 0.22,
    "LATAM": 0.10,
}

OBJECT_PREFIXES = {
    "Account": "001",
    "Lead": "00Q",
    "Contact": "003",
    "User": "005",
    "Opportunity": "006",
    "Task": "00T",
    "Event": "00U",
    "Case": "500",
    "Campaign": "701",
    "Contract": "800",
}

PICKLIST_FIELDS = {
    "Account": {"Type": ACCOUNT_TYPES, "Industry": INDUSTRIES, "Rating": RATINGS},
    "Lead": {
        "Salutation": SALUTATIONS,
        "Industry": INDUSTRIES,
        "LeadSource": LEAD_SOURCES,
        "Status": LEAD_STATUSES,
        "Rating": RATINGS,
    },
    "Contact": {"Salutation": SALUTATIONS},
    "User": {"UserRole": USER_ROLES},
    "Opportunity": {
        "StageName": OPPORTUNITY_STAGES,
        "ForecastCategoryName": FORECAST_CATEGORIES,
        "Type": OPPORTUNITY_TYPES,
        "LeadSource": LEAD_SOURCES,
    },
    "OpportunityContactRole": {"Role": OCR_ROLES},
    "Task": {"Subject": TASK_SUBJECTS, "Status": TASK_STATUSES, "Priority": TASK_PRIORITIES},
    "Event": {"Type": EVENT_TYPES, "ShowAs": EVENT_SHOW_AS},
    "Case": {
        "Status": CASE_STATUSES,
        "Priority": CASE_PRIORITIES,
        "Origin": CASE_ORIGINS,
        "Type": CASE_TYPES,
        "CaseReason": CASE_REASONS,
    },
    "Campaign": {"Type": CAMPAIGN_TYPES, "Status": CAMPAIGN_STATUSES},
    "Contract": {"Status": CONTRACT_STATUSES},
}
