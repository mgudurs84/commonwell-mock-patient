"""
================================================================================
CVS IAS Application - Configuration
================================================================================
Centralized configuration for CommonWell Integration.

Configuration can be set via:
1. Environment variables (recommended for production)
2. .env file (for local development)
3. Direct instantiation (for testing)

Based on CommonWell Specification V4.4
================================================================================
"""

import os
from dataclasses import dataclass, field
from typing import Optional
from dotenv import load_dotenv

# Load .env file if present
load_dotenv()


@dataclass
class CommonWellConfig:
    """
    Configuration for CommonWell API connection.
    
    All values can be overridden via environment variables with prefix CW_
    Example: CW_ORG_OID, CW_PRIVATE_KEY_PATH, etc.
    """
    
    # ==========================================================================
    # ORGANIZATION DETAILS
    # Get these from CommonWell Management Portal
    # ==========================================================================
    
    # Organization OID assigned by CommonWell
    # Format: 2.16.840.1.113883.3.XXXX.X
    org_oid: str = field(
        default_factory=lambda: os.getenv(
            "CW_ORG_OID", 
            "2.16.840.1.113883.3.YOUR_ORG_OID"
        )
    )
    
    # Assigning Authority ID for patient identifiers
    # Typically: org_oid + ".1"
    assigning_authority_id: str = field(
        default_factory=lambda: os.getenv(
            "CW_ASSIGNING_AUTHORITY_ID",
            "2.16.840.1.113883.3.YOUR_ORG_OID.1"
        )
    )
    
    # Organization name (as registered in portal)
    org_name: str = field(
        default_factory=lambda: os.getenv(
            "CW_ORG_NAME",
            "CVS Health Corporation"
        )
    )
    
    # ==========================================================================
    # CERTIFICATE CONFIGURATION
    # ==========================================================================
    # For lower/non-prod environments: ONE certificate for both mTLS and signing
    # Upload the SAME certificate to CommonWell Portal for:
    #   - Authentication Certificate (mTLS)
    #   - Signing Certificate (JWT)
    # ==========================================================================
    
    # Path to private key (PEM format, RSA 2048+ bits)
    # Used for: mTLS authentication AND JWT signing
    private_key_path: str = field(
        default_factory=lambda: os.getenv(
            "CW_PRIVATE_KEY_PATH",
            "/path/to/private_key.pem"
        )
    )
    
    # Path to certificate (PEM format)
    # Used for: mTLS authentication
    certificate_path: str = field(
        default_factory=lambda: os.getenv(
            "CW_CERTIFICATE_PATH",
            "/path/to/certificate.pem"
        )
    )
    
    # Aliases for clarity (same cert used for both)
    @property
    def mtls_private_key_path(self) -> str:
        """mTLS private key (same as signing for single-cert setup)."""
        return self.private_key_path
    
    @property
    def mtls_certificate_path(self) -> str:
        """mTLS certificate."""
        return self.certificate_path
    
    @property
    def signing_private_key_path(self) -> str:
        """JWT signing private key (same as mTLS for single-cert setup)."""
        return self.private_key_path
    
    @property
    def signing_certificate_path(self) -> str:
        """JWT signing certificate (same as mTLS for single-cert setup)."""
        return self.certificate_path
    
    # ==========================================================================
    # COMMONWELL ENVIRONMENT URLS
    # ==========================================================================
    
    # API Base URL
    # Integration: https://api.integration.commonwellalliance.lkopera.com
    # Production: https://api.commonwellalliance.org
    base_url: str = field(
        default_factory=lambda: os.getenv(
            "CW_BASE_URL",
            "https://api.integration.commonwellalliance.lkopera.com"
        )
    )
    
    # ==========================================================================
    # MOCK CLEAR CONFIGURATION (for testing without CLEAR)
    # ==========================================================================
    
    # Mock CLEAR OID for Alternative Identifier
    # In production, use actual CLEAR OID
    mock_clear_oid: str = field(
        default_factory=lambda: os.getenv(
            "CW_MOCK_CLEAR_OID",
            "2.16.840.1.113883.3.MOCK.CLEAR.1"
        )
    )
    
    # Mock CLEAR name
    mock_clear_name: str = field(
        default_factory=lambda: os.getenv(
            "CW_MOCK_CLEAR_NAME",
            "Mock CLEAR Testing"
        )
    )
    
    # ==========================================================================
    # JWT CONFIGURATION
    # ==========================================================================
    
    # JWT expiration in hours (max 8 per spec)
    jwt_expiration_hours: int = field(
        default_factory=lambda: int(os.getenv("CW_JWT_EXPIRATION_HOURS", "1"))
    )
    
    # Subject ID for JWT claims
    jwt_subject_id: str = field(
        default_factory=lambda: os.getenv(
            "CW_JWT_SUBJECT_ID",
            "CVS IAS Patient Portal"
        )
    )
    
    # ==========================================================================
    # HTTP CLIENT CONFIGURATION
    # ==========================================================================
    
    # Request timeout in seconds
    request_timeout: int = field(
        default_factory=lambda: int(os.getenv("CW_REQUEST_TIMEOUT", "30"))
    )
    
    # Retry attempts for failed requests
    max_retries: int = field(
        default_factory=lambda: int(os.getenv("CW_MAX_RETRIES", "3"))
    )
    
    # ==========================================================================
    # FACILITY CONFIGURATION (Optional)
    # Only if using facility model
    # ==========================================================================
    
    facility_id: Optional[str] = field(
        default_factory=lambda: os.getenv("CW_FACILITY_ID")
    )
    
    facility_name: Optional[str] = field(
        default_factory=lambda: os.getenv("CW_FACILITY_NAME")
    )
    
    def validate(self) -> list:
        """
        Validate configuration and return list of errors.
        
        Returns:
            List of error messages (empty if valid)
        """
        errors = []
        
        # Check OID format
        if "YOUR_ORG_OID" in self.org_oid:
            errors.append("org_oid: Please set your actual organization OID")
        
        if "YOUR_ORG_OID" in self.assigning_authority_id:
            errors.append("assigning_authority_id: Please set your actual assigning authority ID")
        
        # Check certificate files (single cert for both mTLS and signing)
        if "/path/to" in self.private_key_path:
            errors.append("private_key_path: Please set actual path to private key")
        elif not os.path.exists(self.private_key_path):
            errors.append(f"private_key_path: File not found: {self.private_key_path}")
        
        if "/path/to" in self.certificate_path:
            errors.append("certificate_path: Please set actual path to certificate")
        elif not os.path.exists(self.certificate_path):
            errors.append(f"certificate_path: File not found: {self.certificate_path}")
        
        # Validate JWT expiration
        if self.jwt_expiration_hours > 8:
            errors.append("jwt_expiration_hours: Cannot exceed 8 hours per CommonWell spec")
        
        return errors
    
    def is_valid(self) -> bool:
        """Check if configuration is valid."""
        return len(self.validate()) == 0


# =============================================================================
# CONSTANTS (from CommonWell Specification)
# =============================================================================

class CommonWellConstants:
    """Constants defined in CommonWell Specification V4.4"""
    
    # JWT Claims (Section 7.3.1)
    JWT_ISSUER = "self"
    JWT_AUDIENCE = "urn:commonwellalliance.org"
    
    # Claim URNs
    CLAIM_SUBJECT_ID = "urn:oasis:names:tc:xacml:1.0:subject:subject-id"
    CLAIM_ORGANIZATION = "urn:oasis:names:tc:xspa:1.0:subject:organization"
    CLAIM_ORGANIZATION_ID = "urn:oasis:names:tc:xspa:1.0:subject:organization-id"
    CLAIM_ROLE = "urn:oasis:names:tc:xacml:2.0:subject:role"
    CLAIM_PURPOSE_OF_USE = "urn:oasis:names:tc:xspa:1.0:subject:purposeofuse"
    CLAIM_HOME_COMMUNITY_ID = "urn:nhin:names:saml:homeCommunityId"
    CLAIM_NPI = "urn:oasis:names:tc:xspa:2.0:subject:npi"
    CLAIM_FACILITY_ID = "http://commonwellalliance.org/claims/FacilityId"
    CLAIM_FACILITY_NAME = "http://commonwellalliance.org/claims/FacilityName"
    
    # Role Codes (SNOMED CT - HITSP C80 Table 2-155)
    ROLE_PATIENT = "116154003"  # Patient
    ROLE_MEDICAL_DOCTOR = "112247003"  # Medical doctor
    ROLE_INSURANCE_SPECIALIST = "307785004"  # Medical secretary
    
    # Purpose of Use Codes (Appendix A.3)
    PURPOSE_TREATMENT = "TREATMENT"
    PURPOSE_REQUEST = "REQUEST"  # For IAS
    PURPOSE_PAYMENT = "PAYMENT"
    PURPOSE_OPERATIONS = "OPERATIONS"
    
    # Identifier Use Codes
    IDENTIFIER_USE_OFFICIAL = "official"
    IDENTIFIER_USE_SECONDARY = "secondary"
    
    # Identifier Type for IAL-2
    IDENTIFIER_TYPE_IAL2 = "IAL2"
    
    # Gender Codes
    GENDER_MALE = "M"
    GENDER_FEMALE = "F"
    GENDER_OTHER = "O"
    GENDER_UNKNOWN = "U"
    
    # Name Use Codes
    NAME_USE_USUAL = "usual"
    NAME_USE_OFFICIAL = "official"
    NAME_USE_NICKNAME = "nickname"
    
    # Address Use Codes
    ADDRESS_USE_HOME = "home"
    ADDRESS_USE_WORK = "work"
    ADDRESS_USE_TEMP = "temp"
    
    # Address Type Codes
    ADDRESS_TYPE_POSTAL = "postal"
    ADDRESS_TYPE_PHYSICAL = "physical"
    ADDRESS_TYPE_BOTH = "both"


# =============================================================================
# DEFAULT CONFIGURATION INSTANCE
# =============================================================================

# Create default config instance
# Can be overridden in application code
default_config = CommonWellConfig()
