from __future__ import annotations

from sqlalchemy import Boolean, Date, DateTime, Float, Integer, MetaData, String, Table, Column

metadata = MetaData()

ACCOUNT = Table(
    "Account",
    metadata,
    Column("Id", String(18), primary_key=True),
    Column("Name", String(255)),
    Column("Type", String(50)),
    Column("Industry", String(50)),
    Column("AnnualRevenue", Float),
    Column("NumberOfEmployees", Integer),
    Column("BillingCountry", String(80)),
    Column("BillingState", String(80)),
    Column("Website", String(255)),
    Column("Rating", String(20)),
    Column("OwnerId", String(18)),
    Column("CreatedDate", DateTime),
    Column("Vertical", String(80)),
    Column("EngagementTier", String(40)),
    Column("ExpansionLikelihood", Float),
    Column("HealthScore", Float),
)

LEAD = Table(
    "Lead",
    metadata,
    Column("Id", String(18), primary_key=True),
    Column("Salutation", String(20)),
    Column("FirstName", String(80)),
    Column("LastName", String(80)),
    Column("Email", String(255)),
    Column("Phone", String(80)),
    Column("Company", String(255)),
    Column("Industry", String(50)),
    Column("LeadSource", String(50)),
    Column("Status", String(50)),
    Column("Rating", String(20)),
    Column("OwnerId", String(18)),
    Column("CreatedDate", DateTime),
    Column("ConvertedDate", DateTime),
    Column("IsConverted", Boolean),
    Column("ConvertedAccountId", String(18)),
    Column("ConvertedContactId", String(18)),
    Column("ConvertedOpportunityId", String(18)),
)

CONTACT = Table(
    "Contact",
    metadata,
    Column("Id", String(18), primary_key=True),
    Column("AccountId", String(18)),
    Column("Salutation", String(20)),
    Column("FirstName", String(80)),
    Column("LastName", String(80)),
    Column("Email", String(255)),
    Column("Phone", String(80)),
    Column("Department", String(80)),
    Column("Title", String(120)),
    Column("LeadSource", String(50)),
    Column("ReportsToId", String(18)),
    Column("LastActivityDate", Date),
    Column("CreatedDate", DateTime),
)

USER = Table(
    "User",
    metadata,
    Column("Id", String(18), primary_key=True),
    Column("Name", String(120)),
    Column("Title", String(120)),
    Column("UserRole", String(40)),
    Column("Department", String(80)),
    Column("Region", String(80)),
    Column("IsActive", Boolean),
    Column("HireDate", Date),
)

OPPORTUNITY = Table(
    "Opportunity",
    metadata,
    Column("Id", String(18), primary_key=True),
    Column("AccountId", String(18)),
    Column("OwnerId", String(18)),
    Column("Name", String(255)),
    Column("StageName", String(50)),
    Column("Probability", Float),
    Column("ForecastCategoryName", String(30)),
    Column("Type", String(40)),
    Column("LeadSource", String(50)),
    Column("CampaignId", String(18)),
    Column("Amount", Float),
    Column("CloseDate", Date),
    Column("NextStep", String(255)),
    Column("Description", String(1000)),
    Column("IsClosed", Boolean),
    Column("IsWon", Boolean),
    Column("CreatedDate", DateTime),
)

OPPORTUNITY_CONTACT_ROLE = Table(
    "OpportunityContactRole",
    metadata,
    Column("OpportunityId", String(18), primary_key=True),
    Column("ContactId", String(18), primary_key=True),
    Column("Role", String(50)),
    Column("IsPrimary", Boolean),
)

OPPORTUNITY_HISTORY = Table(
    "OpportunityHistory",
    metadata,
    Column("OpportunityId", String(18), primary_key=True),
    Column("StageName", String(50), primary_key=True),
    Column("Probability", Float),
    Column("Amount", Float),
    Column("CloseDate", Date),
    Column("CreatedDate", DateTime),
)

TASK = Table(
    "Task",
    metadata,
    Column("Id", String(18), primary_key=True),
    Column("OwnerId", String(18)),
    Column("Subject", String(50)),
    Column("Status", String(50)),
    Column("Priority", String(20)),
    Column("WhatId", String(18)),
    Column("WhoId", String(18)),
    Column("ActivityDate", Date),
    Column("CreatedDate", DateTime),
)

EVENT = Table(
    "Event",
    metadata,
    Column("Id", String(18), primary_key=True),
    Column("Subject", String(255)),
    Column("Type", String(50)),
    Column("ShowAs", String(30)),
    Column("WhatId", String(18)),
    Column("WhoId", String(18)),
    Column("StartDateTime", DateTime),
    Column("EndDateTime", DateTime),
)

CASE = Table(
    "Case",
    metadata,
    Column("Id", String(18), primary_key=True),
    Column("AccountId", String(18)),
    Column("Status", String(30)),
    Column("Priority", String(20)),
    Column("Origin", String(20)),
    Column("Type", String(40)),
    Column("CaseReason", String(80)),
    Column("OpenedDate", DateTime),
    Column("ClosedDate", DateTime),
    Column("SLA_Breached", Boolean),
)

CAMPAIGN = Table(
    "Campaign",
    metadata,
    Column("Id", String(18), primary_key=True),
    Column("Name", String(255)),
    Column("Type", String(40)),
    Column("Status", String(30)),
    Column("StartDate", Date),
    Column("EndDate", Date),
    Column("BudgetedCost", Float),
    Column("ActualCost", Float),
    Column("ExpectedRevenue", Float),
)

CAMPAIGN_MEMBER = Table(
    "CampaignMember",
    metadata,
    Column("CampaignId", String(18), primary_key=True),
    Column("LeadId", String(18), primary_key=True),
    Column("ContactId", String(18), primary_key=True),
    Column("Status", String(50)),
)

CONTRACT = Table(
    "Contract",
    metadata,
    Column("Id", String(18), primary_key=True),
    Column("AccountId", String(18)),
    Column("Status", String(20)),
    Column("ContractTermMonths", Integer),
    Column("StartDate", Date),
    Column("EndDate", Date),
    Column("ContractType", String(80)),
)
