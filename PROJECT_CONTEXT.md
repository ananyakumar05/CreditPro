# CreditPro: Project Context

## 1. Project Overview

CreditPro is a web-based alternative creditworthiness profile-building platform for individuals and businesses with limited conventional credit history, initially focusing on farmers and startups in India.

The objective is to help borrowers gradually build a meaningful financial profile using recurring, relevant and verifiable financial evidence.

CreditPro is not a lender. It does not approve loans or guarantee loan approval.

## 2. Initial User Roles

- Borrower
- Administrator

A lender portal and loan discovery module are planned for a later phase.

## 3. Initial Borrower Segments

### Farmers
Potential evidence:
- Crop and agricultural activity records
- Input costs
- Harvest and produce-sale records
- Seasonal income and expenses
- Relevant financial bills and transaction summaries

### Startups
Potential evidence:
- Revenue and expense records
- Invoices and orders
- Recurring operating bills
- Business activity
- Available transaction summaries

The architecture should support additional borrower segments later.

## 4. Core Product Modules

1. Authentication and onboarding
2. Borrower profiles
3. Evidence submission and management
4. Administrator verification
5. Creditworthiness assessment
6. Profile progress and explanations

Loan discovery is outside the initial MVP scope.

## 5. Assessment Principles

The proposed assessment considers:

- Consistency and quality of evidence
- Financial capacity and activity
- Repayment behaviour

Missing evidence must not automatically be interpreted as financial risk or missed repayment.

For first-time borrowers without repayment history, repayment behaviour should be marked unavailable rather than negative.

Profile confidence and financial assessment should be distinguishable.

No assessment formula should be presented as scientifically validated without appropriate data and testing.

## 6. Technology Stack

- Frontend: React + TypeScript
- Backend: Python + FastAPI
- Database: PostgreSQL
- ORM: SQLAlchemy
- Initial assessment: Transparent rule-based engine
- Experimental ML: Scikit-learn / XGBoost, only when suitable data is available
- Explainability: SHAP, if appropriate

Use a modular monolithic architecture for the initial MVP.

## 7. Privacy and Security

- Obtain consent before collecting or processing evidence.
- Collect only necessary information.
- Apply role-based access control.
- Protect sensitive information and uploaded documents.
- Maintain relevant audit records.
- Do not implement continuous location tracking.
- Do not assume local processing alone guarantees privacy.

## 8. Development Principles

- Build incrementally.
- Prioritise working, testable features.
- Keep frontend, backend and database responsibilities separate.
- Write maintainable and documented code.
- Add tests for important functionality.
- Do not invent data or claim that planned features are implemented.
- Clearly label simulated data.
- Ask before making major architectural or scope changes.

## 9. Current Project Stage

The project is at the beginning of implementation.

No application features should be assumed to exist yet.

The immediate goal is a working MVP for the first product-oriented project review.