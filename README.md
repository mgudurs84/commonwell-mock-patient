# CVS IAS Application - CommonWell Integration

Complete code structure for JWT creation and patient management in CommonWell Integration environment **without CLEAR integration**.

Based on **CommonWell Specification V4.4**.

---

## Table of Contents

1. [Project Structure](#project-structure)
2. [Quick Start](#quick-start)
3. [Configuration](#configuration)
4. [JWT Structure](#jwt-structure)
5. [Patient Object Structure](#patient-object-structure)
6. [Usage Examples](#usage-examples)
7. [API Reference](#api-reference)
8. [Testing Without CLEAR](#testing-without-clear)

---

## Project Structure

```
cvs_ias_commonwell/
├── config.py                    # Configuration management
├── main.py                      # Main entry point
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variables template
├── README.md                    # This file
│
├── models/                      # Data models
│   ├── __init__.py
│   ├── patient.py              # Patient object model
│   └── jwt_claims.py           # JWT claims model
│
├── services/                    # Business logic services
│   ├── __init__.py
│   ├── jwt_service.py          # JWT creation service
│   ├── patient_service.py      # Patient management service
│   └── commonwell_client.py    # HTTP client with mTLS
│
├── utils/                       # Utilities
│   ├── __init__.py
│   ├── patient_id_generator.py # Patient ID generation
│   └── logging_config.py       # Logging configuration
│
└── tests/                       # Unit tests
    └── __init__.py
```

---

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

Copy `.env.example` to `.env` and update:

```bash
cp .env.example .env
```

Edit `.env` with your values:

```env
CW_ORG_OID=2.16.840.1.113883.3.YOUR_ACTUAL_OID
CW_ASSIGNING_AUTHORITY_ID=2.16.840.1.113883.3.YOUR_ACTUAL_OID.1
CW_ORG_NAME=CVS Health Corporation
CW_PRIVATE_KEY_PATH=/actual/path/to/private_key.pem
CW_CERTIFICATE_PATH=/actual/path/to/certificate.pem
```

### 3. Run Tests

```bash
# Run all tests
python main.py

# JWT only
python main.py --jwt-only

# Create test patient
python main.py --create-patient

# Debug mode
python main.py --debug
```

---

## Configuration

Configuration can be set via:
1. **Environment variables** (recommended for production)
2. **.env file** (for local development)
3. **Direct instantiation** (for testing)

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `CW_ORG_OID` | Organization OID from CommonWell portal | Yes |
| `CW_ASSIGNING_AUTHORITY_ID` | Assigning Authority ID (usually OID + ".1") | Yes |
| `CW_ORG_NAME` | Organization name | Yes |
| `CW_PRIVATE_KEY_PATH` | Path to RSA private key (PEM) | Yes |
| `CW_CERTIFICATE_PATH` | Path to X.509 certificate (PEM) | Yes |
| `CW_BASE_URL` | CommonWell API URL | No (default: Integration) |
| `CW_JWT_EXPIRATION_HOURS` | JWT expiration (max 8) | No (default: 1) |
| `CW_MOCK_CLEAR_OID` | Mock CLEAR OID for testing | No |

### CommonWell Portal Requirements

Before running, ensure in CommonWell Management Portal:
- [ ] Organization created and active
- [ ] Certificate uploaded (Authentication)
- [ ] Certificate uploaded (Signing)
- [ ] Gateway type: FHIR
- [ ] REQUEST purpose of use enabled
- [ ] Assigning Authority configured

---

## JWT Structure

### Required Claims (Spec Section 7.3.1)

```json
{
    "iss": "self",
    "aud": "urn:commonwellalliance.org",
    "nbf": 1705000000,
    "exp": 1705003600,
    
    "urn:oasis:names:tc:xacml:1.0:subject:subject-id": "CVS IAS Patient Portal",
    "urn:oasis:names:tc:xspa:1.0:subject:organization": "CVS Health Corporation",
    "urn:oasis:names:tc:xspa:1.0:subject:organization-id": "urn:oid:2.16.840.1.113883.3.XXX",
    "urn:oasis:names:tc:xacml:2.0:subject:role": "116154003",
    "urn:oasis:names:tc:xspa:1.0:subject:purposeofuse": "REQUEST",
    "urn:nhin:names:saml:homeCommunityId": "urn:oid:2.16.840.1.113883.3.XXX"
}
```

### With TEFCA Extension (IAS v2)

```json
{
    "...standard claims...",
    
    "extensions": {
        "tefca_ias": {
            "id_token": "{BASE64_ENCODED_CLEAR_OIDC_TOKEN}"
        }
    }
}
```

### Role Codes

| Code | Description | Use Case |
|------|-------------|----------|
| `116154003` | Patient | IAS (Individual Access) |
| `112247003` | Medical doctor | Treatment |
| `307785004` | Medical secretary | Operations |

### Purpose of Use

| Code | Description |
|------|-------------|
| `REQUEST` | Patient Request (IAS) |
| `TREATMENT` | Treatment |
| `PAYMENT` | Payment |
| `OPERATIONS` | Health Care Operations |

---

## Patient Object Structure

### Required Fields (Spec Section 8.4.6)

```json
{
    "identifier": [
        {
            "value": "PATIENT-001",
            "system": "2.16.840.1.113883.3.XXX.1",
            "use": "official"
        },
        {
            "value": "CLEAR-ABC123",
            "system": "2.16.840.1.113883.3.CLEAR.1",
            "use": "secondary",
            "type": "IAL2",
            "assigner": "CLEAR"
        }
    ],
    "name": [{
        "family": ["Doe"],
        "given": ["John", "Q"],
        "use": "usual"
    }],
    "birthDate": "1980-01-15",
    "gender": "M",
    "address": [{
        "line": ["123 Main St"],
        "city": "Tampa",
        "state": "FL",
        "postalCode": "33601"
    }],
    "alternatePatients": [{
        "identifier": [{
            "value": "CLEAR-ABC123",
            "system": "2.16.840.1.113883.3.CLEAR.1",
            "type": "IAL2"
        }],
        "name": [{"family": ["Doe"], "given": ["John"]}],
        "birthDate": "1980-01-15",
        "address": [{"city": "Tampa", "state": "FL", "postalCode": "33601"}]
    }]
}
```

### For IAS (Section 11.1.1)

- **Alternative Identifier** is REQUIRED
- Must have `type: "IAL2"`
- Must include OID of identity proofing vendor
- `alternatePatients` contains validated demographics from CLEAR

---

## Usage Examples

### Create JWT Token

```python
from config import CommonWellConfig
from services.jwt_service import JWTService

config = CommonWellConfig()
jwt_service = JWTService(config)

# Basic IAS JWT
token = jwt_service.create_ias_token()

# JWT with TEFCA extension (real CLEAR token)
token = jwt_service.create_ias_token_with_tefca(clear_oidc_token)

# JWT with mock TEFCA (testing only)
token = jwt_service.create_ias_token_with_mock_tefca()
```

### Create Patient

```python
from config import CommonWellConfig
from models.patient import Patient
from services.patient_service import PatientService

config = CommonWellConfig()
patient_service = PatientService(config)

# Create IAS patient
patient = Patient.create_ias_patient(
    patient_id="MRN-12345",
    assigning_authority_oid=config.assigning_authority_id,
    first_name="John",
    last_name="Doe",
    dob="1980-01-15",
    street="123 Main St",
    city="Tampa",
    state="FL",
    zip_code="33601",
    clear_id="CLEAR-ABC123",
    clear_oid="2.16.840.1.113883.3.CLEAR.1",
    clear_name="CLEAR"
)

# Send to CommonWell
result = patient_service.create_patient(patient)
```

### Create Test Patient (No CLEAR)

```python
from services.patient_service import PatientService

patient_service = PatientService(config)
result = patient_service.create_test_patient()

print(f"Patient ID: {result['patient_id']}")
```

### Get Patient

```python
patient = patient_service.get_patient("MRN-12345")
```

### Get Patient Links

```python
links = patient_service.get_patient_links("MRN-12345")
```

---

## API Reference

### Endpoints (Spec Section 8)

| Operation | Method | Endpoint |
|-----------|--------|----------|
| Create Patient | POST | `/v2/org/{OrgId}/Patient` |
| Get Patient | GET | `/v2/org/{OrgId}/Patient/{PatientID}` |
| Delete Patient | DELETE | `/v2/org/{OrgId}/Patient/{PatientID}` |
| Get Links | GET | `/v2/org/{OrgId}/PatientLink/{PatientID}` |
| Get Probable Links | GET | `/v2/org/{OrgId}/ProbableLink/{PatientID}` |

### PatientID Format

```
IdentifierValue^^^&AssigningAuthorityOID&ISO
```

Example: `MRN-12345^^^&2.16.840.1.113883.3.XXX.1&ISO`

---

## Testing Without CLEAR

### What You CAN Test

| Feature | Status | Notes |
|---------|--------|-------|
| JWT Creation | ✅ | Full structure with RS256 signing |
| mTLS Connection | ✅ | Certificate authentication |
| Patient Create | ✅ | With mock IAL-2 identifier |
| Patient Get | ✅ | Retrieve by ID |
| Patient Delete | ✅ | Mark as inactive |
| Get Links API | ✅ | Structure only |

### What Requires CLEAR

| Feature | Status | Notes |
|---------|--------|-------|
| Autolinking | ❌ | Requires real IAL-2 |
| LOLA 2 Matches | ❌ | Requires autolinking |
| Document Query | ❌ | Requires LOLA 2 links |
| Full IAS Flow | ❌ | Requires real CLEAR |

---

## Error Handling

### Common Errors

| Status | Cause | Solution |
|--------|-------|----------|
| 400 | Invalid patient object | Check required fields |
| 401 | Authentication failed | Check JWT and certificate |
| 403 | Forbidden | Check organization permissions |
| 404 | Patient not found | Verify patient ID format |
| 409 | Patient exists | Patient already created |

### SSL/mTLS Errors

- Certificate not uploaded to portal
- Certificate expired
- Private key doesn't match certificate

---

## Version

- **Specification**: CommonWell V4.4
- **Python**: 3.8+
- **Date**: January 2026

---

## Support

- CommonWell Documentation: https://docs.commonwellalliance.org
- CommonWell Portal: https://portal.integration.commonwellalliance.org
