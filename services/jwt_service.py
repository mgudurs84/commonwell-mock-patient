"""
================================================================================
CVS IAS Application - JWT Service
================================================================================
Service for creating and signing JWT tokens for CommonWell API.

Based on CommonWell Specification V4.4:
- Section 7.2: Certificate Requirements
- Section 7.3.1: Claim Definitions
- Section 7.5: JSON Web Token (JWT)

Usage:
    from services.jwt_service import JWTService
    from config import CommonWellConfig
    
    config = CommonWellConfig()
    jwt_service = JWTService(config)
    
    # Create JWT for IAS
    token = jwt_service.create_ias_token()
    
    # Create JWT with TEFCA extension
    token = jwt_service.create_ias_token_with_tefca(clear_oidc_token)
================================================================================
"""

import jwt
import json
import base64
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.backends import default_backend
from cryptography import x509

from config import CommonWellConfig, CommonWellConstants
from models.jwt_claims import JWTClaims, TEFCAExtension


logger = logging.getLogger(__name__)


class JWTServiceError(Exception):
    """Exception raised by JWT Service."""
    pass


class JWTService:
    """
    Service for creating and managing JWT tokens for CommonWell.
    
    From Spec Section 7.5:
    "When making REST-based requests to the CommonWell server, an Edge System
    MUST include authorization claims in the form of a JWT bearer token in the
    Authorization HTTP Header of the request."
    
    JWT Requirements:
    - Algorithm: RS256 (RSA + SHA-256)
    - Private key: RSA 2048+ bits
    - Max expiration: 8 hours
    """
    
    def __init__(self, config: CommonWellConfig):
        """
        Initialize JWT Service.
        
        Args:
            config: CommonWell configuration
        """
        self.config = config
        self._private_key = None
        self._certificate = None
        self._load_credentials()
    
    def _load_credentials(self):
        """Load signing private key and certificate from files."""
        # Load SIGNING private key (for JWT signature)
        logger.info(f"Loading SIGNING private key from: {self.config.signing_private_key_path}")
        try:
            with open(self.config.signing_private_key_path, 'rb') as f:
                self._private_key_pem = f.read()
            
            # Parse and validate private key
            self._private_key = serialization.load_pem_private_key(
                self._private_key_pem,
                password=None,
                backend=default_backend()
            )
            
            # Check key size
            if self._private_key.key_size < 2048:
                raise JWTServiceError(
                    f"Private key must be at least 2048 bits. "
                    f"Got {self._private_key.key_size} bits"
                )
            
            logger.info(f"Signing private key loaded: RSA {self._private_key.key_size} bits")
            
        except FileNotFoundError:
            raise JWTServiceError(
                f"Signing private key file not found: {self.config.signing_private_key_path}"
            )
        except Exception as e:
            raise JWTServiceError(f"Error loading signing private key: {e}")
        
        # Load signing certificate (optional, for validation)
        try:
            with open(self.config.signing_certificate_path, 'rb') as f:
                cert_pem = f.read()
            
            self._certificate = x509.load_pem_x509_certificate(
                cert_pem,
                default_backend()
            )
            
            # Check validity
            now = datetime.utcnow()
            not_before = self._certificate.not_valid_before_utc.replace(tzinfo=None)
            not_after = self._certificate.not_valid_after_utc.replace(tzinfo=None)
            
            if now < not_before:
                logger.warning("Signing certificate is not yet valid")
            elif now > not_after:
                logger.warning("Signing certificate has expired")
            else:
                logger.info(f"Signing certificate valid until: {not_after}")
                
        except FileNotFoundError:
            logger.warning(f"Signing certificate file not found: {self.config.signing_certificate_path}")
        except Exception as e:
            logger.warning(f"Error loading signing certificate: {e}")
    
    def create_ias_token(
        self,
        expiration_hours: Optional[int] = None,
        facility_id: Optional[str] = None,
        facility_name: Optional[str] = None
    ) -> str:
        """
        Create a JWT token for IAS (Individual Access Services).
        
        This creates a JWT with:
        - Purpose of Use: REQUEST
        - Role: 116154003 (patient)
        
        Args:
            expiration_hours: Token expiration (default from config, max 8)
            facility_id: Optional facility ID
            facility_name: Optional facility name
        
        Returns:
            Signed JWT token string
        """
        exp_hours = expiration_hours or self.config.jwt_expiration_hours
        
        claims = JWTClaims.for_ias(
            organization=self.config.org_name,
            organization_id=self.config.org_oid,
            subject_id=self.config.jwt_subject_id,
            expiration_hours=exp_hours,
            facility_id=facility_id or self.config.facility_id,
            facility_name=facility_name or self.config.facility_name
        )
        
        return self._sign_token(claims)
    
    def create_ias_token_with_tefca(
        self,
        clear_oidc_token: str,
        expiration_hours: Optional[int] = None,
        facility_id: Optional[str] = None,
        facility_name: Optional[str] = None
    ) -> str:
        """
        Create a JWT token for IAS with TEFCA extension.
        
        From Spec Section 11.1.1.3:
        "If the IAS Provider primarily uses FHIR, they need to send this OIDC 
        token in 'id_token' claim under the 'tefca_ias' extension."
        
        Args:
            clear_oidc_token: OIDC token from CLEAR identity proofing
            expiration_hours: Token expiration (default from config, max 8)
            facility_id: Optional facility ID
            facility_name: Optional facility name
        
        Returns:
            Signed JWT token string with TEFCA extension
        """
        exp_hours = expiration_hours or self.config.jwt_expiration_hours
        
        # Create TEFCA extension
        tefca_extension = TEFCAExtension.from_clear_token(clear_oidc_token)
        
        claims = JWTClaims.for_ias(
            organization=self.config.org_name,
            organization_id=self.config.org_oid,
            subject_id=self.config.jwt_subject_id,
            expiration_hours=exp_hours,
            facility_id=facility_id or self.config.facility_id,
            facility_name=facility_name or self.config.facility_name,
            tefca_extension=tefca_extension
        )
        
        return self._sign_token(claims)
    
    def create_ias_token_with_mock_tefca(
        self,
        expiration_hours: Optional[int] = None
    ) -> str:
        """
        Create a JWT token for IAS with MOCK TEFCA extension.
        
        WARNING: This is for testing JWT structure only!
        The mock token will NOT work with actual CommonWell validation.
        
        Args:
            expiration_hours: Token expiration (default from config, max 8)
        
        Returns:
            Signed JWT token string with mock TEFCA extension
        """
        logger.warning(
            "Creating JWT with MOCK TEFCA extension. "
            "This will NOT work with actual CommonWell validation!"
        )
        
        exp_hours = expiration_hours or self.config.jwt_expiration_hours
        
        # Create mock TEFCA extension
        tefca_extension = TEFCAExtension.create_mock_for_testing()
        
        claims = JWTClaims.for_ias(
            organization=self.config.org_name,
            organization_id=self.config.org_oid,
            subject_id=self.config.jwt_subject_id,
            expiration_hours=exp_hours,
            facility_id=self.config.facility_id,
            facility_name=self.config.facility_name,
            tefca_extension=tefca_extension
        )
        
        return self._sign_token(claims)
    
    def create_custom_token(self, claims: JWTClaims) -> str:
        """
        Create a JWT token with custom claims.
        
        Args:
            claims: JWTClaims object with all claim values
        
        Returns:
            Signed JWT token string
        """
        # Validate claims
        errors = claims.validate()
        if errors:
            raise JWTServiceError(f"Invalid claims: {', '.join(errors)}")
        
        return self._sign_token(claims)
    
    def _sign_token(self, claims: JWTClaims) -> str:
        """
        Sign JWT with private key using RS256.
        
        Args:
            claims: JWTClaims to encode
        
        Returns:
            Signed JWT token string
        """
        payload = claims.to_payload()
        
        logger.debug(f"JWT payload: {json.dumps(payload, indent=2)}")
        
        # Sign with RS256 (RSA + SHA-256) per Spec Section 7.2
        token = jwt.encode(
            payload,
            self._private_key_pem,
            algorithm="RS256"
        )
        
        logger.info(f"JWT created: {len(token)} characters, expires in {claims.expiration_hours}h")
        
        return token
    
    def decode_token(self, token: str, verify: bool = False) -> Dict[str, Any]:
        """
        Decode a JWT token.
        
        Args:
            token: JWT token string
            verify: Whether to verify the signature
        
        Returns:
            Decoded payload dictionary
        """
        return jwt.decode(
            token,
            options={"verify_signature": verify}
        )
    
    def get_token_info(self, token: str) -> Dict[str, Any]:
        """
        Get detailed information about a JWT token.
        
        Args:
            token: JWT token string
        
        Returns:
            Dictionary with token details
        """
        parts = token.split('.')
        
        # Decode header
        header = json.loads(
            base64.urlsafe_b64decode(parts[0] + '==')
        )
        
        # Decode payload
        payload = self.decode_token(token)
        
        # Calculate expiration
        nbf = payload.get('nbf', 0)
        exp = payload.get('exp', 0)
        now = int(datetime.utcnow().timestamp())
        
        return {
            "header": header,
            "payload": payload,
            "length": len(token),
            "parts": {
                "header": len(parts[0]),
                "payload": len(parts[1]),
                "signature": len(parts[2])
            },
            "timing": {
                "nbf": datetime.utcfromtimestamp(nbf).isoformat() if nbf else None,
                "exp": datetime.utcfromtimestamp(exp).isoformat() if exp else None,
                "duration_hours": (exp - nbf) / 3600 if exp and nbf else None,
                "is_valid": nbf <= now < exp if nbf and exp else False,
                "expires_in_seconds": exp - now if exp else None
            },
            "claims": {
                "iss": payload.get("iss"),
                "aud": payload.get("aud"),
                "purpose_of_use": payload.get(
                    "urn:oasis:names:tc:xspa:1.0:subject:purposeofuse"
                ),
                "role": payload.get("urn:oasis:names:tc:xacml:2.0:subject:role"),
                "organization": payload.get(
                    "urn:oasis:names:tc:xspa:1.0:subject:organization"
                ),
                "has_tefca_extension": "extensions" in payload
            }
        }
    
    def validate_token(self, token: str) -> Dict[str, Any]:
        """
        Validate a JWT token against CommonWell requirements.
        
        Args:
            token: JWT token string
        
        Returns:
            Dictionary with validation results
        """
        result = {
            "valid": True,
            "errors": [],
            "warnings": []
        }
        
        try:
            payload = self.decode_token(token)
        except Exception as e:
            result["valid"] = False
            result["errors"].append(f"Failed to decode token: {e}")
            return result
        
        # Check issuer
        if payload.get("iss") != "self":
            result["valid"] = False
            result["errors"].append(
                f"Invalid issuer. Expected 'self', got '{payload.get('iss')}'"
            )
        
        # Check audience
        if payload.get("aud") != "urn:commonwellalliance.org":
            result["valid"] = False
            result["errors"].append(
                f"Invalid audience. Expected 'urn:commonwellalliance.org', "
                f"got '{payload.get('aud')}'"
            )
        
        # Check timestamps
        nbf = payload.get("nbf", 0)
        exp = payload.get("exp", 0)
        now = int(datetime.utcnow().timestamp())
        
        if now < nbf:
            result["warnings"].append("Token is not yet valid (nbf in future)")
        
        if now >= exp:
            result["valid"] = False
            result["errors"].append("Token has expired")
        
        # Check duration
        duration_hours = (exp - nbf) / 3600
        if duration_hours > 8:
            result["valid"] = False
            result["errors"].append(
                f"Token duration ({duration_hours:.1f}h) exceeds 8 hour maximum"
            )
        
        # Check required claims
        required_claims = [
            "urn:oasis:names:tc:xacml:1.0:subject:subject-id",
            "urn:oasis:names:tc:xspa:1.0:subject:organization",
            "urn:oasis:names:tc:xspa:1.0:subject:organization-id",
            "urn:oasis:names:tc:xacml:2.0:subject:role",
            "urn:oasis:names:tc:xspa:1.0:subject:purposeofuse",
            "urn:nhin:names:saml:homeCommunityId"
        ]
        
        for claim in required_claims:
            if claim not in payload:
                result["valid"] = False
                result["errors"].append(f"Missing required claim: {claim}")
        
        # Check organization-id format
        org_id = payload.get("urn:oasis:names:tc:xspa:1.0:subject:organization-id", "")
        if not org_id.startswith("urn:oid:"):
            result["valid"] = False
            result["errors"].append(
                f"organization-id must start with 'urn:oid:'. Got: {org_id}"
            )
        
        # Check homeCommunityId format
        home_id = payload.get("urn:nhin:names:saml:homeCommunityId", "")
        if not home_id.startswith("urn:oid:"):
            result["valid"] = False
            result["errors"].append(
                f"homeCommunityId must start with 'urn:oid:'. Got: {home_id}"
            )
        
        return result
