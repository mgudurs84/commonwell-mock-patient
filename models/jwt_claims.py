"""
================================================================================
CVS IAS Application - JWT Claims Model
================================================================================
JWT claims structure based on CommonWell Specification V4.4

This module defines:
- Standard claims (Section 7.3.1)
- JWT-specific claims (Section 7.3.1)
- TEFCA IAS extension (Section 11.1.1.3)

Reference: CommonWell Specification V4.4
- Section 7.3.1: Claim Definitions
- Section 7.5: JSON Web Token (JWT)
- Section 11.1.1.3: TEFCA Individual Access Services
================================================================================
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import json
import base64


@dataclass
class TEFCAExtension:
    """
    TEFCA IAS Extension for JWT.
    
    From Spec Section 11.1.1.3:
    "If the IAS Provider primarily uses FHIR, they need to send this OIDC token
    in 'id_token' claim under the 'tefca_ias' extension."
    
    The id_token contains the Base64-encoded OIDC token from the CSP (e.g., CLEAR).
    """
    
    id_token: str  # Base64-encoded OIDC token from identity proofing service
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JWT payload."""
        return {
            "tefca_ias": {
                "id_token": self.id_token
            }
        }
    
    @classmethod
    def from_clear_token(cls, clear_oidc_token: str) -> "TEFCAExtension":
        """
        Create TEFCA extension from CLEAR OIDC token.
        
        Args:
            clear_oidc_token: The OIDC JWT token received from CLEAR
        """
        # If token is already base64 encoded, use as-is
        # If it's a raw JWT, encode it
        try:
            # Check if it's already base64
            base64.urlsafe_b64decode(clear_oidc_token + '==')
            encoded_token = clear_oidc_token
        except:
            # Encode the token
            encoded_token = base64.urlsafe_b64encode(
                clear_oidc_token.encode()
            ).decode().rstrip('=')
        
        return cls(id_token=encoded_token)
    
    @classmethod
    def create_mock_for_testing(
        cls,
        first_name: str = "John",
        last_name: str = "TestPatient",
        dob: str = "1980-01-15",
        city: str = "Tampa",
        state: str = "FL",
        zip_code: str = "33601",
        email: str = "test@example.com"
    ) -> "TEFCAExtension":
        """
        Create a mock TEFCA extension for testing.
        
        WARNING: This will NOT work with actual CommonWell validation.
        Use only for testing JWT structure locally.
        """
        # Create mock OIDC token payload
        mock_payload = {
            "aud": "cvs-ias-app",
            "iat": int(datetime.utcnow().timestamp()),
            "iss": "https://mock-csp.testing.local",
            "sub": f"mock-patient-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
            "given_name": first_name,
            "family_name": last_name,
            "birthdate": dob,
            "email": email,
            "email_verified": True,
            "address": {
                "locality": city,
                "region": state,
                "postal_code": zip_code,
                "country": "USA"
            }
        }
        
        # Base64 encode the mock payload
        mock_token = base64.urlsafe_b64encode(
            json.dumps(mock_payload).encode()
        ).decode().rstrip('=')
        
        return cls(id_token=mock_token)


@dataclass
class JWTClaims:
    """
    JWT Claims for CommonWell REST API.
    
    From Spec Section 7.3.1 and 7.5:
    
    JWT-Specific Claims (Required):
    - iss: MUST be "self"
    - aud: MUST be "urn:commonwellalliance.org"
    - nbf: Not before timestamp
    - exp: Expiration (max 8 hours after nbf)
    
    Standard Claims (Required):
    - subject_id: Name of user for HIPAA Privacy Disclosure
    - organization: Organization name
    - organization_id: Organization OID with urn:oid: prefix
    - role: SNOMED CT code for user's role
    - purpose_of_use: Reason for request
    - home_community_id: Home Community ID with urn:oid: prefix
    
    Optional Claims:
    - npi: National Provider Identifier
    - facility_id: Facility ID (if using facility model)
    - facility_name: Facility name (if using facility model)
    - extensions: TEFCA IAS extension (for IAS v2)
    """
    
    # ==========================================================================
    # JWT-Specific Claims
    # ==========================================================================
    
    # Not before timestamp (auto-generated if not provided)
    nbf: Optional[int] = None
    
    # Expiration timestamp (auto-generated if not provided)
    exp: Optional[int] = None
    
    # ==========================================================================
    # Standard Claims (Required)
    # ==========================================================================
    
    # Subject ID - Name of user for HIPAA Privacy Disclosure
    subject_id: str = "CVS IAS Patient Portal"
    
    # Organization name
    organization: str = ""
    
    # Organization OID (without urn:oid: prefix - added automatically)
    organization_id: str = ""
    
    # Role code (SNOMED CT)
    # - 116154003 = Patient (for IAS)
    # - 112247003 = Medical doctor
    # - 307785004 = Medical secretary
    role: str = "116154003"  # Patient for IAS
    
    # Purpose of use
    # - REQUEST = Patient Request / IAS
    # - TREATMENT = Treatment
    # - PAYMENT = Payment
    # - OPERATIONS = Health Care Operations
    purpose_of_use: str = "REQUEST"  # For IAS
    
    # Home Community ID (same as organization_id for most cases)
    home_community_id: Optional[str] = None
    
    # ==========================================================================
    # Optional Claims
    # ==========================================================================
    
    # National Provider Identifier (not typically used for IAS)
    npi: Optional[str] = None
    
    # Facility ID (if using facility model)
    facility_id: Optional[str] = None
    
    # Facility name (if using facility model)
    facility_name: Optional[str] = None
    
    # TEFCA IAS extension (for IAS v2 with CLEAR token)
    extensions: Optional[TEFCAExtension] = None
    
    # ==========================================================================
    # Configuration
    # ==========================================================================
    
    # JWT expiration in hours (max 8 per spec)
    expiration_hours: int = 1
    
    def __post_init__(self):
        """Initialize timestamps and validate."""
        now = datetime.utcnow()
        
        # Set nbf if not provided
        if self.nbf is None:
            self.nbf = int(now.timestamp())
        
        # Set exp if not provided
        if self.exp is None:
            self.exp = int((now + timedelta(hours=self.expiration_hours)).timestamp())
        
        # Set home_community_id if not provided
        if self.home_community_id is None:
            self.home_community_id = self.organization_id
        
        # Validate expiration
        duration_hours = (self.exp - self.nbf) / 3600
        if duration_hours > 8:
            raise ValueError(
                f"JWT expiration cannot exceed 8 hours. Got {duration_hours:.1f} hours"
            )
    
    def to_payload(self) -> Dict[str, Any]:
        """
        Convert to JWT payload dictionary.
        
        Returns the complete JWT payload with all claims in the correct format.
        """
        # JWT-specific claims
        payload = {
            "iss": "self",  # MUST be "self"
            "aud": "urn:commonwellalliance.org",  # MUST be this value
            "nbf": self.nbf,
            "exp": self.exp,
        }
        
        # Standard claims with full URNs
        payload["urn:oasis:names:tc:xacml:1.0:subject:subject-id"] = self.subject_id
        payload["urn:oasis:names:tc:xspa:1.0:subject:organization"] = self.organization
        payload["urn:oasis:names:tc:xspa:1.0:subject:organization-id"] = f"urn:oid:{self.organization_id}"
        payload["urn:oasis:names:tc:xacml:2.0:subject:role"] = self.role
        payload["urn:oasis:names:tc:xspa:1.0:subject:purposeofuse"] = self.purpose_of_use
        payload["urn:nhin:names:saml:homeCommunityId"] = f"urn:oid:{self.home_community_id}"
        
        # Optional claims
        if self.npi:
            payload["urn:oasis:names:tc:xspa:2.0:subject:npi"] = self.npi
        
        if self.facility_id:
            payload["http://commonwellalliance.org/claims/FacilityId"] = self.facility_id
        
        if self.facility_name:
            payload["http://commonwellalliance.org/claims/FacilityName"] = self.facility_name
        
        # TEFCA IAS extension
        if self.extensions:
            payload["extensions"] = self.extensions.to_dict()
        
        return payload
    
    def validate(self) -> list:
        """
        Validate JWT claims.
        
        Returns:
            List of error messages (empty if valid)
        """
        errors = []
        
        # Required fields
        if not self.organization:
            errors.append("organization is required")
        
        if not self.organization_id:
            errors.append("organization_id is required")
        
        # Validate role code
        valid_roles = ["116154003", "112247003", "307785004"]
        if self.role not in valid_roles:
            errors.append(f"Invalid role code: {self.role}. Valid: {valid_roles}")
        
        # Validate purpose of use
        valid_purposes = ["REQUEST", "TREATMENT", "PAYMENT", "OPERATIONS"]
        if self.purpose_of_use not in valid_purposes:
            errors.append(
                f"Invalid purpose_of_use: {self.purpose_of_use}. Valid: {valid_purposes}"
            )
        
        # For IAS, purpose_of_use should be REQUEST and role should be patient
        if self.purpose_of_use == "REQUEST" and self.role != "116154003":
            errors.append(
                "For IAS (REQUEST), role should be 116154003 (patient)"
            )
        
        # Validate timestamps
        if self.exp <= self.nbf:
            errors.append("exp must be greater than nbf")
        
        duration_hours = (self.exp - self.nbf) / 3600
        if duration_hours > 8:
            errors.append(f"Token duration ({duration_hours:.1f}h) exceeds 8 hour maximum")
        
        return errors
    
    def is_valid(self) -> bool:
        """Check if claims are valid."""
        return len(self.validate()) == 0
    
    @classmethod
    def for_ias(
        cls,
        organization: str,
        organization_id: str,
        subject_id: str = "CVS IAS Patient Portal",
        expiration_hours: int = 1,
        facility_id: Optional[str] = None,
        facility_name: Optional[str] = None,
        tefca_extension: Optional[TEFCAExtension] = None
    ) -> "JWTClaims":
        """
        Create JWT claims for IAS (Individual Access Services).
        
        This sets the correct role (patient) and purpose of use (REQUEST)
        for IAS transactions.
        
        Args:
            organization: Organization name
            organization_id: Organization OID (without urn:oid: prefix)
            subject_id: Subject identifier for HIPAA disclosure
            expiration_hours: Token expiration (max 8)
            facility_id: Optional facility ID
            facility_name: Optional facility name
            tefca_extension: Optional TEFCA IAS extension with CLEAR token
        """
        return cls(
            subject_id=subject_id,
            organization=organization,
            organization_id=organization_id,
            role="116154003",  # Patient
            purpose_of_use="REQUEST",  # IAS
            facility_id=facility_id,
            facility_name=facility_name,
            extensions=tefca_extension,
            expiration_hours=expiration_hours
        )
    
    @classmethod
    def for_treatment(
        cls,
        organization: str,
        organization_id: str,
        subject_id: str,
        npi: Optional[str] = None,
        expiration_hours: int = 1
    ) -> "JWTClaims":
        """
        Create JWT claims for TREATMENT purpose.
        
        This sets the correct role (medical doctor) and purpose of use (TREATMENT)
        for provider-initiated transactions.
        
        Args:
            organization: Organization name
            organization_id: Organization OID
            subject_id: Provider name for HIPAA disclosure
            npi: National Provider Identifier
            expiration_hours: Token expiration (max 8)
        """
        return cls(
            subject_id=subject_id,
            organization=organization,
            organization_id=organization_id,
            role="112247003",  # Medical doctor
            purpose_of_use="TREATMENT",
            npi=npi,
            expiration_hours=expiration_hours
        )
