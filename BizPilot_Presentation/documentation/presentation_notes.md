# Speaker notes

1827 words: about 13 minutes at a calm pace, plus time on screens and diagrams.

## Slide 1: BizPilot AI

Good morning. My project is BizPilot AI, a web platform that helps people set up and grow a business.
It is built for Nepal: amounts are in Nepali rupees and the reference data covers Nepali registration and employment topics.
In the next fifteen to twenty minutes I will explain the problem, show the working application with real screens,
and then explain how it is designed. All screens in this presentation use fictional demonstration data.
Let us start with what the platform is.

## Slide 2: Introduction

BizPilot AI is a centralized platform for two kinds of people: someone who wants to start a business, and someone who already runs one.
It brings five things together. First, guidance through a questionnaire and roadmap. Second, financial planning.
Third, regulatory information, which is shown only after an administrator has approved it. Fourth, planning for staff, premises and equipment.
Fifth, an AI advisor built on Google Gemini. It is a planning aid. It does not replace legal, tax or financial advice.
Next, why is this needed?

## Slide 3: Problem Statement

These are the difficulties the project addresses. Information about starting a business is scattered. It is not obvious which registrations apply.
Costs are hard to estimate, and people often forget deposits, salaries or contingency. Employment and rental rules are hard to read.
Planning happens across spreadsheets and notes, and nobody tells the owner what to do next.
I am describing these as practical difficulties; I have not run a market survey, so I do not quote statistics.
Next, how BizPilot AI responds to them.

## Slide 4: Proposed Solution

The idea is simple: problems go in on the left, the platform is in the middle, and planning outcomes come out on the right.
The platform keeps the business information in one place. It calculates costs from the user's own figures.
It shows regulatory records only after review. All arithmetic is done by normal program code, not by the AI.
The result is a business profile, an itemised budget, a checklist, a financial view and a report that can be edited and downloaded.
Next, the objectives I set for the project.

## Slide 5: Project Objectives

I set eight objectives. Simplify setup, centralize information, estimate expenses, and explain requirements.
Then support resource planning, project the finances, give AI-assisted advice and support growth for existing businesses.
Each of these maps to a module that you will see shortly. Before the modules, let us look at who uses the system.

## Slide 6: Target Users and System Roles

There are three roles. An entrepreneur and an existing owner share the same tools, but get different questions and a different report.
The administrator has a completely separate dashboard and does not use the business workspace.
The important technical point is at the bottom. The browser never decides the role. The server does, and it checks every request.
A normal user who types the admin address sees an access-denied page, and the admin API answers with status 403.
Now, the list of features.

## Slide 7: Major System Features

This is the module list, taken from the source code. Green means implemented and tested. Amber means partly implemented, and I will be honest about each one.
Registration depends on records an administrator approves. Employment and premises calculate from the owner's own figures, and statutory rules are shown as reference text.
The business plan draft is filled from a template, not written by AI. Notifications are inside the application only; there is no email or SMS reminder.
Let us follow a user through the system.

## Slide 8: Registration and Personalized Dashboard

A visitor registers and says whether they are starting a business or already own one. They answer the guided questions, and the answers are saved as a business profile.
The dashboard is built from that profile. Here you see a demonstration cafe. The header shows the business, type, industry and district.
The cards show startup investment, monthly costs, revenue, capital, funding gap and profit, all calculated from this user's inputs.
Below are a roadmap and the risks found, for example that the stated budget is larger than the capital reported.
If setup is incomplete, the dashboard asks the user to finish it. Next, the administrator's side.

## Slide 9: Administrator Dashboard

When an administrator signs in, they see a different application: the admin control centre, with its own sidebar.
The overview counts users, active and inactive accounts, administrators, businesses, new registrations and completed setups.
There are charts for user growth by day, week or month, users by role, businesses by industry, type and location, and platform activity.
The administrator can search users, activate or deactivate them and, with super-administrator rights, change roles. Businesses are view only.
The numbers on screen are real counts from the demonstration database; nothing is typed in by hand. Next, how a business profile is created.

## Slide 10: Business Setup Wizard

The wizard has five groups of questions. It is configuration driven, so questions can be added in one file without changing the screens.
New and existing businesses are asked different things, and some questions appear only for certain industries, for example seating for hospitality.
Users can save and come back later. When they finish, the answers update the business profile, premises and financial records.
If a required answer is missing, the application jumps to that section and marks the box in red. Next, costs.

## Slide 11: Business Cost Management

The owner records each cost with a category, a quantity and a low, typical and high unit cost, marked as one-off or monthly.
The line total is quantity multiplied by unit cost. There are eleven categories.
Items can be entered by hand or added from the price list, but only from records an administrator has approved, and the source is stored with the item.
The chart is an editable PowerPoint chart built from the demonstration cafe's figures. Next, registration requirements.

## Slide 12: Registration and Regulatory Management

This module helps the owner see what may be required: company incorporation, firm registration, tax registration and permits.
The content comes from reference records, not from the AI. A record is shown only after an administrator approves it, and it carries its source, authority and dates.
The owner can build a starter checklist, set due dates and tick tasks off. Permits and renewals are not tracked automatically.
The approvals in these screenshots were made for demonstration only. Real use needs a qualified person to verify each record against official sources.
Next, staff and premises.

## Slide 13: Employment and Premises Planning

On the left is employment planning. The owner lists positions, numbers and salaries, with benefits and overtime as their own figures.
The application adds them into the monthly cost. It does not calculate statutory items such as Social Security Fund contributions by itself; those rules are shown from approved records.
On the right is premises planning: rent, deposit, utilities, maintenance and rental tax. If the premises are owned, rent and deposit are excluded.
One honest limitation: the yearly rent increase is stored but not yet used. All these amounts feed the financial engine, which is next.

## Slide 14: Financial Planning and Analysis

The financial engine is the core of the system. It takes cost items, staff, premises and revenue assumptions and produces the totals.
For the demonstration cafe, the startup investment is about 8.26 lakh rupees, monthly expenses about 1.36 lakh and the funding gap 26 thousand.
The chart compares conservative, expected and optimistic cases; these depend on the low and high revenue the owner enters.
Cash flow is limited to monthly net profit and the closing cash after the first month; there is no multi-year projection yet.
The key design decision: arithmetic is done in ordinary code with decimal numbers, so results are repeatable. Next, the AI features.

## Slide 15: AI Business Advisor and Business Plan

The advisor is a chat that already knows the business. The server sends Gemini the question, the profile, the calculated figures and relevant approved records.
The system instructions tell the model not to invent official requirements. A simple check adds a note when an answer contains figures that were not supplied; it is a safeguard, not a guarantee.
Reports can include an AI recommendations section, clearly labelled as AI. The separate plan draft is filled from a template and edited by the owner.
If Gemini is not configured or the quota is used up, the user sees a clear message and the rest of the application keeps working.
Next, where the reference records come from.

## Slide 16: Excel Data Import and Approval Workflow

This is an important technical feature. An administrator uploads an Excel workbook. The system reads four known worksheets with openpyxl.
It validates each row, flags duplicates, and compares with earlier imports to find new, changed and unchanged rows. A preview is shown before anything is saved.
Imported rows wait as Pending Review. A person checks each source and approves or rejects it, with a comment. Only approved records reach users and the AI.
Every record keeps its worksheet, row number and original values, so any figure can be traced back. Next, the design diagrams, starting with use cases.

## Slide 17: UML Use Case Diagram

This is the use case diagram. Please click to build it actor by actor.
First the visitor, who can register, sign in and reset a password. Second the business user. Entrepreneur and Existing Business Owner are specialisations of it, shown with the hollow triangle, so they share these use cases.
Third the included and extended cases: consulting the advisor always loads approved references, and a report can optionally be extended with AI recommendations.
Fourth the administrator, who also signs in, and whose Excel import always includes validation and duplicate detection. Last, Gemini as an external actor.
Next, how these are built.

## Slide 18: System Architecture

This is the architecture as it exists in the code. Please click to reveal it layer by layer.
The presentation layer is a React single-page application. It talks to the API over JSON with a token that expires.
The API layer is Django REST Framework, which authenticates, checks the role and limits request rates.
The logic layer holds the questionnaire, finance engine, record matching, reports and the AI service.
The data layer handles Excel import and approval. Everything is stored through the Django ORM; SQLite is used now, and PostgreSQL is supported by configuration but not yet tested.
Gemini is the only external service in use. Next, the technology list.

## Slide 19: Technology Stack and Tools

The frontend uses React, Vite, Tailwind, React Router and Chart.js. The backend uses Python, Django and Django REST Framework, with openpyxl for Excel and ReportLab for PDF files.
Pandas appears in the requirements file but the importer does not actually use it, so I have not listed it.
The AI is Google Gemini. Quality is checked with Django tests, Vitest and browser journeys using Playwright with an accessibility scan.
These tests passed on a Windows laptop; Linux, PostgreSQL and load testing are still to be done. Finally, benefits and future work.

## Slide 20: Benefits, Future Scope and Conclusion

To summarise the benefits: one place for planning, clearer finances, structured information and AI support.
The next steps are verifying more official data, more jurisdictions, better forecasting and monitoring, integrations, a mobile application and stronger AI recommendations. None of these exist yet.
Before public launch the project also needs a legal review of the privacy notice, verified reference data, and hosting with monitoring.
BizPilot AI aims to make business planning, setup and growth more accessible. Thank you. I am happy to take questions.

