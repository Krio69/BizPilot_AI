# Database

Migrations: `0001_initial`, `0002_platform_upgrade`. Money is stored as Decimal; reference rates keep four decimal places.

- `auth.User` 1:1 `Profile`; 1:N `Business`
- `Business` 1:N `Expense`, `StaffPlan`, `ComplianceTask`, `BusinessReport` (unique version per business), `Conversation`
- `Business` 1:1 `PremisesPlan`, `FinancialPlan`, `BusinessPlan`, `QuestionnaireResponse`
- `Conversation` 1:N `Message`
- `ImportBatch` 1:N `ReferenceRecord` (worksheet, row, original values, status) 1:N `DataReview`
- `Expense` and `ComplianceTask` may point to an approved `ReferenceRecord`
- `AIUsage`, `AuditLog`, `Notification`; `ReferenceSource` is defined but unused

Deleting a user removes their businesses and everything under them. Audit and usage rows are kept without the user link.
