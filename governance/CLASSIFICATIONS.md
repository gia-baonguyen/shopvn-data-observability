# Data Classification Levels — ShopVN Governance

Mọi column trong contracts/*.yml phải có 1 trong 4 classification levels.
Classification quyết định ai được access, có cần masking, có audit không.

## Levels

| Level | Sensitivity | Examples | Required action |
|---|---|---|---|
| `public` | Không có rủi ro nếu lộ | `product.name`, `country`, `product.category` | None |
| `internal` | Ít rủi ro, nội bộ | `order_id`, `status`, `created_at` | RBAC default |
| `confidential` | Rủi ro trung bình, là PII | `email`, `phone`, `full_name` | Mask cho `analyst` role |
| `restricted` | Rủi ro cao, regulated | `passport_number`, `credit_card`, `national_id`, `dob` | Mask cho mọi role trừ `pii_officer` |

## Decision matrix

```
Câu hỏi cho mỗi column:
  1. Có thể publish ra public không?           → public
  2. Chỉ team nội bộ thấy được?                → internal
  3. Là PII (có thể identify cá nhân)?         → confidential
  4. Regulated (GDPR Article 9, BVDLCN 2023)?  → restricted
```

## Enforcement points

- **Contracts**: mỗi column có field `classification`, JSON schema validate
- **Masked views**: auto-generated SQL views áp dụng masking per role
- **Audit log**: column `confidential` + `restricted` luôn log mọi access
- **Policy engine** (Sprint 3): forbid restricted in marts không masked
- **GDPR forget** (Sprint 2): tự động anonymize confidential + restricted

## Vietnamese context

Tuân thủ **Luật Bảo vệ Dữ liệu Cá nhân (BVDLCN) 2023** + Nghị định 13/2023:
- `confidential` ≈ "Dữ liệu cá nhân cơ bản"
- `restricted` ≈ "Dữ liệu cá nhân nhạy cảm" (Art. 2 § 4)

User có quyền:
- Truy cập (Art. 11) → query qua API
- Chỉnh sửa (Art. 11) → MySQL UPDATE
- Xóa (Art. 16) → GDPR forget flow
- Phản đối xử lý (Art. 9) → ngừng include trong marts

## Detection mapping (auto-classify)

Pattern matcher (`tools/governance/patterns.py`) tự suggest classification:

| Detector match | Suggested level |
|---|---|
| Regex: email, phone, IBAN | `confidential` |
| Regex: CCCD, passport, credit card | `restricted` |
| Column name: `dob`, `birth`, `ssn` | `restricted` |
| Column name: `email`, `phone`, `name` | `confidential` |
| Column name: `address`, `ip` | `confidential` |
| Default (nothing matched) | `internal` |

Suggest là **propose** — human luôn approve qua PR sửa contract YAML.
