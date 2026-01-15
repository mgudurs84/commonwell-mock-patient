"""
================================================================================
CVS IAS Application - Patient ID Generator
================================================================================
Utility for generating unique patient identifiers.
================================================================================
"""

import uuid
from datetime import datetime
from typing import Optional


class PatientIdGenerator:
    """
    Utility class for generating patient identifiers.
    
    Supports multiple ID generation strategies:
    - Sequential with timestamp
    - UUID-based
    - Custom prefix with random suffix
    """
    
    @staticmethod
    def generate_test_id(prefix: str = "TEST-IAS") -> str:
        """
        Generate a test patient ID with timestamp.
        
        Format: {prefix}-{YYYYMMDDHHMMSS}-{random}
        Example: TEST-IAS-20260115123456-A1B2C3
        
        Args:
            prefix: ID prefix (default "TEST-IAS")
        
        Returns:
            Unique patient ID
        """
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        random_suffix = uuid.uuid4().hex[:6].upper()
        return f"{prefix}-{timestamp}-{random_suffix}"
    
    @staticmethod
    def generate_uuid_id() -> str:
        """
        Generate a UUID-based patient ID.
        
        Returns:
            UUID string (without hyphens)
        """
        return uuid.uuid4().hex.upper()
    
    @staticmethod
    def generate_mrn_style_id(prefix: str = "MRN") -> str:
        """
        Generate an MRN-style patient ID.
        
        Format: {prefix}{10-digit number}
        Example: MRN0012345678
        
        Args:
            prefix: ID prefix (default "MRN")
        
        Returns:
            MRN-style patient ID
        """
        import random
        number = random.randint(1, 9999999999)
        return f"{prefix}{number:010d}"
    
    @staticmethod
    def generate_mock_clear_id() -> str:
        """
        Generate a mock CLEAR identity proofing ID.
        
        Format: CLEAR-{12-character-hex}
        Example: CLEAR-A1B2C3D4E5F6
        
        Returns:
            Mock CLEAR ID
        """
        return f"CLEAR-{uuid.uuid4().hex[:12].upper()}"
    
    @staticmethod
    def format_for_commonwell(
        patient_id: str,
        assigning_authority_oid: str
    ) -> str:
        """
        Format patient ID for CommonWell API.
        
        From Spec Section 8.3.2:
        Format: IdentifierValue^^^&AssigningAuthorityOID&ISO
        
        Args:
            patient_id: Local patient identifier
            assigning_authority_oid: Assigning authority OID
        
        Returns:
            Formatted patient ID string
        """
        return f"{patient_id}^^^&{assigning_authority_oid}&ISO"
