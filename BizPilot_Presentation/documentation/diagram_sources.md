# Diagram sources

The diagrams in the presentation are editable PowerPoint shapes, drawn by `slide_use_case()` and
`slide_architecture()` in `presentation/generate_presentation.py`. The text versions below describe the same
model for use in PlantUML or Mermaid; their automatic layout will differ from the slides.

## UML use case diagram (PlantUML)

```plantuml
@startuml
left to right direction
actor Visitor
actor "Business user" as User
actor Entrepreneur
actor "Existing Business Owner" as Owner
actor Administrator as Admin
actor "Gemini AI" as AI <<external>>
Entrepreneur --|> User
Owner --|> User

rectangle "BizPilot AI" {
  usecase Register
  usecase "Sign in" as Login
  usecase "Reset password" as Reset
  usecase "Set up business profile" as Setup
  usecase "View personal dashboard" as Dash
  usecase "Estimate business costs" as Costs
  usecase "Plan employment and premises" as Resources
  usecase "Perform financial planning" as Finance
  usecase "View registration records" as Rules
  usecase "Draft business plan" as Plan
  usecase "Consult AI advisor" as Advisor
  usecase "Generate report" as Report
  usecase "Load approved references" as Refs
  usecase "Add AI recommendations" as AIRec
  usecase "View admin analytics" as Analytics
  usecase "Manage users and roles" as Users
  usecase "View businesses" as Businesses
  usecase "Import Excel workbook" as Import
  usecase "Validate and detect duplicates" as Validate
  usecase "Approve or reject records" as Review
  usecase "View activity logs" as Logs
}

Visitor -- Register
Visitor -- Login
Visitor -- Reset
User -- Setup
User -- Dash
User -- Costs
User -- Resources
User -- Finance
User -- Rules
User -- Plan
User -- Advisor
User -- Report
Admin -- Login
Admin -- Analytics
Admin -- Users
Admin -- Businesses
Admin -- Import
Admin -- Review
Admin -- Logs
Advisor ..> Refs : <<include>>
Import ..> Validate : <<include>>
AIRec ..> Report : <<extend>>
Advisor -- AI
AIRec -- AI
@enduml
```

## System architecture (Mermaid)

```mermaid
flowchart TB
  P["Presentation: React 18, Vite 6, Tailwind, React Router, Chart.js, Axios"]
  A["Application / API: Django 5.2, DRF, expiring tokens, role permissions, rate limits"]
  L["Business logic: questionnaire, finance engine, record matching, reports and PDF, AI advisor"]
  D["Data management: Excel upload, openpyxl, validation, duplicates, admin approval"]
  DB[("SQLite, via Django ORM")]
  PG[("PostgreSQL: supported, untested")]
  G["Google Gemini API"]
  M["SMTP e-mail: supported, not set up"]
  P <-->|"HTTPS / JSON + token"| A
  A <--> L
  L <--> D
  D <--> DB
  DB -.- PG
  L <-->|HTTPS| G
  A -.-> M
```
