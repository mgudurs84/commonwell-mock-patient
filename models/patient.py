"""
================================================================================
CVS IAS Application - Patient Data Model
================================================================================
Patient object structure based on CommonWell Specification V4.4 Section 8.4.6

This module defines the complete Patient object structure including:
- Identifiers (official and IAL-2 alternative)
- Demographics (name, DOB, gender, address, telecom)
- AlternatePatients (for IAS validated attributes)

Reference: CommonWell Specification V4.4
- Section 8.4.6: Patient Object
- Section 8.2.3: Secondary or Alternate ID
- Section 11.1.1: Alternative Identifier for IAS
- Section 11.1.1.1: AlternatePatients
================================================================================
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import date, datetime
import uuid
import re


@dataclass
class Period:
    """
    Time period for validity of data elements.
    
    From Spec Section 8.4.6:
    "period": { "start": "yyyy-mm-dd", "end": "yyyy-mm-dd" }
    """
    start: Optional[str] = None
    end: Optional[str] = None
    
    def to_dict(self) -> Dict[str, str]:
        """Convert to dictionary for JSON serialization."""
        result = {}
        if self.start:
            result["start"] = self.start
        if self.end:
            result["end"] = self.end
        return result
    
    @classmethod
    def from_today(cls) -> "Period":
        """Create period starting from today."""
        return cls(start=datetime.now().strftime("%Y-%m-%d"))


@dataclass
class PatientIdentifier:
    """
    Patient identifier structure.
    
    From Spec Section 8.4.6:
    - value: Unique patient ID (required)
    - system: Assigning Authority OID (required)
    - use: "official" for primary, "secondary" for alternate (required)
    - type: "IAL2" for identity-proofed IDs (required for IAS)
    - assigner: Organization that issued ID (optional)
    - period: Validity period (optional)
    
    For IAS (Section 11.1.1):
    The Alternative Identifier is composed of:
    - A unique key (value)
    - The OID of the identity proofing vendor (system)
    - type must be "IAL2"
    """
    
    value: str
    system: str
    use: str  # "official" or "secondary"
    type: Optional[str] = None  # "IAL2" for IAS alternative identifier
    assigner: Optional[str] = None
    period: Optional[Period] = None
    
    def __post_init__(self):
        """Validate identifier fields."""
        if not self.value:
            raise ValueError("Identifier value is required")
        if not self.system:
            raise ValueError("Identifier system (OID) is required")
        if self.use not in ["official", "secondary"]:
            raise ValueError("Identifier use must be 'official' or 'secondary'")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "value": self.value,
            "system": self.system,
            "use": self.use,
        }
        if self.type:
            result["type"] = self.type
        if self.assigner:
            result["assigner"] = self.assigner
        if self.period:
            result["period"] = self.period.to_dict()
        return result
    
    @classmethod
    def create_official(
        cls,
        value: str,
        assigning_authority_oid: str,
        assigner: Optional[str] = None
    ) -> "PatientIdentifier":
        """
        Create an official (primary) identifier.
        
        Args:
            value: Unique patient ID (e.g., MRN)
            assigning_authority_oid: Your organization's assigning authority OID
            assigner: Optional organization name
        """
        return cls(
            value=value,
            system=assigning_authority_oid,
            use="official",
            assigner=assigner,
            period=Period.from_today()
        )
    
    @classmethod
    def create_ial2_alternative(
        cls,
        value: str,
        identity_proofing_oid: str,
        identity_proofing_name: str
    ) -> "PatientIdentifier":
        """
        Create an IAL-2 alternative identifier for IAS.
        
        From Spec Section 11.1.1:
        "To verify that the person has been ID proofed by an identity proofing
        service, CommonWell requires that an Alternative Identifier be provided
        in addition to the local patient identifier."
        
        Args:
            value: Unique ID from identity proofing vendor (e.g., CLEAR ID)
            identity_proofing_oid: OID of identity proofing vendor (e.g., CLEAR's OID)
            identity_proofing_name: Name of identity proofing vendor (e.g., "CLEAR")
        """
        return cls(
            value=value,
            system=identity_proofing_oid,
            use="secondary",
            type="IAL2",
            assigner=identity_proofing_name,
            period=Period.from_today()
        )


@dataclass
class PatientName:
    """
    Patient name structure.
    
    From Spec Section 8.4.6:
    - family: Last name (required, array with single value)
    - given: First name and middle name (required, array)
    - text: Full name string (optional)
    - prefix: Prefix like "Dr." (optional)
    - suffix: Suffix like "Jr." (optional)
    - use: "usual", "official", etc. (optional)
    - period: Validity period (optional)
    """
    
    family: List[str]  # Array with single last name
    given: List[str]   # Array: [first_name, middle_name] or [first_name]
    text: Optional[str] = None
    prefix: Optional[List[str]] = None
    suffix: Optional[List[str]] = None
    use: Optional[str] = None
    period: Optional[Period] = None
    
    def __post_init__(self):
        """Validate and set defaults."""
        if not self.family or not self.family[0]:
            raise ValueError("Family name (last name) is required")
        if not self.given or not self.given[0]:
            raise ValueError("Given name (first name) is required")
        
        # Auto-generate text if not provided
        if not self.text:
            parts = []
            if self.prefix:
                parts.extend(self.prefix)
            parts.extend(self.given)
            parts.extend(self.family)
            if self.suffix:
                parts.extend(self.suffix)
            self.text = " ".join(parts)
        
        # Set defaults
        if self.prefix is None:
            self.prefix = []
        if self.suffix is None:
            self.suffix = []
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "family": self.family,
            "given": self.given,
            "text": self.text,
            "prefix": self.prefix or [],
            "suffix": self.suffix or [],
        }
        if self.use:
            result["use"] = self.use
        if self.period:
            result["period"] = self.period.to_dict()
        return result
    
    @classmethod
    def create(
        cls,
        first_name: str,
        last_name: str,
        middle_name: Optional[str] = None,
        prefix: Optional[str] = None,
        suffix: Optional[str] = None,
        use: str = "usual"
    ) -> "PatientName":
        """
        Create a patient name.
        
        Args:
            first_name: First name (required)
            last_name: Last name (required)
            middle_name: Middle name (optional)
            prefix: Prefix like "Dr." (optional)
            suffix: Suffix like "Jr." (optional)
            use: Name use ("usual", "official", etc.)
        """
        given = [first_name]
        if middle_name:
            given.append(middle_name)
        
        return cls(
            family=[last_name],
            given=given,
            prefix=[prefix] if prefix else [],
            suffix=[suffix] if suffix else [],
            use=use,
            period=Period.from_today()
        )


@dataclass
class PatientAddress:
    """
    Patient address structure.
    
    From Spec Section 8.4.6:
    - line: Street address (array, if known)
    - city: City (if known)
    - state: State (if known)
    - postalCode: ZIP code (required) - formats: #####, #####-####, or 9 digits
    - country: Country (optional)
    - use: "home", "work", "temp" (optional)
    - type: "postal", "physical", "both" (optional)
    - period: Validity period (optional)
    """
    
    postalCode: str  # Required
    line: Optional[List[str]] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    use: Optional[str] = None
    type: Optional[str] = None
    period: Optional[Period] = None
    
    def __post_init__(self):
        """Validate address fields."""
        if not self.postalCode:
            raise ValueError("postalCode (ZIP code) is required")
        
        # Validate ZIP code format
        zip_pattern = r'^(\d{5}|\d{5}-\d{4}|\d{9})$'
        if not re.match(zip_pattern, self.postalCode):
            raise ValueError(
                f"Invalid postalCode format: {self.postalCode}. "
                "Must be #####, #####-####, or ######### (9 digits)"
            )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "postalCode": self.postalCode,
        }
        if self.line:
            result["line"] = self.line
        if self.city:
            result["city"] = self.city
        if self.state:
            result["state"] = self.state
        if self.country:
            result["country"] = self.country
        if self.use:
            result["use"] = self.use
        if self.type:
            result["type"] = self.type
        if self.period:
            result["period"] = self.period.to_dict()
        return result
    
    @classmethod
    def create(
        cls,
        street: str,
        city: str,
        state: str,
        zip_code: str,
        street2: Optional[str] = None,
        country: str = "USA",
        use: str = "home",
        address_type: str = "both"
    ) -> "PatientAddress":
        """
        Create a patient address.
        
        Args:
            street: Street address line 1
            city: City
            state: State (2-letter code preferred)
            zip_code: ZIP code (#####, #####-####, or 9 digits)
            street2: Street address line 2 (optional)
            country: Country (default "USA")
            use: Address use ("home", "work", "temp")
            address_type: Address type ("postal", "physical", "both")
        """
        line = [street]
        if street2:
            line.append(street2)
        
        return cls(
            line=line,
            city=city,
            state=state,
            postalCode=zip_code,
            country=country,
            use=use,
            type=address_type,
            period=Period.from_today()
        )


@dataclass
class PatientTelecom:
    """
    Patient telecom (phone/email) structure.
    
    From Spec Section 8.4.6:
    - system: "phone" or "email"
    - use: "home", "work", "mobile" (optional)
    - value: Phone number (7-15 digits) or email address
    - period: Validity period (optional)
    """
    
    system: str  # "phone" or "email"
    value: str
    use: Optional[str] = None
    period: Optional[Period] = None
    
    def __post_init__(self):
        """Validate telecom fields."""
        if self.system not in ["phone", "email"]:
            raise ValueError("Telecom system must be 'phone' or 'email'")
        
        if self.system == "phone":
            # Validate phone number (7-15 digits)
            digits_only = re.sub(r'\D', '', self.value)
            if not (7 <= len(digits_only) <= 15):
                raise ValueError(
                    f"Phone number must be 7-15 digits, got {len(digits_only)}"
                )
            # Store as digits only
            self.value = digits_only
        
        elif self.system == "email":
            # Basic email validation
            if "@" not in self.value or "." not in self.value:
                raise ValueError(f"Invalid email format: {self.value}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "system": self.system,
            "value": self.value,
        }
        if self.use:
            result["use"] = self.use
        if self.period:
            result["period"] = self.period.to_dict()
        return result
    
    @classmethod
    def create_phone(
        cls,
        phone_number: str,
        use: str = "home"
    ) -> "PatientTelecom":
        """Create a phone telecom entry."""
        return cls(
            system="phone",
            value=phone_number,
            use=use,
            period=Period.from_today()
        )
    
    @classmethod
    def create_email(
        cls,
        email: str,
        use: str = "home"
    ) -> "PatientTelecom":
        """Create an email telecom entry."""
        return cls(
            system="email",
            value=email,
            use=use,
            period=Period.from_today()
        )


@dataclass
class AlternatePatient:
    """
    Alternate patient for IAS validated attributes.
    
    From Spec Section 11.1.1.1:
    "The alternatePatients field is used by IAS Provider to include validated 
    attributes received from identity proofing. CommonWell MPI supports multiple 
    alternatePatients."
    
    The alternatePatients contain demographics that were validated by the
    identity proofing service (e.g., CLEAR).
    """
    
    identifier: List[PatientIdentifier]
    name: List[PatientName]
    birthDate: str
    address: List[PatientAddress]
    gender: Optional[str] = None
    telecom: Optional[List[PatientTelecom]] = None
    active: bool = True
    maritalStatus: Optional[Dict[str, str]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "identifier": [i.to_dict() for i in self.identifier],
            "name": [n.to_dict() for n in self.name],
            "birthDate": self.birthDate,
            "address": [a.to_dict() for a in self.address],
            "active": self.active,
        }
        if self.gender:
            result["gender"] = self.gender
        if self.telecom:
            result["telecom"] = [t.to_dict() for t in self.telecom]
        if self.maritalStatus:
            result["maritalStatus"] = self.maritalStatus
        return result
    
    @classmethod
    def from_clear_validation(
        cls,
        clear_id: str,
        clear_oid: str,
        clear_name: str,
        first_name: str,
        last_name: str,
        dob: str,
        city: str,
        state: str,
        zip_code: str,
        street: Optional[str] = None,
        gender: Optional[str] = None,
        phone: Optional[str] = None
    ) -> "AlternatePatient":
        """
        Create an AlternatePatient from CLEAR-validated attributes.
        
        Per Spec Section 11.1.1.3, minimum required validated attributes:
        - First Name (fname)
        - Last Name (lname)
        - Date of Birth (dob)
        - Address (address) - if available
        - City (city)
        - State (state)
        - Zip (zip)
        """
        identifier = PatientIdentifier.create_ial2_alternative(
            value=clear_id,
            identity_proofing_oid=clear_oid,
            identity_proofing_name=clear_name
        )
        
        name = PatientName.create(
            first_name=first_name,
            last_name=last_name,
            use=""  # Empty for alternatePatients
        )
        # Clear the period for alternatePatients
        name.period = Period()
        
        # Address with validated attributes
        address = PatientAddress(
            line=[street] if street else None,
            city=city,
            state=state,
            postalCode=zip_code,
            use="home",
            type="both",
            period=Period()
        )
        
        telecom = None
        if phone:
            telecom = [PatientTelecom(
                system="phone",
                value=re.sub(r'\D', '', phone),
                use="home",
                period=Period()
            )]
        
        return cls(
            identifier=[identifier],
            name=[name],
            birthDate=dob,
            gender=gender,
            address=[address],
            telecom=telecom,
            active=True,
            maritalStatus={"code": "U", "display": "Unknown"}
        )


@dataclass
class Patient:
    """
    Complete Patient object for CommonWell.
    
    From Spec Section 8.4.6:
    Required fields:
    - identifier (at least one official)
    - name (at least one)
    - birthDate
    - address (at least postalCode)
    
    For IAS (Section 11.1.1):
    - Must include IAL-2 alternative identifier
    - Should include alternatePatients with validated demographics
    """
    
    identifier: List[PatientIdentifier]
    name: List[PatientName]
    birthDate: str  # Format: yyyy-mm-dd
    address: List[PatientAddress]
    gender: Optional[str] = None  # M, F, O, U
    telecom: Optional[List[PatientTelecom]] = None
    active: bool = True
    alternatePatients: Optional[List[AlternatePatient]] = None
    
    def __post_init__(self):
        """Validate patient object."""
        # Validate required fields
        if not self.identifier:
            raise ValueError("At least one identifier is required")
        if not self.name:
            raise ValueError("At least one name is required")
        if not self.birthDate:
            raise ValueError("birthDate is required")
        if not self.address:
            raise ValueError("At least one address is required")
        
        # Validate birthDate format
        try:
            datetime.strptime(self.birthDate, "%Y-%m-%d")
        except ValueError:
            raise ValueError(
                f"Invalid birthDate format: {self.birthDate}. Must be yyyy-mm-dd"
            )
        
        # Validate gender if provided
        if self.gender and self.gender not in ["M", "F", "O", "U"]:
            raise ValueError(
                f"Invalid gender: {self.gender}. Must be M, F, O, or U"
            )
        
        # Check for official identifier
        has_official = any(i.use == "official" for i in self.identifier)
        if not has_official:
            raise ValueError("At least one official identifier is required")
    
    def has_ial2_identifier(self) -> bool:
        """Check if patient has IAL-2 alternative identifier."""
        return any(
            i.use == "secondary" and i.type == "IAL2" 
            for i in self.identifier
        )
    
    def get_official_identifier(self) -> Optional[PatientIdentifier]:
        """Get the official (primary) identifier."""
        for identifier in self.identifier:
            if identifier.use == "official":
                return identifier
        return None
    
    def get_ial2_identifier(self) -> Optional[PatientIdentifier]:
        """Get the IAL-2 alternative identifier."""
        for identifier in self.identifier:
            if identifier.use == "secondary" and identifier.type == "IAL2":
                return identifier
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "identifier": [i.to_dict() for i in self.identifier],
            "name": [n.to_dict() for n in self.name],
            "birthDate": self.birthDate,
            "address": [a.to_dict() for a in self.address],
            "active": self.active,
        }
        if self.gender:
            result["gender"] = self.gender
        if self.telecom:
            result["telecom"] = [t.to_dict() for t in self.telecom]
        if self.alternatePatients:
            result["alternatePatients"] = [ap.to_dict() for ap in self.alternatePatients]
        return result
    
    @classmethod
    def create_ias_patient(
        cls,
        # Local patient info
        patient_id: str,
        assigning_authority_oid: str,
        first_name: str,
        last_name: str,
        dob: str,
        street: str,
        city: str,
        state: str,
        zip_code: str,
        # IAL-2 (CLEAR) info
        clear_id: str,
        clear_oid: str,
        clear_name: str,
        # Optional fields
        middle_name: Optional[str] = None,
        gender: Optional[str] = None,
        phone: Optional[str] = None,
        email: Optional[str] = None,
        street2: Optional[str] = None,
        # CLEAR validated attributes (may differ from local)
        clear_first_name: Optional[str] = None,
        clear_last_name: Optional[str] = None,
        clear_dob: Optional[str] = None,
        clear_city: Optional[str] = None,
        clear_state: Optional[str] = None,
        clear_zip: Optional[str] = None,
    ) -> "Patient":
        """
        Create a Patient object for IAS with all required components.
        
        This creates a complete patient object including:
        1. Official identifier (local patient ID)
        2. IAL-2 alternative identifier (from CLEAR)
        3. AlternatePatients with validated demographics
        
        Args:
            patient_id: Local patient ID (e.g., MRN)
            assigning_authority_oid: Your organization's assigning authority OID
            first_name: Patient's first name
            last_name: Patient's last name
            dob: Date of birth (yyyy-mm-dd)
            street: Street address
            city: City
            state: State
            zip_code: ZIP code
            clear_id: ID from CLEAR identity proofing
            clear_oid: CLEAR's OID
            clear_name: "CLEAR" or identity proofing vendor name
            middle_name: Optional middle name
            gender: Optional gender (M, F, O, U)
            phone: Optional phone number
            email: Optional email
            street2: Optional address line 2
            clear_*: Optional CLEAR-validated values if different from local
        """
        # Create identifiers
        identifiers = [
            PatientIdentifier.create_official(
                value=patient_id,
                assigning_authority_oid=assigning_authority_oid
            ),
            PatientIdentifier.create_ial2_alternative(
                value=clear_id,
                identity_proofing_oid=clear_oid,
                identity_proofing_name=clear_name
            )
        ]
        
        # Create name
        names = [
            PatientName.create(
                first_name=first_name,
                last_name=last_name,
                middle_name=middle_name,
                use="usual"
            )
        ]
        
        # Create address
        addresses = [
            PatientAddress.create(
                street=street,
                city=city,
                state=state,
                zip_code=zip_code,
                street2=street2
            )
        ]
        
        # Create telecom
        telecom = []
        if phone:
            telecom.append(PatientTelecom.create_phone(phone))
        if email:
            telecom.append(PatientTelecom.create_email(email))
        
        # Create alternatePatients with CLEAR-validated demographics
        alternate_patients = [
            AlternatePatient.from_clear_validation(
                clear_id=clear_id,
                clear_oid=clear_oid,
                clear_name=clear_name,
                first_name=clear_first_name or first_name,
                last_name=clear_last_name or last_name,
                dob=clear_dob or dob,
                city=clear_city or city,
                state=clear_state or state,
                zip_code=clear_zip or zip_code,
                street=street,
                gender=gender,
                phone=phone
            )
        ]
        
        return cls(
            identifier=identifiers,
            name=names,
            birthDate=dob,
            gender=gender,
            address=addresses,
            telecom=telecom if telecom else None,
            active=True,
            alternatePatients=alternate_patients
        )
    
    @classmethod
    def create_test_patient(
        cls,
        patient_id: str,
        assigning_authority_oid: str,
        mock_clear_oid: str,
        mock_clear_name: str = "Mock CLEAR Testing"
    ) -> "Patient":
        """
        Create a test patient with mock data for testing without CLEAR.
        
        This generates a complete patient object with fake demographics
        and a mock IAL-2 identifier for testing API connectivity.
        
        WARNING: This patient will NOT work for actual IAS operations.
        Use only for testing API structure and connectivity.
        """
        mock_clear_id = f"MOCK-CLEAR-{uuid.uuid4().hex[:12].upper()}"
        
        return cls.create_ias_patient(
            patient_id=patient_id,
            assigning_authority_oid=assigning_authority_oid,
            first_name="John",
            last_name="TestPatient",
            middle_name="Q",
            dob="1980-01-15",
            street="123 Test Street",
            city="Tampa",
            state="FL",
            zip_code="33601",
            gender="M",
            phone="5551234567",
            email="john.testpatient@example.com",
            clear_id=mock_clear_id,
            clear_oid=mock_clear_oid,
            clear_name=mock_clear_name
        )
