# Project Naming & Coding Conventions (Python – AWS Lambda & AWS CDK)

This document defines mandatory naming and coding conventions for this project.
The goal is to ensure consistency, clarity, scalability, and maintainability across all teams and repositories.

These rules apply to:
- AWS CDK (Python)
- AWS Lambda (Python)
- API development
- Infrastructure and application code

---

## 1. Lambda Functions

### Naming Format
```
<domain>-<capability>-<action>
```

### Rules
- Use lowercase kebab-case
- Avoid abbreviations
- One Lambda must have a single responsibility

### Examples
```
payments-refund-create
payments-refund-validate
users-profile-update
orders-invoice-generate
```

---

## 2. CDK Stacks

### Naming Format
```
<service>-<env>-stack
```

### Rules
- Environment must be explicit
- One stack per logical boundary
- Do not mix unrelated services

### Examples
```
payments-prod-stack
payments-dev-stack
users-stage-stack
notifications-prod-stack
```

---

## 3. Environment Variables

### Naming Format
```
UPPER_SNAKE_CASE
```

### Rules
- Prefix shared variables with domain or service name
- Never hardcode resource names in Lambda code
- All reusable resource identifiers must be injected via environment variables
- CDK is responsible for setting environment variables

### Examples
```
PAYMENTS_TABLE_NAME
USERS_TABLE_NAME
ORDERS_BUCKET_NAME
AUTH_USER_POOL_ID
```

---

## 4. Files & Folders (Python)

### Naming Format
```
lowercase_snake_case
```

### Rules
- Follow PEP 8
- No abbreviations
- Avoid vague names like utils, common, helpers
- Names must clearly describe responsibility

### Good Examples
```
payment_refund_handler.py
order_validation_service.py
user_profile_controller.py
```

### Bad Examples
```
utils.py
helper.py
common_functions.py
```

---

## 5. Variables

### Naming Format
```
snake_case
```

### Rules
- Use descriptive names
- Avoid single-letter variables except loop counters
- Boolean variables must read like questions

### Examples
```
refund_amount = 500
is_payment_successful = True
user_profile_response = {}
```

---

## 6. Constants

### Naming Format
```
UPPER_SNAKE_CASE
```

### Rules
- Use for fixed values only
- Group related constants
- Prefer enums for related values

### Examples
```
MAX_RETRY_COUNT = 3
DEFAULT_TIMEOUT_SECONDS = 5
```

---

## 7. Functions

### Naming Format
```
snake_case
```

### Rules
- Function names must be verbs
- Clearly describe behavior
- Avoid generic names like handle, process, do

### Good Examples
```
create_refund()
validate_payment_request()
fetch_user_profile()
generate_invoice_pdf()
```

### Bad Examples
```
handle()
process_data()
do_task()
```

---

## 8. Lambda Handlers

### Naming Format
```
snake_case
```

### Rules
- Handler name must match Lambda responsibility
- Export only the handler function
- No business logic directly inside handlers

### Example
```python
def create_refund_handler(event, context):
    pass
```

---

## 9. Classes

### Naming Format
```
PascalCase
```

### Rules
- Use nouns
- Single responsibility per class
- Avoid generic names like Manager or Helper

### Examples
```python
class PaymentService:
    pass

class RefundRepository:
    pass

class UserProfileController:
    pass
```

---

## 10. Interfaces / Abstract Base Classes

### Naming Format
```
PascalCase
```

### Rules
- Use abstract base classes for contracts
- Name should reflect responsibility

### Example
```python
from abc import ABC, abstractmethod

class PaymentGateway(ABC):
    @abstractmethod
    def charge(self):
        pass
```

---

## 11. Type Hints

### Rules
- Use Python type hints everywhere
- Custom types must use PascalCase

### Example
```python
from typing import Literal

PaymentStatus = Literal["PENDING", "SUCCESS", "FAILED"]
Environment = Literal["dev", "stage", "prod"]
```

---

## 12. Enums

### Naming Format
- Enum names: PascalCase
- Enum values: UPPER_SNAKE_CASE

### Example
```python
from enum import Enum

class PaymentStatus(Enum):
    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
```

---

## 13. API Paths

### Naming Format
```
/lowercase-kebab-case
```

### Rules
- Use nouns, not verbs
- Prefer plural resource names

### Examples
```
POST /payments/refunds
GET  /users/profiles/{user_id}
PUT  /orders/{order_id}/status
```

---

## 14. DynamoDB

### Table Naming Format
```
<service>-<env>-<entity>
```

### Examples
```
payments-prod-refunds
users-dev-profiles
orders-stage-transactions
```

### Attribute Naming
```
snake_case
```

---

## 15. CDK Resource Variables

### Naming Format
```
snake_case
```

### Rules
- Resource names must not be duplicated in Lambda code
- Pass resource identifiers to Lambda via environment variables

### Example
```python
payments_table = dynamodb.Table(
    self,
    "PaymentsTable",
    table_name=table_name
)
```

---

## 16. Git Branches

### Naming Format
```
<type>/<short-description>
```

### Examples
```
feature/payment-refund
bugfix/user-session-expiry
hotfix/prod-payment-failure
```

---

## 17. General Rules

- Prefer clarity over cleverness
- Be explicit and descriptive
- No magic strings
- No hardcoded AWS resource names
- Follow PEP 8 consistently
- Do not mix naming styles within the same file

---

## 18. Enforcement (Recommended)

- black for formatting
- ruff or flake8 for linting
- mypy for type checking
- pre-commit hooks
- CI checks for linting and CDK synth

---

## 19. Ownership

All contributors are responsible for following these conventions.
Pull requests that violate these rules must be corrected before merge.
